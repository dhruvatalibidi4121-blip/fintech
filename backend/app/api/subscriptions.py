from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import client_ip, get_current_user
from app.integrations import razorpay_service
from app.models import (
    Invoice,
    PaymentTransaction,
    PremiumReportPurchase,
    SubscriptionPlan,
    User,
)
from app.schemas import (
    CheckoutResponse,
    InvoiceOut,
    PlanOut,
    PremiumReportPurchaseOut,
    SubscriptionCheckoutRequest,
    SubscriptionInfoOut,
    SubscriptionOverviewOut,
    UsageOut,
)
from app.services import subscriptions as subscription_service
from app.services.audit import log_action

router = APIRouter(prefix="/subscriptions", tags=["subscriptions"])
plans_router = APIRouter(prefix="/plans", tags=["plans"])


def _overview(db: Session, user: User) -> SubscriptionOverviewOut:
    subscription, plan, _ = subscription_service.plan_for_user(db, user)
    snapshot = subscription_service.quota_snapshot(db, user)
    invoices = (
        db.query(Invoice)
        .filter(Invoice.user_id == user.id)
        .order_by(Invoice.issued_at.desc())
        .limit(20)
        .all()
    )
    purchases = (
        db.query(PremiumReportPurchase)
        .filter(PremiumReportPurchase.user_id == user.id)
        .order_by(PremiumReportPurchase.created_at.desc())
        .limit(20)
        .all()
    )
    return SubscriptionOverviewOut(
        plan=PlanOut.model_validate(plan),
        subscription=SubscriptionInfoOut.model_validate(subscription),
        usage=UsageOut(**snapshot),
        payment_gateway=razorpay_service.public_config(),
        invoices=[InvoiceOut.model_validate(item) for item in invoices],
        report_purchases=[
            PremiumReportPurchaseOut.model_validate(item) for item in purchases
        ],
    )


@plans_router.get("", response_model=list[PlanOut])
def list_plans(db: Session = Depends(get_db)):
    return (
        db.query(SubscriptionPlan)
        .filter(SubscriptionPlan.is_active.is_(True))
        .order_by(SubscriptionPlan.sort_order, SubscriptionPlan.name)
        .all()
    )


@router.get("/me", response_model=SubscriptionOverviewOut)
def my_subscription(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    return _overview(db, user)


@router.post("/checkout", response_model=CheckoutResponse)
def subscription_checkout(
    payload: SubscriptionCheckoutRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.billing_cycle not in {"monthly", "yearly"}:
        raise HTTPException(status_code=400, detail="Billing cycle must be monthly or yearly")
    plan = subscription_service.get_plan_by_code(db, payload.plan_code)
    if plan is None:
        raise HTTPException(status_code=404, detail="Subscription plan not found")
    amount = plan.price_yearly if payload.billing_cycle == "yearly" else plan.price_monthly
    if amount <= 0:
        raise HTTPException(
            status_code=400,
            detail="This plan does not require an online payment for the selected billing cycle",
        )
    if not settings.razorpay_configured:
        raise HTTPException(
            status_code=503, detail=razorpay_service.PENDING_MESSAGE
        )

    receipt = f"sub_{uuid.uuid4().hex[:20]}"
    transaction = PaymentTransaction(
        user_id=user.id,
        purpose="subscription",
        plan_id=plan.id,
        amount=amount,
        currency=plan.currency or settings.RAZORPAY_CURRENCY,
        status="created",
        provider="razorpay",
        receipt=receipt,
        notes={
            "plan_code": plan.code,
            "billing_cycle": payload.billing_cycle,
            "plan_name": plan.name,
        },
    )
    db.add(transaction)
    db.commit()
    db.refresh(transaction)

    try:
        order = razorpay_service.create_order(
            amount,
            receipt,
            {
                "purpose": "subscription",
                "plan_code": plan.code,
                "billing_cycle": payload.billing_cycle,
                "transaction_id": transaction.id,
            },
        )
    except razorpay_service.PaymentNotConfigured as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except razorpay_service.PaymentGatewayError as exc:
        transaction.status = "failed"
        transaction.failure_reason = str(exc)
        db.commit()
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    transaction.provider_order_id = str(order["id"])
    db.add(transaction)
    log_action(
        db,
        user,
        "subscription_checkout_created",
        "payment_transaction",
        transaction.id,
        {"plan_code": plan.code, "billing_cycle": payload.billing_cycle},
        client_ip(request),
    )
    db.commit()
    db.refresh(transaction)

    return CheckoutResponse(
        transaction_id=transaction.id,
        key_id=settings.RAZORPAY_KEY_ID,
        order_id=str(order["id"]),
        amount=amount,
        currency=transaction.currency,
        receipt=receipt,
        name=settings.APP_NAME,
        description=f"{plan.name} plan · {payload.billing_cycle}",
        prefill={
            "name": user.full_name,
            "email": user.email,
            "contact": user.mobile,
        },
    )


@router.post("/cancel", response_model=SubscriptionOverviewOut)
def cancel_subscription(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    subscription, plan, _ = subscription_service.plan_for_user(db, user)
    if plan.code == "free":
        raise HTTPException(status_code=400, detail="The free plan does not need cancellation")
    subscription.cancel_at_period_end = True
    subscription.cancelled_at = subscription_service.now_utc()
    log_action(
        db,
        user,
        "subscription_cancelled",
        "user_subscription",
        subscription.id,
        {"plan_code": plan.code, "cancel_at_period_end": True},
        client_ip(request),
    )
    db.commit()
    return _overview(db, user)


@router.post("/resume", response_model=SubscriptionOverviewOut)
def resume_subscription(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    subscription, plan, _ = subscription_service.plan_for_user(db, user)
    if plan.code == "free":
        raise HTTPException(status_code=400, detail="There is no paid subscription to resume")
    subscription.cancel_at_period_end = False
    subscription.cancelled_at = None
    log_action(
        db,
        user,
        "subscription_resumed",
        "user_subscription",
        subscription.id,
        {"plan_code": plan.code},
        client_ip(request),
    )
    db.commit()
    return _overview(db, user)

from __future__ import annotations

import json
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
    User,
)
from app.schemas import (
    CheckoutResponse,
    InvoiceOut,
    PaymentConfigOut,
    PaymentTransactionOut,
    PaymentVerifyRequest,
    PaymentVerifyResponse,
    PremiumReportPurchaseOut,
    ReportCatalogItem,
    ReportCheckoutRequest,
)
from app.services import subscriptions as subscription_service
from app.services.audit import log_action

router = APIRouter(prefix="/payments", tags=["payments"])


def _require_gateway() -> None:
    if not settings.razorpay_configured:
        raise HTTPException(status_code=503, detail=razorpay_service.PENDING_MESSAGE)


def _checkout_response(
    transaction: PaymentTransaction, order: dict, user: User, description: str
) -> CheckoutResponse:
    return CheckoutResponse(
        transaction_id=transaction.id,
        key_id=settings.RAZORPAY_KEY_ID,
        order_id=str(order["id"]),
        amount=transaction.amount,
        currency=transaction.currency,
        receipt=transaction.receipt,
        name=settings.APP_NAME,
        description=description,
        prefill={
            "name": user.full_name,
            "email": user.email,
            "contact": user.mobile,
        },
    )


@router.get("/config", response_model=PaymentConfigOut)
def payment_config():
    return PaymentConfigOut(**razorpay_service.public_config())


@router.get("/reports/catalog", response_model=list[ReportCatalogItem])
def report_catalog():
    return subscription_service.report_catalog()


@router.post("/reports/checkout", response_model=CheckoutResponse)
def report_checkout(
    payload: ReportCheckoutRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    definition = subscription_service.get_report_definition(payload.report_type)
    if definition is None:
        raise HTTPException(status_code=404, detail="Report type not found")
    _require_gateway()

    transaction = PaymentTransaction(
        user_id=user.id,
        purpose="report",
        report_type=definition["type"],
        amount=float(definition["price"]),
        currency=settings.RAZORPAY_CURRENCY,
        status="created",
        provider="razorpay",
        receipt=f"rpt_{uuid.uuid4().hex[:20]}",
        notes={
            "report_type": definition["type"],
            "report_name": definition["name"],
        },
    )
    db.add(transaction)
    db.commit()
    db.refresh(transaction)

    try:
        order = razorpay_service.create_order(
            transaction.amount,
            transaction.receipt,
            {
                "purpose": "report",
                "report_type": definition["type"],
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
    log_action(
        db,
        user,
        "report_checkout_created",
        "payment_transaction",
        transaction.id,
        {"report_type": definition["type"]},
        client_ip(request),
    )
    db.commit()
    db.refresh(transaction)
    return _checkout_response(
        transaction, order, user, str(definition["name"])
    )


@router.post("/verify", response_model=PaymentVerifyResponse)
def verify_payment(
    payload: PaymentVerifyRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_gateway()
    transaction = (
        db.query(PaymentTransaction)
        .filter(
            PaymentTransaction.provider_order_id == payload.razorpay_order_id,
            PaymentTransaction.user_id == user.id,
        )
        .first()
    )
    if transaction is None:
        raise HTTPException(status_code=404, detail="Payment transaction not found")
    if transaction.status == "paid":
        invoice = (
            db.query(Invoice)
            .filter(Invoice.transaction_id == transaction.id)
            .first()
        )
        purchase = (
            db.query(PremiumReportPurchase)
            .filter(PremiumReportPurchase.payment_transaction_id == transaction.id)
            .first()
        )
        return PaymentVerifyResponse(
            status="paid",
            transaction_id=transaction.id,
            purpose=transaction.purpose,
            subscription_id=transaction.notes.get("subscription_id"),
            purchase_id=purchase.id if purchase else None,
            invoice_id=invoice.id if invoice else None,
            message="Payment was already verified",
        )
    if transaction.status == "refunded":
        raise HTTPException(status_code=409, detail="This payment has already been refunded")
    if not razorpay_service.verify_checkout_signature(
        payload.razorpay_order_id,
        payload.razorpay_payment_id,
        payload.razorpay_signature,
    ):
        raise HTTPException(status_code=400, detail="Invalid payment signature")

    try:
        payment = razorpay_service.fetch_payment(payload.razorpay_payment_id)
    except razorpay_service.PaymentGatewayError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    if str(payment.get("order_id") or "") != payload.razorpay_order_id:
        raise HTTPException(status_code=400, detail="Payment order does not match")
    if payment.get("status") not in {"captured", "authorized"}:
        raise HTTPException(status_code=400, detail="Payment has not been captured")
    expected_paise = int(round(transaction.amount * 100))
    if int(payment.get("amount") or 0) < expected_paise:
        raise HTTPException(status_code=400, detail="Payment amount does not match")

    try:
        result = subscription_service.apply_successful_payment(
            db, transaction, payload.razorpay_payment_id
        )
    except Exception:
        db.rollback()
        raise
    log_action(
        db,
        user,
        "payment_verified",
        "payment_transaction",
        transaction.id,
        {
            "purpose": transaction.purpose,
            "amount": transaction.amount,
            "provider": "razorpay",
        },
        client_ip(request),
    )
    db.commit()
    return PaymentVerifyResponse(
        status="paid",
        transaction_id=transaction.id,
        purpose=result["purpose"],
        subscription_id=result["subscription_id"],
        purchase_id=result["purchase_id"],
        invoice_id=result["invoice_id"],
        message="Payment verified successfully",
    )


@router.get("/transactions", response_model=list[PaymentTransactionOut])
def my_transactions(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    return (
        db.query(PaymentTransaction)
        .filter(PaymentTransaction.user_id == user.id)
        .order_by(PaymentTransaction.created_at.desc())
        .limit(100)
        .all()
    )


@router.get("/invoices", response_model=list[InvoiceOut])
def my_invoices(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    return (
        db.query(Invoice)
        .filter(Invoice.user_id == user.id)
        .order_by(Invoice.issued_at.desc())
        .limit(100)
        .all()
    )


@router.get("/report-purchases", response_model=list[PremiumReportPurchaseOut])
def my_report_purchases(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    return (
        db.query(PremiumReportPurchase)
        .filter(PremiumReportPurchase.user_id == user.id)
        .order_by(PremiumReportPurchase.created_at.desc())
        .all()
    )


@router.post("/webhook")
async def razorpay_webhook(request: Request, db: Session = Depends(get_db)):
    if not settings.razorpay_configured or not settings.RAZORPAY_WEBHOOK_SECRET:
        raise HTTPException(status_code=503, detail=razorpay_service.PENDING_MESSAGE)
    raw_body = await request.body()
    signature = request.headers.get("X-Razorpay-Signature", "")
    if not signature:
        raise HTTPException(status_code=400, detail="Missing webhook signature")
    try:
        valid = razorpay_service.verify_webhook_signature(raw_body, signature)
    except razorpay_service.PaymentNotConfigured as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if not valid:
        raise HTTPException(status_code=400, detail="Invalid webhook signature")

    try:
        event = json.loads(raw_body)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="Invalid webhook payload") from exc

    event_name = str(event.get("event") or "")
    payload = event.get("payload") or {}

    if event_name.startswith("payment."):
        entity = (payload.get("payment") or {}).get("entity") or {}
        order_id = str(entity.get("order_id") or "")
        payment_id = str(entity.get("id") or "")
        transaction = (
            db.query(PaymentTransaction)
            .filter(PaymentTransaction.provider_order_id == order_id)
            .first()
        )
        if transaction is None:
            return {"status": "ignored", "reason": "unknown order"}
        if event_name in {"payment.captured", "payment.authorized"}:
            if transaction.status in {"paid", "refunded"}:
                return {"status": "ignored", "reason": "duplicate payment event"}
            result = subscription_service.apply_successful_payment(
                db, transaction, payment_id
            )
            db.commit()
            return {
                "status": "processed",
                "purpose": result["purpose"],
                "transaction_id": transaction.id,
            }
        if event_name == "payment.failed":
            if transaction.status in {"paid", "refunded"}:
                return {"status": "ignored", "reason": "payment already settled"}
            transaction.status = "failed"
            transaction.failure_reason = str(
                entity.get("error_description") or "Payment failed"
            )
            db.commit()
            return {"status": "processed", "transaction_id": transaction.id}
        return {"status": "ignored", "reason": "unsupported payment event"}

    if event_name == "refund.processed":
        entity = (payload.get("refund") or {}).get("entity") or {}
        payment_id = str(entity.get("payment_id") or "")
        transaction = (
            db.query(PaymentTransaction)
            .filter(PaymentTransaction.provider_payment_id == payment_id)
            .first()
        )
        if transaction is None:
            return {"status": "ignored", "reason": "unknown payment"}
        if transaction.status == "refunded":
            return {"status": "ignored", "reason": "duplicate refund event"}
        subscription_service.mark_refunded(db, transaction, payment_id)
        db.commit()
        return {"status": "processed", "transaction_id": transaction.id}

    return {"status": "ignored", "reason": "unsupported event"}

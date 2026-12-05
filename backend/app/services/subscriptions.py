from __future__ import annotations

import calendar
from datetime import datetime, timezone
from typing import TypedDict

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import (
    Invoice,
    PaymentTransaction,
    PremiumReportPurchase,
    RevenueEvent,
    SubscriptionPlan,
    SubscriptionUsage,
    User,
    UserSubscription,
)

UNLIMITED = -1


class PlanDefinition(TypedDict):
    code: str
    name: str
    name_kn: str
    name_hi: str
    description: str
    price_monthly: int
    price_yearly: int
    audience: str
    sort_order: int
    limits: dict[str, int | bool]
    features: list[str]


PLAN_DEFINITIONS: list[PlanDefinition] = [
    {
        "code": "free",
        "name": "Free",
        "name_kn": "ಉಚಿತ",
        "name_hi": "निःशुल्क",
        "description": "Explore government schemes, basic market information and plan your first steps.",
        "price_monthly": 0,
        "price_yearly": 0,
        "audience": "all",
        "sort_order": 0,
        "limits": {
            "recommendations_per_month": 3,
            "ai_queries_per_month": 5,
            "feasibility_reports_per_month": 0,
            "advanced_market": False,
            "advanced_competitor": False,
            "whatsapp_assistant": False,
            "priority_support": False,
        },
        "features": [
            "3 business recommendations per month",
            "Basic market and competitor information",
            "5 AI advisor questions per month",
            "Government scheme and loan information",
            "Basic EMI and repayment calculator",
            "Basic dashboard and report preview",
        ],
    },
    {
        "code": "basic",
        "name": "Basic",
        "name_kn": "ಮೂಲ",
        "name_hi": "बेसिक",
        "description": "For entrepreneurs ready to validate an idea and prepare a loan-ready plan.",
        "price_monthly": 29,
        "price_yearly": 249,
        "audience": "all",
        "sort_order": 10,
        "limits": {
            "recommendations_per_month": 10,
            "ai_queries_per_month": 30,
            "feasibility_reports_per_month": 1,
            "advanced_market": True,
            "advanced_competitor": True,
            "whatsapp_assistant": False,
            "priority_support": False,
        },
        "features": [
            "10 business recommendations per month",
            "Advanced market and competitor analysis",
            "30 AI advisor questions per month",
            "1 detailed feasibility report per month",
            "Investment calculator and risk analysis",
            "Advanced loan recommendations and growth suggestions",
        ],
    },
    {
        "code": "growth",
        "name": "Growth",
        "name_kn": "ಬೆಳವಣಿಗೆ",
        "name_hi": "ग्रोथ",
        "description": "For established micro-enterprises that need deeper intelligence and priority help.",
        "price_monthly": 79,
        "price_yearly": 699,
        "audience": "all",
        "sort_order": 20,
        "limits": {
            "recommendations_per_month": UNLIMITED,
            "ai_queries_per_month": 100,
            "feasibility_reports_per_month": 3,
            "advanced_market": True,
            "advanced_competitor": True,
            "whatsapp_assistant": True,
            "priority_support": True,
        },
        "features": [
            "Unlimited business recommendations with fair use",
            "100 AI advisor questions per month",
            "3 detailed feasibility reports per month",
            "Advanced market intelligence",
            "Risk analysis and what-if simulator",
            "Growth dashboard and WhatsApp AI assistant",
            "Priority support",
        ],
    },
    {
        "code": "student",
        "name": "Student",
        "name_kn": "ವಿದ್ಯಾರ್ಥಿ",
        "name_hi": "छात्र",
        "description": "Affordable planning support for students exploring rural enterprise.",
        "price_monthly": 19,
        "price_yearly": 0,
        "audience": "student",
        "sort_order": 30,
        "limits": {
            "recommendations_per_month": 10,
            "ai_queries_per_month": 30,
            "feasibility_reports_per_month": 1,
            "advanced_market": True,
            "advanced_competitor": True,
            "whatsapp_assistant": False,
            "priority_support": False,
        },
        "features": [
            "10 business recommendations per month",
            "Advanced market and competitor analysis",
            "30 AI advisor questions per month",
            "1 detailed feasibility report per month",
            "Student-friendly business planning tools",
        ],
    },
    {
        "code": "women_entrepreneur",
        "name": "Women Entrepreneur",
        "name_kn": "ಮಹಿಳಾ ಉದ್ಯಮಿ",
        "name_hi": "महिला उद्यमी",
        "description": "Discounted access for women entrepreneurs building local businesses.",
        "price_monthly": 19,
        "price_yearly": 0,
        "audience": "women",
        "sort_order": 40,
        "limits": {
            "recommendations_per_month": 10,
            "ai_queries_per_month": 30,
            "feasibility_reports_per_month": 1,
            "advanced_market": True,
            "advanced_competitor": True,
            "whatsapp_assistant": False,
            "priority_support": False,
        },
        "features": [
            "10 business recommendations per month",
            "Advanced market and competitor analysis",
            "30 AI advisor questions per month",
            "1 detailed feasibility report per month",
            "Women-focused finance and scheme guidance",
        ],
    },
    {
        "code": "shg_group",
        "name": "SHG Group",
        "name_kn": "ಸ್ವಸಹಾಯ ಗುಂಪು",
        "name_hi": "स्वयं सहायता समूह",
        "description": "One shared plan for a self-help group of up to 5 members.",
        "price_monthly": 49,
        "price_yearly": 0,
        "audience": "shg",
        "sort_order": 50,
        "limits": {
            "recommendations_per_month": 10,
            "ai_queries_per_month": 30,
            "feasibility_reports_per_month": 1,
            "advanced_market": True,
            "advanced_competitor": True,
            "whatsapp_assistant": False,
            "priority_support": False,
            "member_limit": 5,
        },
        "features": [
            "Up to 5 group members",
            "10 business recommendations per month",
            "Advanced market and competitor analysis",
            "30 AI advisor questions per month",
            "1 detailed feasibility report per month",
            "Group enterprise planning support",
        ],
    },
]

REPORT_DEFINITIONS = [
    {
        "type": "feasibility",
        "name": "Business Feasibility Report",
        "description": "A detailed viability report with market, competition, cost and repayment analysis.",
        "price": 19,
        "features": ["Full feasibility analysis", "Loan-ready projections", "PDF download"],
    },
    {
        "type": "competitor",
        "name": "Competitor Analysis Report",
        "description": "Nearby competitor mapping, category gaps, pricing signals and positioning guidance.",
        "price": 15,
        "features": ["Competitor map summary", "Category gap analysis", "Positioning guidance"],
    },
    {
        "type": "demand",
        "name": "Local Market Demand Report",
        "description": "A focused demand study for your village catchment and chosen business category.",
        "price": 19,
        "features": ["Catchment demand estimate", "Customer potential", "Demand risks"],
    },
    {
        "type": "financial_projection",
        "name": "Financial Projection Report",
        "description": "Revenue, expense, profit, break-even and cash-flow projections for your plan.",
        "price": 29,
        "features": ["3-year projection", "Break-even analysis", "Cash-flow view"],
    },
    {
        "type": "complete_business_plan",
        "name": "Complete Business Plan",
        "description": "A comprehensive bank-ready business plan combining feasibility, finance and action steps.",
        "price": 49,
        "features": ["Full business plan", "Financial and risk sections", "Bank submission-ready PDF"],
    },
]

METRIC_CONFIG = {
    "recommendations": ("recommendations_per_month", "recommendations_used"),
    "ai_queries": ("ai_queries_per_month", "ai_queries_used"),
    "feasibility_reports": (
        "feasibility_reports_per_month",
        "feasibility_reports_used",
    ),
}


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _add_cycle(start: datetime, cycle: str) -> datetime:
    months = 12 if cycle == "yearly" else 1
    month_index = start.month - 1 + months
    year = start.year + month_index // 12
    month = month_index % 12 + 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    return start.replace(year=year, month=month, day=day)


def seed_plans(db: Session) -> None:
    for item in PLAN_DEFINITIONS:
        plan = db.query(SubscriptionPlan).filter(SubscriptionPlan.code == item["code"]).first()
        if plan is None:
            plan = SubscriptionPlan(code=item["code"])
            db.add(plan)
        plan.name = item["name"]
        plan.name_kn = item["name_kn"]
        plan.name_hi = item["name_hi"]
        plan.description = item["description"]
        plan.price_monthly = item["price_monthly"]
        plan.price_yearly = item["price_yearly"]
        plan.audience = item["audience"]
        plan.limits = item["limits"]
        plan.features = item["features"]
        plan.sort_order = item["sort_order"]
        plan.is_active = True
    db.commit()


def get_plan_by_code(db: Session, code: str) -> SubscriptionPlan | None:
    return (
        db.query(SubscriptionPlan)
        .filter(SubscriptionPlan.code == code, SubscriptionPlan.is_active.is_(True))
        .first()
    )


def report_catalog() -> list[dict]:
    return list(REPORT_DEFINITIONS)


def get_report_definition(report_type: str) -> dict | None:
    return next((item for item in REPORT_DEFINITIONS if item["type"] == report_type), None)


def _new_subscription(
    db: Session, user: User, plan: SubscriptionPlan, cycle: str, source: str
) -> UserSubscription:
    start = now_utc()
    subscription = UserSubscription(
        user_id=user.id,
        plan_id=plan.id,
        status="active",
        billing_cycle=cycle,
        started_at=start,
        current_period_start=start,
        current_period_end=_add_cycle(start, cycle),
        source=source,
    )
    db.add(subscription)
    db.flush()
    db.add(
        SubscriptionUsage(
            user_id=user.id,
            subscription_id=subscription.id,
            period_start=subscription.current_period_start,
            period_end=subscription.current_period_end,
        )
    )
    db.commit()
    db.refresh(subscription)
    return subscription


def get_active_subscription(db: Session, user: User) -> UserSubscription:
    subscription = (
        db.query(UserSubscription)
        .filter(
            UserSubscription.user_id == user.id,
            UserSubscription.status == "active",
        )
        .order_by(UserSubscription.current_period_end.desc())
        .first()
    )
    if subscription is not None and _aware(subscription.current_period_end) <= now_utc():
        subscription.status = "expired"
        db.commit()
        subscription = None
    if subscription is None:
        free_plan = get_plan_by_code(db, "free")
        if free_plan is None:
            seed_plans(db)
            free_plan = get_plan_by_code(db, "free")
        if free_plan is None:
            raise HTTPException(status_code=500, detail="Free plan is not configured")
        subscription = _new_subscription(db, user, free_plan, "monthly", "free")
    return subscription


def get_usage(
    db: Session, subscription: UserSubscription
) -> SubscriptionUsage:
    usage = (
        db.query(SubscriptionUsage)
        .filter(SubscriptionUsage.subscription_id == subscription.id)
        .order_by(SubscriptionUsage.period_start.desc())
        .first()
    )
    if usage is None:
        usage = SubscriptionUsage(
            user_id=subscription.user_id,
            subscription_id=subscription.id,
            period_start=subscription.current_period_start,
            period_end=subscription.current_period_end,
        )
        db.add(usage)
        db.commit()
        db.refresh(usage)
    return usage


def plan_for_user(
    db: Session, user: User
) -> tuple[UserSubscription, SubscriptionPlan, SubscriptionUsage]:
    subscription = get_active_subscription(db, user)
    plan = db.get(SubscriptionPlan, subscription.plan_id)
    if plan is None:
        raise HTTPException(status_code=500, detail="Subscription plan is not configured")
    return subscription, plan, get_usage(db, subscription)


def _limit_value(plan: SubscriptionPlan, metric: str) -> int | None:
    key, _ = METRIC_CONFIG[metric]
    raw = (plan.limits or {}).get(key)
    if raw is None:
        return None
    value = int(raw)
    return None if value < 0 else value


def quota_snapshot(db: Session, user: User) -> dict:
    subscription, plan, usage = plan_for_user(db, user)
    result: dict[str, int | None] = {}
    for metric, (_, used_attr) in METRIC_CONFIG.items():
        limit = _limit_value(plan, metric)
        used = int(getattr(usage, used_attr))
        result[f"{metric}_used"] = used
        result[f"{metric}_limit"] = limit
        result[f"{metric}_remaining"] = None if limit is None else max(limit - used, 0)
    return result


def consume_quota(db: Session, user: User, metric: str, amount: int = 1) -> SubscriptionUsage:
    subscription, _, usage = plan_for_user(db, user)
    _, used_attr = METRIC_CONFIG[metric]
    setattr(usage, used_attr, int(getattr(usage, used_attr)) + amount)
    return usage


def enforce_quota(
    db: Session, user: User, metric: str, requested: int = 1
) -> tuple[int | None, int]:
    subscription, plan, usage = plan_for_user(db, user)
    _, used_attr = METRIC_CONFIG[metric]
    limit = _limit_value(plan, metric)
    used = int(getattr(usage, used_attr))
    remaining = None if limit is None else max(limit - used, 0)
    if remaining is not None and remaining <= 0:
        label = {
            "recommendations": "business recommendations",
            "ai_queries": "AI advisor questions",
            "feasibility_reports": "detailed feasibility reports",
        }[metric]
        raise HTTPException(
            status_code=402,
            detail=(
                f"Monthly limit reached for {label}. Upgrade your plan or purchase a report "
                "from Plans & Pricing."
            ),
        )
    if remaining is None:
        return None, requested
    return remaining, min(requested, remaining)


def activate_subscription(
    db: Session,
    user: User,
    transaction: PaymentTransaction,
    plan: SubscriptionPlan,
    cycle: str,
) -> UserSubscription:
    db.query(UserSubscription).filter(
        UserSubscription.user_id == user.id,
        UserSubscription.status == "active",
    ).update({"status": "expired"})
    subscription = UserSubscription(
        user_id=user.id,
        plan_id=plan.id,
        status="active",
        billing_cycle=cycle,
        started_at=now_utc(),
        current_period_start=now_utc(),
        current_period_end=_add_cycle(now_utc(), cycle),
        source="razorpay",
        last_payment_transaction_id=transaction.id,
    )
    db.add(subscription)
    db.flush()
    db.add(
        SubscriptionUsage(
            user_id=user.id,
            subscription_id=subscription.id,
            period_start=subscription.current_period_start,
            period_end=subscription.current_period_end,
        )
    )
    return subscription


def invoice_number(db: Session, transaction: PaymentTransaction) -> str:
    stamp = now_utc().strftime("%Y%m")
    sequence = int(db.query(func.count(Invoice.id)).scalar() or 0) + 1
    return f"INV-{stamp}-{sequence:05d}-{transaction.id[:4].upper()}"


def create_invoice(
    db: Session,
    user: User,
    transaction: PaymentTransaction,
    line_items: list[dict],
) -> Invoice:
    existing = (
        db.query(Invoice)
        .filter(Invoice.transaction_id == transaction.id)
        .first()
    )
    if existing is not None:
        return existing
    invoice = Invoice(
        invoice_number=invoice_number(db, transaction),
        user_id=user.id,
        transaction_id=transaction.id,
        subtotal=transaction.amount,
        tax=0,
        total=transaction.amount,
        currency=transaction.currency,
        status="paid" if transaction.status == "paid" else "issued",
        line_items=line_items,
        billing_name=user.full_name,
        billing_email=user.email,
        issued_at=now_utc(),
        paid_at=transaction.paid_at,
    )
    db.add(invoice)
    db.flush()
    return invoice


def apply_successful_payment(
    db: Session,
    transaction: PaymentTransaction,
    provider_payment_id: str,
) -> dict:
    if transaction.status == "paid":
        existing_invoice = (
            db.query(Invoice)
            .filter(Invoice.transaction_id == transaction.id)
            .first()
        )
        purchase = (
            db.query(PremiumReportPurchase)
            .filter(PremiumReportPurchase.payment_transaction_id == transaction.id)
            .first()
        )
        return {
            "purpose": transaction.purpose,
            "subscription_id": (
                transaction.notes.get("subscription_id")
                if transaction.purpose == "subscription"
                else None
            ),
            "purchase_id": purchase.id if purchase else None,
            "invoice_id": existing_invoice.id if existing_invoice else None,
        }

    user = db.get(User, transaction.user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    transaction.status = "paid"
    transaction.paid_at = now_utc()
    transaction.provider_payment_id = provider_payment_id

    db.add(
        RevenueEvent(
            user_id=user.id,
            event_type="subscription" if transaction.purpose == "subscription" else "report_sale",
            amount=transaction.amount,
            currency=transaction.currency,
            status="recorded",
            reference_id=transaction.id,
            note="Razorpay payment verified",
        )
    )

    subscription_id = None
    purchase_id = None
    line_items: list[dict] = []

    if transaction.purpose == "subscription":
        plan = db.get(SubscriptionPlan, transaction.plan_id) if transaction.plan_id else None
        if plan is None:
            raise HTTPException(status_code=400, detail="Subscription plan not found")
        cycle = str(transaction.notes.get("billing_cycle") or "monthly")
        subscription = activate_subscription(db, user, transaction, plan, cycle)
        subscription_id = subscription.id
        transaction.notes = {
            **(transaction.notes or {}),
            "subscription_id": subscription.id,
            "plan_code": plan.code,
            "billing_cycle": cycle,
        }
        line_items.append(
            {
                "description": f"{plan.name} plan ({cycle})",
                "amount": transaction.amount,
                "quantity": 1,
            }
        )
    else:
        purchase = (
            db.query(PremiumReportPurchase)
            .filter(PremiumReportPurchase.payment_transaction_id == transaction.id)
            .first()
        )
        if purchase is None:
            definition = get_report_definition(transaction.report_type or "")
            purchase = PremiumReportPurchase(
                user_id=user.id,
                report_type=transaction.report_type or "report",
                amount=transaction.amount,
                status="paid",
                payment_transaction_id=transaction.id,
                purchased_at=now_utc(),
            )
            db.add(purchase)
            db.flush()
            description = definition["name"] if definition else "Premium report"
        else:
            purchase.status = "paid"
            purchase.purchased_at = now_utc()
            description = purchase.report_type.replace("_", " ").title()
        purchase_id = purchase.id
        line_items.append(
            {
                "description": description,
                "amount": transaction.amount,
                "quantity": 1,
            }
        )

    invoice = create_invoice(db, user, transaction, line_items)
    invoice.status = "paid"
    invoice.paid_at = transaction.paid_at
    db.flush()

    return {
        "purpose": transaction.purpose,
        "subscription_id": subscription_id,
        "purchase_id": purchase_id,
        "invoice_id": invoice.id,
    }


def mark_refunded(
    db: Session, transaction: PaymentTransaction, provider_payment_id: str | None = None
) -> None:
    transaction.status = "refunded"
    transaction.refunded_at = now_utc()
    if provider_payment_id:
        transaction.provider_payment_id = provider_payment_id
    invoice = db.query(Invoice).filter(Invoice.transaction_id == transaction.id).first()
    if invoice is not None:
        invoice.status = "refunded"
    purchase = (
        db.query(PremiumReportPurchase)
        .filter(PremiumReportPurchase.payment_transaction_id == transaction.id)
        .first()
    )
    if purchase is not None:
        purchase.status = "refunded"
    if transaction.purpose == "subscription":
        subscription = (
            db.query(UserSubscription)
            .filter(
                UserSubscription.user_id == transaction.user_id,
                UserSubscription.last_payment_transaction_id == transaction.id,
            )
            .first()
        )
        if subscription is not None:
            subscription.status = "cancelled"
            subscription.cancelled_at = now_utc()

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.config import settings
from app.core.security import client_ip, require_roles
from app.models import (
    AIConversation,
    Application,
    AuditLog,
    BusinessCategory,
    FeasibilityReport,
    GovernmentScheme,
    Institution,
    LoanCalculation,
    LoanEnquiry,
    PaymentTransaction,
    PremiumReportPurchase,
    RevenueEvent,
    SubscriptionPlan,
    UserSubscription,
    MarketAnalysis,
    User,
)
from app.schemas import CategoryUpsert, RoleUpdate, SchemeUpdate, UserOut
from app.integrations import bank_service
from app.services.audit import log_action

router = APIRouter(prefix="/admin", tags=["admin"])


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _recent_months(count: int = 6) -> list[tuple[int, int, str]]:
    current = datetime.now(timezone.utc)
    months: list[tuple[int, int, str]] = []
    year, month = current.year, current.month
    for _ in range(count):
        months.append((year, month, datetime(year, month, 1).strftime("%b %Y")))
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    return list(reversed(months))


@router.get("/dashboard")
def admin_dashboard(
    user: User = Depends(require_roles("administrator")), db: Session = Depends(get_db)
):
    users_by_role: dict[str, int] = {
        str(role): int(count)
        for role, count in db.query(User.role, func.count(User.id)).group_by(User.role).all()
    }
    total_users = db.query(func.count(User.id)).scalar() or 0
    ai_messages = db.query(func.count(AIConversation.id)).scalar() or 0
    recent_actions = (
        db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(15).all()
    )
    revenue_by_type: dict[str, float] = {
        str(event_type): float(total or 0)
        for event_type, total in db.query(RevenueEvent.event_type, func.coalesce(func.sum(RevenueEvent.amount), 0)).group_by(RevenueEvent.event_type).all()
    }
    recorded_total = float(sum(revenue_by_type.values()))
    return {
        "stats": {
            "total_users": total_users,
            "users_by_role": users_by_role,
            "reports": db.query(func.count(FeasibilityReport.id)).scalar() or 0,
            "market_analyses": db.query(func.count(MarketAnalysis.id)).scalar() or 0,
            "loan_calculations": db.query(func.count(LoanCalculation.id)).scalar() or 0,
            "ai_conversations": ai_messages,
            "applications": db.query(func.count(Application.id)).scalar() or 0,
            "institutions": db.query(func.count(Institution.id)).scalar() or 0,
            "loan_enquiries": db.query(func.count(LoanEnquiry.id)).scalar() or 0,
            "pending_bank_integration": db.query(func.count(LoanEnquiry.id)).filter(LoanEnquiry.status == "Pending Bank Integration").scalar() or 0,
            "recorded_revenue": recorded_total,
        },
        "llm_mode": (
            f"{settings.ai_provider} · {settings.ai_model}"
            if settings.llm_enabled
            else "rule-based fallback"
        ),
        "data_mode": {
            "osm": "live when network available",
            "census": (
                "official Census 2011 API (live)"
                if settings.mospi_census_enabled
                else "demonstration estimates (not connected)"
            ),
            "agmarknet": "live when configured" if settings.AGMARKNET_URL else "not configured",
            "bank": bank_service.connect_status()["label"],
        },
        "revenue": {
            "by_type": {k: float(v) for k, v in revenue_by_type.items()},
            "total_recorded": recorded_total,
            "note": "Only recorded transactions are revenue. Counts are activity metrics.",
        },
        "recent_actions": [
            {
                "id": a.id,
                "action": a.action,
                "entity": a.entity,
                "actor_role": a.actor_role,
                "detail": a.detail,
                "created_at": a.created_at.isoformat(),
            }
            for a in recent_actions
        ],
    }


@router.get("/monetization")
def monetization_analytics(
    user: User = Depends(require_roles("administrator")), db: Session = Depends(get_db)
):
    now = datetime.now(timezone.utc)
    plans = db.query(SubscriptionPlan).all()
    plan_map = {plan.id: plan for plan in plans}
    plan_by_code = {plan.code: plan for plan in plans}

    all_subscriptions = db.query(UserSubscription).all()
    active_paid = [
        sub
        for sub in all_subscriptions
        if sub.status == "active"
        and (_aware(sub.current_period_end) or now) > now
        and plan_map.get(sub.plan_id)
        and plan_map[sub.plan_id].code != "free"
    ]
    paid_user_ids = {sub.user_id for sub in active_paid}
    total_users = int(db.query(func.count(User.id)).scalar() or 0)
    free_users = max(total_users - len(paid_user_ids), 0)

    mrr = 0.0
    plan_subscriber_counts: dict[str, int] = {}
    for sub in active_paid:
        sub_plan = plan_map[sub.plan_id]
        monthly = (
            sub_plan.price_yearly / 12
            if sub.billing_cycle == "yearly"
            else sub_plan.price_monthly
        )
        mrr += monthly
        plan_subscriber_counts[sub_plan.code] = (
            plan_subscriber_counts.get(sub_plan.code, 0) + 1
        )

    paid_transactions = (
        db.query(PaymentTransaction)
        .filter(PaymentTransaction.status == "paid")
        .all()
    )
    total_revenue = float(sum(t.amount for t in paid_transactions))
    subscription_transactions = [
        t for t in paid_transactions if t.purpose == "subscription"
    ]
    report_transactions = [t for t in paid_transactions if t.purpose == "report"]
    report_revenue = float(sum(t.amount for t in report_transactions))
    failed_payments = int(
        db.query(func.count(PaymentTransaction.id))
        .filter(PaymentTransaction.status == "failed")
        .scalar()
        or 0
    )
    premium_reports_sold = int(
        db.query(func.count(PremiumReportPurchase.id))
        .filter(PremiumReportPurchase.status.in_(["paid", "consumed"]))
        .scalar()
        or 0
    )

    paid_subscriptions = [
        sub
        for sub in all_subscriptions
        if plan_map.get(sub.plan_id) and plan_map[sub.plan_id].code != "free"
    ]
    cancelled_subscriptions = sum(
        1 for sub in paid_subscriptions if sub.cancelled_at is not None
    )

    revenue_by_plan: dict[str, float] = {}
    for txn in subscription_transactions:
        plan_for_txn = plan_map.get(txn.plan_id) if txn.plan_id else None
        code = plan_for_txn.code if plan_for_txn else "unknown"
        revenue_by_plan[code] = revenue_by_plan.get(code, 0) + float(txn.amount)

    revenue_by_report: dict[str, float] = {}
    report_sales_by_type: dict[str, int] = {}
    for txn in report_transactions:
        report_key = txn.report_type or "unknown"
        revenue_by_report[report_key] = revenue_by_report.get(report_key, 0) + float(
            txn.amount
        )
        report_sales_by_type[report_key] = report_sales_by_type.get(report_key, 0) + 1

    months = _recent_months()
    monthly_revenue = {key[:2]: 0.0 for key in months}
    monthly_subscriptions = {key[:2]: 0 for key in months}
    subscriber_growth = {key[:2]: 0 for key in months}
    for txn in paid_transactions:
        stamp = _aware(txn.paid_at or txn.created_at)
        if stamp is None:
            continue
        month_key = (stamp.year, stamp.month)
        if month_key in monthly_revenue:
            monthly_revenue[month_key] += float(txn.amount)
    for txn in subscription_transactions:
        stamp = _aware(txn.paid_at or txn.created_at)
        if stamp is None:
            continue
        month_key = (stamp.year, stamp.month)
        if month_key in monthly_subscriptions:
            monthly_subscriptions[month_key] += 1
    for sub in paid_subscriptions:
        stamp = _aware(sub.started_at)
        if stamp is None:
            continue
        sub_key = (stamp.year, stamp.month)
        if sub_key in subscriber_growth:
            subscriber_growth[sub_key] += 1

    recent = (
        db.query(PaymentTransaction)
        .order_by(PaymentTransaction.created_at.desc())
        .limit(12)
        .all()
    )
    plan_rows = []
    for code, count in sorted(
        plan_subscriber_counts.items(),
        key=lambda item: item[1],
        reverse=True,
    ):
        plan_for_code = plan_by_code.get(code)
        plan_rows.append(
            {
                "plan": code,
                "name": plan_for_code.name if plan_for_code else code,
                "subscribers": count,
            }
        )
    revenue_plan_rows = [
        {
            "plan": code,
            "name": plan_by_code[code].name if code in plan_by_code else code,
            "revenue": round(amount, 2),
        }
        for code, amount in sorted(
            revenue_by_plan.items(), key=lambda item: item[1], reverse=True
        )
    ]
    report_rows = [
        {
            "type": code,
            "name": code.replace("_", " ").title(),
            "revenue": round(amount, 2),
            "purchases": report_sales_by_type.get(code, 0),
        }
        for code, amount in sorted(
            revenue_by_report.items(), key=lambda item: item[1], reverse=True
        )
    ]
    conversion_rate = (
        round((len(paid_user_ids) / total_users) * 100, 2) if total_users else 0
    )
    cancellation_rate = (
        round((cancelled_subscriptions / len(paid_subscriptions)) * 100, 2)
        if paid_subscriptions
        else 0
    )

    return {
        "stats": {
            "total_revenue": round(total_revenue, 2),
            "mrr": round(mrr, 2),
            "arr": round(mrr * 12, 2),
            "total_users": total_users,
            "free_users": free_users,
            "paid_users": len(paid_user_ids),
            "conversion_rate": conversion_rate,
            "cancellation_rate": cancellation_rate,
            "failed_payments": failed_payments,
            "premium_report_revenue": round(report_revenue, 2),
            "premium_reports_sold": premium_reports_sold,
            "active_paid_subscriptions": len(active_paid),
        },
        "payment_gateway": {
            "mode": settings.razorpay_mode,
            "configured": settings.razorpay_configured,
            "message": (
                "Razorpay checkout is configured."
                if settings.razorpay_configured
                else "Payment Gateway Configuration Pending"
            ),
        },
        "monthly_revenue": [
            {
                "month": label,
                "revenue": round(monthly_revenue[(year, month)], 2),
                "subscriptions": monthly_subscriptions[(year, month)],
            }
            for year, month, label in months
        ],
        "subscriber_growth": [
            {"month": label, "subscribers": subscriber_growth[(year, month)]}
            for year, month, label in months
        ],
        "plan_subscribers": plan_rows,
        "revenue_by_plan": revenue_plan_rows,
        "revenue_by_report": report_rows,
        "recent_transactions": [
            {
                "id": txn.id,
                "purpose": txn.purpose,
                "description": (
                    plan_map[txn.plan_id].name
                    if txn.plan_id and txn.plan_id in plan_map
                    else (txn.report_type or "").replace("_", " ").title()
                ),
                "amount": txn.amount,
                "currency": txn.currency,
                "status": txn.status,
                "created_at": txn.created_at.isoformat(),
            }
            for txn in recent
        ],
    }


@router.get("/users", response_model=list[UserOut])
def list_users(
    user: User = Depends(require_roles("administrator")),
    db: Session = Depends(get_db),
    q: str | None = None,
):
    query = db.query(User)
    if q:
        like = f"%{q.lower()}%"
        query = query.filter(
            (func.lower(User.full_name).like(like))
            | (func.lower(User.email).like(like))
            | (User.mobile.like(like))
        )
    return query.order_by(User.created_at.desc()).limit(200).all()


@router.patch("/users/{user_id}/role", response_model=UserOut)
def set_role(
    user_id: str,
    payload: RoleUpdate,
    request: Request,
    admin: User = Depends(require_roles("administrator")),
    db: Session = Depends(get_db),
):
    if payload.role not in {"entrepreneur", "institutional_officer", "administrator"}:
        raise HTTPException(status_code=400, detail="Invalid role")
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    old = target.role
    target.role = payload.role
    log_action(
        db, admin, "user_role_changed", "user", target.id,
        {"from": old, "to": payload.role}, client_ip(request),
    )
    db.commit()
    db.refresh(target)
    return target


@router.patch("/users/{user_id}/active", response_model=UserOut)
def toggle_active(
    user_id: str,
    request: Request,
    admin: User = Depends(require_roles("administrator")),
    db: Session = Depends(get_db),
):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    target.is_active = not target.is_active
    log_action(
        db, admin, "user_active_toggled", "user", target.id,
        {"is_active": target.is_active}, client_ip(request),
    )
    db.commit()
    db.refresh(target)
    return target


@router.get("/institutions")
def list_institutions(
    user: User = Depends(require_roles("administrator")), db: Session = Depends(get_db)
):
    return [
        {
            "id": i.id,
            "name": i.name,
            "type": i.type,
            "state": i.state,
            "district": i.district,
            "contact_email": i.contact_email,
            "is_active": i.is_active,
            "created_at": i.created_at.isoformat(),
        }
        for i in db.query(Institution).order_by(Institution.name).all()
    ]


@router.post("/institutions", status_code=201)
def create_institution(
    payload: dict,
    request: Request,
    admin: User = Depends(require_roles("administrator")),
    db: Session = Depends(get_db),
):
    name = (payload.get("name") or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="Name is required")
    if db.query(Institution).filter(Institution.name == name).first():
        raise HTTPException(status_code=409, detail="Institution already exists")
    inst = Institution(
        name=name,
        type=payload.get("type", "bank"),
        state=payload.get("state", ""),
        district=payload.get("district", ""),
        contact_email=payload.get("contact_email", ""),
    )
    db.add(inst)
    log_action(db, admin, "institution_created", "institution", inst.id, {"name": name}, client_ip(request))
    db.commit()
    db.refresh(inst)
    return {"id": inst.id, "name": inst.name}


@router.get("/categories")
def admin_categories(
    user: User = Depends(require_roles("administrator")), db: Session = Depends(get_db)
):
    return [
        {
            "id": c.id,
            "slug": c.slug,
            "name": c.name,
            "name_kn": c.name_kn,
            "name_hi": c.name_hi,
            "icon": c.icon,
            "description": c.description,
            "is_active": c.is_active,
        }
        for c in db.query(BusinessCategory).order_by(BusinessCategory.name).all()
    ]


@router.post("/categories", status_code=201)
def upsert_category(
    payload: CategoryUpsert,
    request: Request,
    admin: User = Depends(require_roles("administrator")),
    db: Session = Depends(get_db),
):
    cat = db.query(BusinessCategory).filter(BusinessCategory.slug == payload.slug).first()
    if cat:
        for field, value in payload.model_dump().items():
            setattr(cat, field, value)
        action = "category_updated"
    else:
        cat = BusinessCategory(**payload.model_dump())
        db.add(cat)
        action = "category_created"
    log_action(db, admin, action, "business_category", cat.id, {"slug": payload.slug}, client_ip(request))
    db.commit()
    db.refresh(cat)
    return {"id": cat.id, "slug": cat.slug, "name": cat.name}


@router.get("/schemes")
def admin_schemes(
    user: User = Depends(require_roles("administrator")), db: Session = Depends(get_db)
):
    return db.query(GovernmentScheme).all()


@router.patch("/schemes/{scheme_id}")
def update_scheme(
    scheme_id: str,
    payload: SchemeUpdate,
    request: Request,
    admin: User = Depends(require_roles("administrator")),
    db: Session = Depends(get_db),
):
    scheme = db.get(GovernmentScheme, scheme_id)
    if not scheme:
        raise HTTPException(status_code=404, detail="Scheme not found")
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(scheme, field, value)
    log_action(
        db, admin, "scheme_updated", "government_scheme", scheme.id, changes, client_ip(request)
    )
    db.commit()
    return {"message": "Scheme updated", "changes": changes}


@router.get("/audit-logs")
def audit_logs(
    user: User = Depends(require_roles("administrator")),
    db: Session = Depends(get_db),
    limit: int = 100,
):
    rows = (
        db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(limit, 500)).all()
    )
    return [
        {
            "id": a.id,
            "actor_id": a.actor_id,
            "actor_role": a.actor_role,
            "action": a.action,
            "entity": a.entity,
            "entity_id": a.entity_id,
            "detail": a.detail,
            "ip_address": a.ip_address,
            "created_at": a.created_at.isoformat(),
        }
        for a in rows
    ]


@router.get("/data-sources")
def data_sources(user: User = Depends(require_roles("administrator"))):
    bank_status = bank_service.connect_status()
    return [
        {"name": "OpenStreetMap / Overpass", "status": "configured", "url": settings.OSM_OVERPASS_URL},
        {"name": "OpenStreetMap Nominatim", "status": "configured", "url": settings.OSM_NOMINATIM_URL},
        {"name": "Census of India / MoSPI", "status": "configured" if settings.mospi_census_enabled else "not configured", "url": settings.MOSPI_CENSUS_API_URL},
        {"name": "AGMARKNET", "status": "configured" if settings.AGMARKNET_URL else "not configured", "url": settings.AGMARKNET_URL},
        {"name": "AI Advisor", "status": f"configured ({settings.ai_provider})" if settings.llm_enabled else "rule-based fallback", "url": settings.ai_base_url},
        {
            "name": "Bank partner API",
            "status": bank_status["label"],
            "url": settings.BANK_API_BASE_URL if bank_status["state"] != "demo" else "",
        },
    ]

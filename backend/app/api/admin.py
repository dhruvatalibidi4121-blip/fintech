from __future__ import annotations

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
    BusinessRecommendation,
    FeasibilityReport,
    GovernmentScheme,
    Institution,
    LoanCalculation,
    LoanEnquiry,
    RevenueEvent,
    MarketAnalysis,
    User,
)
from app.schemas import CategoryUpsert, RoleUpdate, SchemeUpdate, UserOut
from app.integrations import bank_service
from app.services.audit import log_action

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/dashboard")
def admin_dashboard(
    user: User = Depends(require_roles("administrator")), db: Session = Depends(get_db)
):
    users_by_role = dict(
        db.query(User.role, func.count(User.id)).group_by(User.role).all()
    )
    total_users = db.query(func.count(User.id)).scalar() or 0
    ai_messages = db.query(func.count(AIConversation.id)).scalar() or 0
    recent_actions = (
        db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(15).all()
    )
    revenue_by_type = dict(db.query(RevenueEvent.event_type, func.coalesce(func.sum(RevenueEvent.amount), 0)).group_by(RevenueEvent.event_type).all())
    recorded_total = float(sum(float(v) for v in revenue_by_type.values()))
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
        "llm_mode": "llm" if settings.llm_enabled else "rule-based fallback",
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
        {"name": "LLM Advisor", "status": "configured" if settings.llm_enabled else "rule-based fallback", "url": settings.LLM_BASE_URL},
        {
            "name": "Bank partner API",
            "status": bank_status["label"],
            "url": settings.BANK_API_BASE_URL if bank_status["state"] != "demo" else "",
        },
    ]

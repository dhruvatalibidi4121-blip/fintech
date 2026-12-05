from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_roles
from app.models import (
    Application,
    BusinessCategory,
    BusinessRecommendation,
    FeasibilityReport,
    GovernmentScheme,
    Institution,
    LoanCalculation,
    MarketAnalysis,
    User,
)
from app.schemas import ApplicationOut
from app.services.audit import log_action

router = APIRouter(prefix="/institutional", tags=["institutional"])


@router.get("/dashboard")
def institutional_dashboard(
    user: User = Depends(require_roles("institutional_officer")),
    db: Session = Depends(get_db),
):
    total_entrepreneurs = (
        db.query(func.count(User.id)).filter(User.role == "entrepreneur").scalar() or 0
    )
    total_reports = db.query(func.count(FeasibilityReport.id)).scalar() or 0
    total_analyses = db.query(func.count(MarketAnalysis.id)).scalar() or 0
    total_loans = db.query(func.count(LoanCalculation.id)).scalar() or 0
    total_applications = db.query(func.count(Application.id)).scalar() or 0

    scheme_rows = (
        db.query(LoanCalculation.scheme_code, func.count(LoanCalculation.id))
        .group_by(LoanCalculation.scheme_code)
        .all()
    )
    scheme_split = [
        {"scheme": code or "unsupported", "count": count} for code, count in scheme_rows
    ]

    district_stats: dict[str, dict] = {}
    for analysis in db.query(MarketAnalysis).all():
        district = (analysis.payload or {}).get("district") or "Unknown"
        entry = district_stats.setdefault(district, {"analyses": 0, "demand_total": 0.0})
        entry["analyses"] += 1
        entry["demand_total"] += analysis.demand_index
    district_demand = [
        {
            "district": d,
            "analyses": v["analyses"],
            "avg_demand": round(v["demand_total"] / max(1, v["analyses"]), 1),
        }
        for d, v in sorted(district_stats.items(), key=lambda x: -x[1]["analyses"])
    ]

    category_rows = (
        db.query(BusinessRecommendation.category_slug, func.count(BusinessRecommendation.id))
        .group_by(BusinessRecommendation.category_slug)
        .all()
    )
    category_split = [
        {"category": cat, "count": int(count)} for cat, count in category_rows
    ]

    risk_counts = {"low": 0, "medium": 0, "high": 0}
    for rec in db.query(BusinessRecommendation).all():
        payload = rec.payload or {}
        level = payload.get("risk_level") or payload.get("competition_level") or "medium"
        risk_counts[level] = risk_counts.get(level, 0) + 1
    risk_summary = [{"level": k, "count": v} for k, v in risk_counts.items()]

    applications = (
        db.query(Application).order_by(Application.created_at.desc()).limit(50).all()
    )
    return {
        "stats": {
            "total_entrepreneurs": total_entrepreneurs,
            "reports_generated": total_reports,
            "market_analyses": total_analyses,
            "loan_calculations": total_loans,
            "applications": total_applications,
        },
        "scheme_split": scheme_split,
        "district_demand": district_demand,
        "category_split": category_split,
        "risk_summary": risk_summary,
        "recent_applications": [
            {
                "id": a.id,
                "user_id": a.user_id,
                "scheme_code": a.scheme_code,
                "requested_amount": a.requested_amount,
                "status": a.status,
                "created_at": a.created_at.isoformat(),
            }
            for a in applications
        ],
        "disclaimer": "AI recommendations are advisory and do not constitute loan approval.",
    }


@router.get("/reports")
def institutional_reports(
    user: User = Depends(require_roles("institutional_officer")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(FeasibilityReport)
        .order_by(FeasibilityReport.created_at.desc())
        .limit(100)
        .all()
    )
    user_map = {u.id: u.full_name for u in db.query(User).all()}
    return [
        {
            "id": r.id,
            "title": r.title,
            "business_name": r.business_name,
            "location_label": r.location_label,
            "status": r.status,
            "beneficiary": user_map.get(r.user_id, "—"),
            "summary": r.summary,
            "is_demo": r.is_demo,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.patch("/reports/{report_id}/status")
def update_report_status(
    report_id: str,
    payload: dict,
    user: User = Depends(require_roles("institutional_officer")),
    db: Session = Depends(get_db),
):
    report = db.get(FeasibilityReport, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    status = payload.get("status", "reviewed")
    if status not in {"draft", "generated", "under_review", "reviewed", "flagged"}:
        raise HTTPException(status_code=400, detail="Invalid status")
    report.status = status
    if payload.get("comment"):
        summary = dict(report.summary or {})
        summary["officer_comment"] = payload["comment"]
        report.summary = summary
    log_action(db, user, "report_status_updated", "feasibility_report", report.id, {"status": status})
    db.commit()
    return {"message": "Report status updated", "status": report.status}


@router.get("/institutions")
def list_institutions(
    user: User = Depends(require_roles("institutional_officer")),
    db: Session = Depends(get_db),
):
    return [
        {
            "id": i.id,
            "name": i.name,
            "type": i.type,
            "state": i.state,
            "district": i.district,
            "is_active": i.is_active,
        }
        for i in db.query(Institution).all()
    ]

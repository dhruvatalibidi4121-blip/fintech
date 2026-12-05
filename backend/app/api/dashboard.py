from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import (
    BusinessRecommendation,
    FeasibilityReport,
    LoanCalculation,
    MarketAnalysis,
    User,
)
from app.services import finance

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/entrepreneur")
def entrepreneur_dashboard(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    profile = user.profile
    capital = profile.available_capital if profile else 0.0
    latest_analysis = (
        db.query(MarketAnalysis)
        .filter(MarketAnalysis.user_id == user.id)
        .order_by(MarketAnalysis.created_at.desc())
        .first()
    )
    latest_loan = (
        db.query(LoanCalculation)
        .filter(LoanCalculation.user_id == user.id)
        .order_by(LoanCalculation.created_at.desc())
        .first()
    )
    recs = (
        db.query(BusinessRecommendation)
        .filter(BusinessRecommendation.user_id == user.id)
        .order_by(BusinessRecommendation.created_at.desc())
        .limit(20)
        .all()
    )
    # De-duplicate to latest per business name
    seen: set[str] = set()
    unique_recs = []
    for r in recs:
        if r.business_name in seen:
            continue
        seen.add(r.business_name)
        unique_recs.append(r)

    reports = (
        db.query(FeasibilityReport)
        .filter(FeasibilityReport.user_id == user.id)
        .order_by(FeasibilityReport.created_at.desc())
        .all()
    )

    projected = None
    if capital > 0:
        try:
            projected = finance.calculate_loan(float(capital))
        except ValueError:
            projected = None
    elif latest_loan:
        projected = latest_loan.payload

    return {
        "user": {
            "name": user.full_name,
            "language": user.language,
            "location": ", ".join(
                filter(None, [profile.village if profile else "", profile.district if profile else "", profile.state if profile else ""])
            ),
        },
        "stats": {
            "available_margin_capital": capital,
            "estimated_project_cost": (projected or {}).get("project_cost", latest_loan.project_cost if latest_loan else 0),
            "potential_loan_eligibility": (projected or {}).get("eligible_loan", latest_loan.eligible_loan if latest_loan else 0),
            "business_opportunities": len(unique_recs),
            "saved_reports": len(reports),
        },
        "market": {
            "demand_index": latest_analysis.demand_index if latest_analysis else None,
            "competitor_count": latest_analysis.competitor_count if latest_analysis else None,
            "population": latest_analysis.population if latest_analysis else None,
            "village": (latest_analysis.payload or {}).get("village", "") if latest_analysis else "",
            "is_demo": latest_analysis.is_demo if latest_analysis else None,
            "analysis_id": latest_analysis.id if latest_analysis else None,
        } if latest_analysis else None,
        "loan": {
            "scheme": latest_loan.payload.get("scheme") if latest_loan else None,
            "project_cost": latest_loan.project_cost if latest_loan else None,
            "eligible_loan": latest_loan.eligible_loan if latest_loan else None,
            "quarterly_instalment": latest_loan.quarterly_instalment if latest_loan else None,
            "total_repayment": latest_loan.total_repayment if latest_loan else None,
            "loan_id": latest_loan.id if latest_loan else None,
        } if latest_loan else None,
        "recommendations": [
            {
                "id": r.id,
                "business_name": r.business_name,
                "category_slug": r.category_slug,
                "opportunity_score": r.opportunity_score,
                "estimated_investment": r.estimated_investment,
                "monthly_profit": r.monthly_profit,
                "demand_level": r.demand_level,
                "competition_level": r.competition_level,
                "reasoning": r.reasoning,
            }
            for r in unique_recs[:5]
        ],
        "recent_reports": [
            {
                "id": rpt.id,
                "title": rpt.title,
                "business_name": rpt.business_name,
                "status": rpt.status,
                "created_at": rpt.created_at.isoformat(),
            }
            for rpt in reports[:5]
        ],
    }


@router.get("/trends")
def dashboard_trends(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Aggregate monthly activity for the dashboard charts."""
    recs = (
        db.query(BusinessRecommendation)
        .filter(BusinessRecommendation.user_id == user.id)
        .all()
    )
    by_category: dict[str, float] = {}
    for r in recs:
        by_category[r.category_slug] = max(
            by_category.get(r.category_slug, 0), r.opportunity_score
        )
    return {
        "opportunity_by_category": [
            {"category": k, "score": round(v, 1)} for k, v in sorted(
                by_category.items(), key=lambda x: x[1], reverse=True
            )
        ]
    }

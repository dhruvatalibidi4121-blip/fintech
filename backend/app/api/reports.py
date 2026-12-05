from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import (
    BusinessRecommendation,
    CompetitorLocation,
    FeasibilityReport,
    LoanCalculation,
    MarketAnalysis,
    PremiumReportPurchase,
    User,
)
from app.schemas import ReportCreate, ReportOut
from app.services import finance
from app.services import subscriptions as subscription_service
from app.services.report import build_report

router = APIRouter(prefix="/reports", tags=["reports"])


def _comparison_rows(recs: list[BusinessRecommendation]) -> list[dict]:
    rows = []
    for r in recs:
        rows.append({
            "id": r.id,
            "business_name": r.business_name,
            "category": r.category_slug,
            "opportunity_score": r.opportunity_score,
            "estimated_investment": r.estimated_investment,
            "monthly_revenue": r.monthly_revenue,
            "monthly_expenses": r.monthly_expenses,
            "monthly_profit": r.monthly_profit,
            "break_even_months": r.break_even_months,
            "demand_level": r.demand_level,
            "competition_level": r.competition_level,
            "potential_customers": r.potential_customers,
            "reasoning": r.reasoning,
            "risks": r.risks,
            "resources": r.resources,
            "swot": (r.payload or {}).get("swot", {}),
            "pricing": (r.payload or {}).get("pricing", {}),
        })
    return rows


def _assemble_payload(
    db: Session,
    user: User,
    rec: BusinessRecommendation | None,
    comparison: list[BusinessRecommendation],
    analysis: MarketAnalysis | None,
    loan: LoanCalculation | None,
    overrides: dict | None,
) -> dict:
    overrides = overrides or {}
    profile = user.profile
    payload: dict = {
        "profile": {
            "full_name": user.full_name,
            "mobile": user.mobile,
            "state": profile.state if profile else "",
            "district": profile.district if profile else "",
            "block": profile.block if profile else "",
            "gram_panchayat": profile.gram_panchayat if profile else "",
            "village": profile.village if profile else "",
            "business_experience": profile.business_experience if profile else "—",
            "available_capital": profile.available_capital if profile else 0,
        },
        "location": {},
        "business": {},
        "market": {},
        "competitors": [],
        "gaps": [],
        "recommendation": {},
        "comparison": _comparison_rows(comparison),
        "swot": {},
        "pricing": {},
        "loan": {},
        "expenses": {},
        "repayment": {},
        "data_sources": [],
        "final_recommendations": [],
    }

    if analysis:
        ap = analysis.payload or {}
        payload["location"] = {
            "village": ap.get("village", ""),
            "block": ap.get("block", ""),
            "district": ap.get("district", ""),
            "state": ap.get("state", ""),
            "radius_km": analysis.radius_km,
        }
        payload["market"] = {
            "demand_index": analysis.demand_index,
            "purchasing_power_index": analysis.purchasing_power_index,
            "accessibility_score": analysis.accessibility_score,
            "competitor_count": analysis.competitor_count,
            "potential_customers": analysis.potential_customers,
            "population_estimate": ap.get("population_estimate", {}),
            "data_source": analysis.data_source,
            "confidence": analysis.confidence,
        }
        payload["gaps"] = ap.get("gaps", [])
        payload["data_sources"] = [
            f"{s.get('name')}: {s.get('freshness')}" for s in ap.get("data_sources", [])
        ]
        comps = (
            db.query(CompetitorLocation)
            .filter(CompetitorLocation.analysis_id == analysis.id)
            .all()
        )
        payload["competitors"] = [
            {
                "name": c.name,
                "category": c.category,
                "distance_km": c.distance_km,
                "source": c.source,
            }
            for c in comps
        ]

    if rec:
        payload["business"] = {
            "name": rec.business_name,
            "category": rec.category_slug,
            "description": rec.payload.get("description", ""),
        }
        payload["recommendation"] = {
            "business_name": rec.business_name,
            "opportunity_score": rec.opportunity_score,
            "estimated_investment": rec.estimated_investment,
            "demand_level": rec.demand_level,
            "competition_level": rec.competition_level,
            "break_even_months": rec.break_even_months,
            "monthly_revenue": rec.monthly_revenue,
            "monthly_expenses": rec.monthly_expenses,
            "monthly_profit": rec.monthly_profit,
            "risks": rec.risks,
            "reasoning": rec.reasoning,
        }
        payload["swot"] = rec.payload.get("swot", {})
        payload["pricing"] = rec.payload.get("pricing", {})

    if loan:
        payload["loan"] = {
            "project_cost": loan.project_cost,
            "beneficiary_contribution": loan.beneficiary_contribution,
            "loan_required": loan.loan_required,
            "scheme": loan.payload.get("scheme") or loan.scheme_code,
            "eligible_loan": loan.eligible_loan,
            "additional_funding_required": loan.additional_funding_required,
            "interest_rate": loan.interest_rate,
            "tenure_years": loan.tenure_years,
            "moratorium_months": loan.moratorium_months,
            "warnings": loan.warnings,
        }
        if loan.eligible_loan > 0 and loan.tenure_years:
            try:
                schedule = finance.build_repayment_schedule(
                    loan.eligible_loan,
                    loan.interest_rate,
                    loan.tenure_years,
                    loan.moratorium_months,
                    date.today(),
                )
                payload["repayment"] = schedule
            except ValueError:
                payload["repayment"] = {}

    payload.update(overrides)

    base_expenses = rec.payload.get("expenses") if rec else None
    if not payload["expenses"]:
        monthly = rec.monthly_expenses if rec else 0
        payload["expenses"] = finance.expense_breakdown(
            raw_material=round(monthly * 0.45, 2),
            labour=round(monthly * 0.25, 2),
            transportation=round(monthly * 0.10, 2),
            electricity=round(monthly * 0.08, 2),
            maintenance=round(monthly * 0.07, 2),
            working_capital=round(monthly * 0.05, 2),
        )
        if base_expenses:
            payload["expenses"] = base_expenses

    risk = rec.risks if rec else []
    payload["final_recommendations"] = [
        "Validate demand and competition with an on-the-ground survey before investing.",
        "Start with the minimum viable scale and reinvest early profits into working capital.",
        "Maintain 2–3 months of operating cash flow to absorb seasonal fluctuations.",
        "Apply for the recommended government scheme through your nearest institution.",
        "Register for applicable GST/Udyam and maintain clean repayment records.",
    ]
    if risk:
        payload["final_recommendations"].insert(
            0, f"Priority risk to mitigate: {risk[0]}."
        )
    return payload


def _resolve_entities(
    db: Session, user: User, rec_id: str | None, analysis_id: str | None, loan_id: str | None
):
    rec = analysis = loan = None
    if rec_id:
        rec = db.get(BusinessRecommendation, rec_id)
        if not rec or rec.user_id != user.id:
            raise HTTPException(status_code=404, detail="Recommendation not found")
    if analysis_id:
        analysis = db.get(MarketAnalysis, analysis_id)
        if not analysis or analysis.user_id != user.id:
            raise HTTPException(status_code=404, detail="Analysis not found")
    if loan_id:
        loan = db.get(LoanCalculation, loan_id)
        if not loan or loan.user_id != user.id:
            raise HTTPException(status_code=404, detail="Loan not found")
    # Sensible fallbacks to the user's most recent data.
    if rec is None:
        rec = (
            db.query(BusinessRecommendation)
            .filter(BusinessRecommendation.user_id == user.id)
            .order_by(BusinessRecommendation.created_at.desc())
            .first()
        )
    if analysis is None and rec and rec.analysis_id:
        analysis = db.get(MarketAnalysis, rec.analysis_id)
    if analysis is None:
        analysis = (
            db.query(MarketAnalysis)
            .filter(MarketAnalysis.user_id == user.id)
            .order_by(MarketAnalysis.created_at.desc())
            .first()
        )
    if loan is None:
        loan = (
            db.query(LoanCalculation)
            .filter(LoanCalculation.user_id == user.id)
            .order_by(LoanCalculation.created_at.desc())
            .first()
        )
    return rec, analysis, loan


@router.post("/", response_model=ReportOut, status_code=201)
def create_report(
    payload: ReportCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report_type = payload.report_type or "feasibility"
    definition = subscription_service.get_report_definition(report_type)
    if definition is None:
        raise HTTPException(status_code=400, detail="Unknown report type")

    purchase: PremiumReportPurchase | None = None
    if payload.purchase_id:
        purchase = db.get(PremiumReportPurchase, payload.purchase_id)
        if not purchase or purchase.user_id != user.id:
            raise HTTPException(status_code=404, detail="Report purchase not found")
        if purchase.status != "paid":
            raise HTTPException(status_code=402, detail="Report purchase is not paid")
        if purchase.report_id:
            raise HTTPException(status_code=409, detail="Report purchase already used")
        if purchase.report_type != report_type:
            raise HTTPException(
                status_code=400, detail="Report type does not match the purchase"
            )
    elif report_type != "feasibility":
        raise HTTPException(
            status_code=402,
            detail="Purchase this premium report from Plans & Pricing before generating it.",
        )
    else:
        subscription_service.enforce_quota(db, user, "feasibility_reports", 1)

    rec, analysis, loan = _resolve_entities(
        db, user, payload.recommendation_id, payload.analysis_id, payload.loan_id
    )
    comparison: list[BusinessRecommendation] = []
    ids = [i for i in [payload.recommendation_id, *payload.comparison_recommendation_ids] if i]
    seen: set[str] = set()
    for rid in ids:
        if rid in seen:
            continue
        seen.add(rid)
        r = db.get(BusinessRecommendation, rid)
        if r and r.user_id == user.id:
            comparison.append(r)
    if rec and rec.id not in {r.id for r in comparison}:
        comparison.insert(0, rec)
    assembled = _assemble_payload(db, user, rec, comparison, analysis, loan, payload.payload)
    assembled["language"] = payload.language or user.language or "en"
    summary = {
        "business_name": payload.business_name or (rec.business_name if rec else ""),
        "opportunity_score": rec.opportunity_score if rec else None,
        "project_cost": loan.project_cost if loan else None,
        "eligible_loan": loan.eligible_loan if loan else None,
        "monthly_profit": rec.monthly_profit if rec else None,
        "break_even_months": rec.break_even_months if rec else None,
        "compared_count": len(comparison),
    }
    if payload.location_label:
        location_label = payload.location_label
    elif analysis is not None:
        analysis_payload = analysis.payload or {}
        location_label = (
            f"{analysis_payload.get('village', '')}, "
            f"{analysis_payload.get('district', '')}"
        ).strip(", ")
    elif user.profile is not None:
        location_label = f"{user.profile.village}, {user.profile.district}".strip(
            ", "
        )
    else:
        location_label = ""
    report = FeasibilityReport(
        user_id=user.id,
        title=payload.title,
        business_name=payload.business_name or (rec.business_name if rec else "Business plan"),
        location_label=location_label,
        recommendation_id=rec.id if rec else None,
        loan_id=loan.id if loan else None,
        status="generated",
        summary=summary,
        payload=assembled,
        data_sources=assembled.get("data_sources", []),
        is_demo=bool(analysis.is_demo) if analysis else True,
    )
    db.add(report)
    db.flush()
    if purchase is not None:
        purchase.status = "consumed"
        purchase.report_id = report.id
        purchase.consumed_at = subscription_service.now_utc()
    else:
        subscription_service.consume_quota(
            db, user, "feasibility_reports", 1
        )
    db.commit()
    db.refresh(report)
    return report


@router.get("/", response_model=list[ReportOut])
def list_reports(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return (
        db.query(FeasibilityReport)
        .filter(FeasibilityReport.user_id == user.id)
        .order_by(FeasibilityReport.created_at.desc())
        .all()
    )


@router.get("/{report_id}", response_model=ReportOut)
def get_report(
    report_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    report = db.get(FeasibilityReport, report_id)
    if not report or report.user_id != user.id:
        raise HTTPException(status_code=404, detail="Report not found")
    return report


@router.delete("/{report_id}")
def delete_report(
    report_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    report = db.get(FeasibilityReport, report_id)
    if not report or report.user_id != user.id:
        raise HTTPException(status_code=404, detail="Report not found")
    db.delete(report)
    db.commit()
    return {"message": "Report deleted"}


@router.get("/{report_id}/pdf")
def report_pdf(
    report_id: str,
    language: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.get(FeasibilityReport, report_id)
    if not report or report.user_id != user.id:
        raise HTTPException(status_code=404, detail="Report not found")
    pdf_bytes = build_report(
        report.payload,
        {
            "title": report.title,
            "user_name": user.full_name,
            "location": report.location_label,
            "language": language or (report.payload or {}).get("language") or user.language or "en",
        },
    )
    headers = {
        "Content-Disposition": f'attachment; filename="gram-setu-report-{report.id}.pdf"'
    }
    return Response(content=pdf_bytes, media_type="application/pdf", headers=headers)

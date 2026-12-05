from __future__ import annotations

from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import LoanCalculation, RepaymentSchedule, User
from app.schemas import LoanRequest, RepaymentRequest
from app.services import finance

router = APIRouter(prefix="/loans", tags=["loans"])


@router.post("/calculate")
def calculate(
    payload: LoanRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        result = finance.calculate_loan(
            payload.available_margin, payload.contribution_pct, payload.override_project_cost
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    calculation = LoanCalculation(
        user_id=user.id,
        scheme_code=result["scheme_code"] or "",
        available_margin=result["available_margin"],
        project_cost=result["project_cost"],
        loan_required=result["loan_required"],
        eligible_loan=result["eligible_loan"],
        beneficiary_contribution=result["beneficiary_contribution"],
        additional_funding_required=result["additional_funding_required"],
        interest_rate=result["interest_rate"],
        tenure_years=result["tenure_years"],
        moratorium_months=result["moratorium_months"],
        is_within_scheme=result["is_within_scheme"],
        warnings=result["warnings"],
        payload=result,
    )
    db.add(calculation)
    db.commit()
    db.refresh(calculation)
    return {"id": calculation.id, **result}


@router.post("/quick")
def quick_calculate(
    payload: LoanRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        result = finance.calculate_loan(
            payload.available_margin, payload.contribution_pct, payload.override_project_cost
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    calculation = LoanCalculation(
        user_id=user.id,
        scheme_code=result["scheme_code"] or "",
        available_margin=result["available_margin"],
        project_cost=result["project_cost"],
        loan_required=result["loan_required"],
        eligible_loan=result["eligible_loan"],
        beneficiary_contribution=result["beneficiary_contribution"],
        additional_funding_required=result["additional_funding_required"],
        interest_rate=result["interest_rate"],
        tenure_years=result["tenure_years"],
        moratorium_months=result["moratorium_months"],
        is_within_scheme=result["is_within_scheme"],
        warnings=result["warnings"],
        payload=result,
    )
    db.add(calculation)
    db.commit()
    db.refresh(calculation)
    return {"id": calculation.id, **result}


@router.get("/")
def list_calculations(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    rows = (
        db.query(LoanCalculation)
        .filter(LoanCalculation.user_id == user.id)
        .order_by(LoanCalculation.created_at.desc())
        .limit(25)
        .all()
    )
    return [
        {
            "id": r.id,
            "scheme_code": r.scheme_code,
            "scheme": r.payload.get("scheme") if r.payload else r.scheme_code,
            "available_margin": r.available_margin,
            "project_cost": r.project_cost,
            "beneficiary_contribution": r.beneficiary_contribution,
            "additional_funding_required": r.additional_funding_required,
            "loan_required": r.loan_required,
            "is_within_scheme": r.is_within_scheme,
            "warnings": r.warnings,
            "eligible_loan": r.eligible_loan,
            "interest_rate": r.interest_rate,
            "tenure_years": r.tenure_years,
            "moratorium_months": r.moratorium_months,
            "quarterly_instalment": r.quarterly_instalment,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/{loan_id}")
def get_calculation(
    loan_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    loan = db.get(LoanCalculation, loan_id)
    if not loan or loan.user_id != user.id:
        raise HTTPException(status_code=404, detail="Loan calculation not found")
    return {
        "id": loan.id,
        "scheme": loan.scheme_code,
        "available_margin": loan.available_margin,
        "project_cost": loan.project_cost,
        "loan_required": loan.loan_required,
        "eligible_loan": loan.eligible_loan,
        "beneficiary_contribution": loan.beneficiary_contribution,
        "additional_funding_required": loan.additional_funding_required,
        "interest_rate": loan.interest_rate,
        "tenure_years": loan.tenure_years,
        "moratorium_months": loan.moratorium_months,
        "is_within_scheme": loan.is_within_scheme,
        "warnings": loan.warnings,
        "payload": loan.payload,
        "created_at": loan.created_at.isoformat(),
    }


@router.post("/repayment")
def repayment(
    payload: RepaymentRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    loan: LoanCalculation | None = None
    principal = payload.principal
    rate = payload.annual_rate
    tenure = payload.tenure_years
    moratorium = payload.moratorium_months
    loan_id = payload.loan_id

    if loan_id:
        loan = db.get(LoanCalculation, loan_id)
        if not loan or loan.user_id != user.id:
            raise HTTPException(status_code=404, detail="Loan not found")

    if loan is not None:
        principal = principal if principal is not None else loan.eligible_loan
        rate = rate if rate is not None else loan.interest_rate
        tenure = tenure if tenure is not None else loan.tenure_years
        moratorium = moratorium if moratorium is not None else loan.moratorium_months
    elif principal is None:
        # Derive from a fresh calculation if only margin provided via expenses flow
        raise HTTPException(
            status_code=400,
            detail="Provide loan_id or principal amount to build a repayment schedule.",
        )

    if principal is None or rate is None or tenure is None:
        raise HTTPException(status_code=400, detail="Missing loan parameters")
    if principal <= 0:
        raise HTTPException(status_code=400, detail="No eligible loan amount to schedule.")

    try:
        start = (
            datetime.fromisoformat(payload.start_date).date()
            if payload.start_date
            else date.today()
        )
    except ValueError:
        start = date.today()
    moratorium = moratorium if moratorium is not None else 0

    try:
        schedule = finance.build_repayment_schedule(
            principal,
            rate,
            tenure,
            moratorium,
            start,
            capitalize_interest=payload.capitalize_interest,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    expenses = payload.expenses or {}
    expense_result = finance.expense_breakdown(**{
        k: float(expenses.get(k, 0) or 0)
        for k in ("raw_material", "labour", "transportation", "electricity", "maintenance", "working_capital")
    })
    monthly_revenue = payload.monthly_revenue or 0
    monthly_expenses = payload.monthly_expenses or expense_result["total_monthly_expenses"]
    affordability = finance.affordability(
        monthly_revenue, monthly_expenses, schedule["quarterly_instalment"]
    )

    schedule_record = None
    if loan is not None:
        schedule_record = RepaymentSchedule(
            loan_id=loan.id,
            schedule=schedule["rows"],
            affordability=affordability,
            start_date=schedule["start_date"],
        )
        db.add(schedule_record)
        loan.quarterly_instalment = schedule["quarterly_instalment"]
        loan.total_interest = schedule["total_interest"]
        loan.total_repayment = schedule["total_repayment"]
        db.add(loan)
        db.commit()
        db.refresh(schedule_record)

    return {
        "loan_id": loan.id if loan else None,
        "schedule_id": schedule_record.id if schedule_record else None,
        "schedule": schedule,
        "expenses": expense_result,
        "affordability": affordability,
        "monthly_revenue": monthly_revenue,
        "monthly_expenses": monthly_expenses,
        "monthly_cash_flow": round(monthly_revenue - monthly_expenses, 2),
    }

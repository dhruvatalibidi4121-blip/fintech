"""Pure, deterministic financial modelling engine.

All formulas are documented and unit-testable. No external state.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

MICRO_MAX_PROJECT = 140_000.0
MICRO_MAX_LOAN = 125_000.0
TERM_MAX_PROJECT = 5_000_000.0
TERM_MAX_LOAN = 4_500_000.0


@dataclass
class SchemeConfig:
    code: str
    name: str
    max_project_cost: float
    max_loan_amount: float
    interest_rate: float
    tenure_years: int
    moratorium_months: int
    beneficiary_contribution_pct: float = 0.10


MICRO_FINANCE = SchemeConfig(
    code="micro_finance",
    name="Micro Finance Scheme",
    max_project_cost=MICRO_MAX_PROJECT,
    max_loan_amount=MICRO_MAX_LOAN,
    interest_rate=6.5,
    tenure_years=3,
    moratorium_months=3,
)

TERM_LOAN = SchemeConfig(
    code="term_loan",
    name="Term Loan Scheme",
    max_project_cost=TERM_MAX_PROJECT,
    max_loan_amount=TERM_MAX_LOAN,
    interest_rate=8.0,
    tenure_years=7,
    moratorium_months=6,
)


def select_scheme(project_cost: float) -> tuple[SchemeConfig | None, str | None]:
    """Select the applicable scheme purely from project cost."""
    if project_cost <= 0:
        return None, "Project cost must be greater than zero."
    if project_cost <= MICRO_MAX_PROJECT:
        return MICRO_FINANCE, None
    if project_cost <= TERM_MAX_PROJECT:
        return TERM_LOAN, None
    return (
        None,
        "Requested project cost exceeds the supported scheme limit of ₹50,00,000.",
    )


def project_cost_from_margin(available_margin: float, contribution_pct: float = 0.10) -> float:
    """Total Project Cost = Available Margin / beneficiary contribution %."""
    if contribution_pct <= 0:
        raise ValueError("Contribution percentage must be positive")
    return available_margin / contribution_pct


def calculate_loan(
    available_margin: float,
    contribution_pct: float = 0.10,
    override_project_cost: float | None = None,
) -> dict:
    """Full scheme-aware loan eligibility calculation with hard caps."""
    if available_margin < 0:
        raise ValueError("Available margin cannot be negative")

    project_cost = (
        override_project_cost
        if override_project_cost is not None
        else project_cost_from_margin(available_margin, contribution_pct)
    )
    project_cost = round(project_cost, 2)
    beneficiary_contribution = round(project_cost * contribution_pct, 2)
    loan_required = round(project_cost * (1 - contribution_pct), 2)
    warnings: list[str] = []

    scheme, scheme_error = select_scheme(project_cost)
    if scheme is None:
        return {
            "scheme": None,
            "scheme_code": None,
            "available_margin": round(available_margin, 2),
            "project_cost": project_cost,
            "beneficiary_contribution": beneficiary_contribution,
            "loan_required": loan_required,
            "eligible_loan": 0.0,
            "additional_funding_required": round(loan_required, 2),
            "is_within_scheme": False,
            "interest_rate": 0.0,
            "tenure_years": 0,
            "moratorium_months": 0,
            "warnings": [scheme_error] if scheme_error else [],
        }

    eligible_loan = min(loan_required, scheme.max_loan_amount)
    if loan_required > scheme.max_loan_amount:
        warnings.append(
            f"Loan required (₹{loan_required:,.0f}) exceeds the {scheme.name} maximum of "
            f"₹{scheme.max_loan_amount:,.0f}. Only ₹{eligible_loan:,.0f} is shown as eligible."
        )
    if project_cost > scheme.max_project_cost:
        warnings.append(
            f"Project cost exceeds the {scheme.name} ceiling of ₹{scheme.max_project_cost:,.0f}."
        )
    # Beneficiary must fund the gap between project cost and the eligible loan.
    required_beneficiary = round(project_cost - eligible_loan, 2)
    additional_funding = round(max(0.0, required_beneficiary - beneficiary_contribution), 2)
    if additional_funding > 0:
        warnings.append(
            f"An additional ₹{additional_funding:,.0f} of beneficiary funding is required "
            "because the scheme loan is capped."
        )
    if available_margin < beneficiary_contribution - 0.5:
        warnings.append(
            "Your available margin capital is below the required beneficiary contribution."
        )

    return {
        "scheme": scheme.name,
        "scheme_code": scheme.code,
        "available_margin": round(available_margin, 2),
        "project_cost": project_cost,
        "beneficiary_contribution": beneficiary_contribution,
        "loan_required": loan_required,
        "eligible_loan": round(eligible_loan, 2),
        "additional_funding_required": additional_funding,
        "is_within_scheme": True,
        "interest_rate": scheme.interest_rate,
        "tenure_years": scheme.tenure_years,
        "moratorium_months": scheme.moratorium_months,
        "warnings": warnings,
    }


@dataclass
class RepaymentRow:
    period: int
    label: str
    opening_balance: float
    principal: float
    interest: float
    instalment: float
    closing_balance: float


def build_repayment_schedule(
    principal: float,
    annual_rate: float,
    tenure_years: int,
    moratorium_months: int,
    start_date: date,
    capitalize_interest: bool = True,
    payments_per_year: int = 4,
) -> dict:
    """Build a quarterly amortisation schedule with a moratorium.

    - During moratorium no principal is repaid. Interest accrues every period.
    - If ``capitalize_interest`` is True the accrued interest is added to the
      outstanding principal at the end of the moratorium (compounded).
    - Otherwise accrued interest is tracked as a separate amount due and added
      to the first repayment instalment (not waived).
    - After the moratorium the loan amortises with a level instalment across the
      remaining tenure.
    """
    if principal <= 0:
        raise ValueError("Principal must be greater than zero")
    if tenure_years <= 0:
        raise ValueError("Tenure must be greater than zero")

    periodic_rate = annual_rate / 100.0 / payments_per_year
    total_periods = tenure_years * payments_per_year
    moratorium_periods = max(0, round(moratorium_months / (12 / payments_per_year)))
    repay_periods = total_periods - moratorium_periods
    if repay_periods <= 0:
        raise ValueError("Moratorium must be shorter than the loan tenure")

    rows: list[RepaymentRow] = []
    balance = round(principal, 2)
    accrued_interest = 0.0

    for p in range(1, moratorium_periods + 1):
        interest = round(balance * periodic_rate, 2)
        if capitalize_interest:
            balance = round(balance + interest, 2)
        else:
            accrued_interest = round(accrued_interest + interest, 2)
        rows.append(
            RepaymentRow(
                period=p,
                label=f"M{p}",
                opening_balance=round(balance - (interest if capitalize_interest else 0), 2),
                principal=0.0,
                interest=interest,
                instalment=0.0 if capitalize_interest else interest,
                closing_balance=balance if capitalize_interest else balance,
            )
        )

    # Level instalment from the (possibly capitalised) balance.
    effective_principal = balance
    if periodic_rate == 0:
        level_instalment = effective_principal / repay_periods
    else:
        level_instalment = (
            effective_principal
            * periodic_rate
            * (1 + periodic_rate) ** repay_periods
            / ((1 + periodic_rate) ** repay_periods - 1)
        )
    level_instalment = round(level_instalment, 2)

    for i in range(repay_periods):
        p = moratorium_periods + i + 1
        opening = balance
        interest = round(opening * periodic_rate, 2)
        # Add the deferred (non-capitalised) interest to the first instalment.
        extra = 0.0
        if not capitalize_interest and i == 0 and accrued_interest > 0:
            extra = accrued_interest
            accrued_interest = 0.0
        principal_component = level_instalment - interest
        if i == repay_periods - 1:
            principal_component = opening
        principal_component = round(max(0.0, principal_component), 2)
        instalment = round(principal_component + interest + extra, 2)
        closing = round(opening - principal_component, 2)
        if closing < 0:
            closing = 0.0
        balance = closing
        rows.append(
            RepaymentRow(
                period=p,
                label=f"Q{p - moratorium_periods}",
                opening_balance=round(opening, 2),
                principal=principal_component,
                interest=interest,
                instalment=instalment,
                closing_balance=closing,
            )
        )

    total_interest = round(sum(r.interest for r in rows), 2)
    total_principal = round(sum(r.principal for r in rows), 2)
    total_repayment = round(sum(r.instalment for r in rows), 2)

    return {
        "principal": round(principal, 2),
        "annual_rate": annual_rate,
        "tenure_years": tenure_years,
        "moratorium_months": moratorium_months,
        "capitalize_interest": capitalize_interest,
        "payments_per_year": payments_per_year,
        "periodic_rate_pct": round(periodic_rate * 100, 4),
        "total_periods": total_periods,
        "moratorium_periods": moratorium_periods,
        "quarterly_instalment": level_instalment,
        "total_interest": total_interest,
        "total_principal": total_principal,
        "total_repayment": total_repayment,
        "start_date": start_date.isoformat(),
        "rows": [r.__dict__ for r in rows],
    }


def affordability(
    monthly_revenue: float,
    monthly_expenses: float,
    quarterly_instalment: float,
) -> dict:
    """Repayment affordability from projected operating cash flow."""
    monthly_cash_flow = round(monthly_revenue - monthly_expenses, 2)
    monthly_instalment = round(quarterly_instalment / 3, 2)
    if monthly_instalment <= 0:
        return {
            "monthly_cash_flow": monthly_cash_flow,
            "monthly_instalment": 0.0,
            "coverage_ratio": None,
            "band": "not_applicable",
            "note": "No repayment obligation (no eligible loan).",
        }
    ratio = monthly_cash_flow / monthly_instalment if monthly_instalment else 0
    if ratio >= 1.5:
        band = "comfortable"
    elif ratio >= 1.1:
        band = "manageable"
    elif ratio >= 0.8:
        band = "tight"
    else:
        band = "at_risk"
    return {
        "monthly_cash_flow": monthly_cash_flow,
        "monthly_instalment": monthly_instalment,
        "coverage_ratio": round(ratio, 2),
        "band": band,
        "note": "Coverage ratio = projected monthly cash flow / monthly instalment.",
    }


def expense_breakdown(
    raw_material: float = 0,
    labour: float = 0,
    transportation: float = 0,
    electricity: float = 0,
    maintenance: float = 0,
    working_capital: float = 0,
) -> dict:
    items = {
        "Raw material": raw_material,
        "Labour": labour,
        "Transportation": transportation,
        "Electricity": electricity,
        "Maintenance": maintenance,
        "Working capital": working_capital,
    }
    total = round(sum(items.values()), 2)
    return {
        "items": [{"label": k, "amount": round(v, 2)} for k, v in items.items()],
        "total_monthly_expenses": total,
        "total_annual_expenses": round(total * 12, 2),
    }

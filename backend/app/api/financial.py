from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import client_ip, get_current_user, require_roles
from app.models import (
    Application,
    BankProduct,
    FeasibilityReport,
    GovernmentScheme,
    Institution,
    LoanEnquiry,
    RevenueEvent,
    User,
)
from app.schemas import (
    BankProductCreate,
    BankProductOut,
    EligibilityCheckRequest,
    EnquiryCreate,
    EnquiryOut,
    EnquiryStatusUpdate,
    PartnerEligibilityRequest,
)
from app.integrations import bank_service
from app.integrations.bank_client import BankAPIError
from app.services.audit import log_action

router = APIRouter(prefix="/financial", tags=["financial-assistance"])

ALLOWED_ENQUIRY_STATUSES = {
    "Pending Bank Integration",
    "Submitted to Partner",
    "Demo Enquiry",
    "Contacted",
    "Approved",
    "Rejected",
    "Cancelled",
}


def _partner_payload(enquiry: LoanEnquiry) -> dict:
    meta = dict(enquiry.meta or {})
    return {
        "partner_id": settings.BANK_API_PARTNER_ID,
        "enquiry_id": enquiry.id,
        "bank_name": meta.get("bank_name", ""),
        "product_name": meta.get("product_name", ""),
        "scheme_code": enquiry.scheme_code,
        "business_name": enquiry.business_name,
        "business_type": enquiry.business_type,
        "requested_amount": enquiry.requested_amount,
        "purpose": enquiry.purpose,
        "applicant": {
            "name": enquiry.applicant_name,
            "mobile": enquiry.applicant_mobile,
            "email": enquiry.applicant_email,
        },
        "location": enquiry.location_label,
        "consent": {
            "granted": enquiry.consent_to_share,
            "text": enquiry.consent_text,
        },
    }


def _submit_to_partner(enquiry: LoanEnquiry) -> dict:
    meta = dict(enquiry.meta or {})
    result = bank_service.submit_enquiry(enquiry.id, _partner_payload(enquiry))
    meta["bank_api"] = {
        "state": result.get("state"),
        "provider": bank_service.provider_label(),
        "submitted": result.get("ok", False),
        "simulated": result.get("simulated", False),
        "reference": result.get("reference"),
        "error": result.get("error"),
    }
    enquiry.meta = meta
    if result.get("ok"):
        enquiry.status = "Submitted to Partner" if result.get("state") == bank_service.LIVE else "Demo Enquiry"
    return result


OFFICIAL_SCHEMES = {
    "PMMY": {
        "code": "PMMY",
        "name": "Pradhan Mantri Mudra Yojana (PMMY)",
        "ministry": "Ministry of Finance, Government of India",
        "target_group": "Non-corporate, non-farm micro/small enterprises needing business loans up to ₹10 lakh.",
        "loan_details": "Shishu/Kishor/Tarun categories; loan up to ₹10 lakh through banks/MFIs/NBFCs as per lender norms.",
        "benefits": ["Collateral-free micro credit (as per scheme/lender norms)", "Supports new and existing micro enterprises"],
        "documents": ["Identity/address proof", "Business proof/plan", "Bank/lender application form", "KYC as required by lender"],
        "official_url": "https://www.mudra.org.in/",
        "image_note": "Use official PMMY portal for logo/image assets.",
    },
    "PMEGP": {
        "code": "PMEGP",
        "name": "Prime Minister's Employment Generation Programme (PMEGP)",
        "ministry": "Ministry of MSME (implemented through KVIC)",
        "target_group": "Individuals and eligible entities setting up new micro enterprises.",
        "loan_details": "Project cost limits and margin money subsidy as per PMEGP guidelines/category; bank finances remaining project cost.",
        "benefits": ["Margin money subsidy support", "Credit-linked self-employment generation"],
        "documents": ["Aadhaar/identity proof", "Project report", "Caste/special category certificate if applicable", "Bank/lender documents"],
        "official_url": "https://www.kviconline.gov.in/pmegpeportal/jsp/pmegponline.jsp",
        "image_note": "Use official KVIC/PMEGP portal for official assets.",
    },
    "PMFME": {
        "code": "PMFME",
        "name": "PM Formalisation of Micro Food Processing Enterprises (PMFME)",
        "ministry": "Ministry of Food Processing Industries",
        "target_group": "Micro food processing enterprises, SHGs/FPOs/cooperatives (as per scheme guidelines).",
        "loan_details": "Credit-linked subsidy/support as per PMFME guidelines; individual micro enterprise support subject to eligibility.",
        "benefits": ["Credit-linked subsidy (as per guidelines)", "Technical, training and marketing support"],
        "documents": ["Identity/KYC", "Business/enterprise details", "Project/DPR as required", "Bank loan documents"],
        "official_url": "https://pmfme.mofpi.gov.in/",
        "image_note": "Use official PMFME portal for official assets.",
    },
    "STANDUP": {
        "code": "STANDUP",
        "name": "Stand-Up India",
        "ministry": "Department of Financial Services, Ministry of Finance",
        "target_group": "SC/ST and/or women entrepreneurs setting up greenfield enterprises.",
        "loan_details": "Bank loans between ₹10 lakh and ₹1 crore for greenfield enterprise (as per scheme terms).",
        "benefits": ["Facilitates bank credit for eligible entrepreneurs", "Handholding/support through portal ecosystem"],
        "documents": ["Identity/address proof", "Enterprise/project details", "Category proof where applicable", "Bank application/KYC documents"],
        "official_url": "https://www.standupmitra.in/",
        "image_note": "Use official Stand-Up India portal for official assets.",
    },
    "CGTMSE": {
        "code": "CGTMSE",
        "name": "Credit Guarantee Fund Trust for Micro and Small Enterprises (CGTMSE)",
        "ministry": "Ministry of MSME / SIDBI (trust structure)",
        "target_group": "Micro and small enterprises seeking collateral-free credit from eligible lenders.",
        "loan_details": "Credit guarantee coverage to eligible MLIs for loans to MSEs as per CGTMSE rules.",
        "benefits": ["Credit guarantee support to lenders", "Enables collateral-free/third-party-guarantee-free access subject to lender approval"],
        "documents": ["As required by lending institution", "Business/KYC documents", "Project/loan application documents"],
        "official_url": "https://www.cgtmse.in/",
        "image_note": "Use official CGTMSE portal for official assets.",
    },
}


def _ensure_seed_products(db: Session) -> None:
    if db.query(BankProduct).first():
        return
    samples = [
        dict(bank_name="State Bank of India (demo listing)", product_name="MSME Business Loan (illustrative)", description="Illustrative listing for planning. Verify latest product, rates and eligibility on official bank website.", min_loan_amount=50000, max_loan_amount=5000000, interest_rate_min=0, interest_rate_max=0, tenure_months_min=12, tenure_months_max=84, processing_fee_note="As per bank policy; verify on official site", eligibility=["Valid business/KYC documents", "Lender credit assessment", "Scheme/product-specific criteria"], required_documents=["Aadhaar/PAN", "Address proof", "Business proof/project estimate", "Bank statements as required"], official_url="https://sbi.bank.in/", is_demo=True),
        dict(bank_name="Bank of Baroda (demo listing)", product_name="Micro Enterprise Loan (illustrative)", description="Illustrative listing for planning. Not an offer. Verify on official bank website.", min_loan_amount=25000, max_loan_amount=2500000, interest_rate_min=0, interest_rate_max=0, tenure_months_min=12, tenure_months_max=60, processing_fee_note="As per bank policy; verify on official site", eligibility=["KYC and business viability", "Lender assessment"], required_documents=["KYC", "Business proof", "Quotation/project estimate"], official_url="https://bankofbaroda.bank.in/", is_demo=True),
        dict(bank_name="Canara Bank (demo listing)", product_name="Rural Enterprise Loan (illustrative)", description="Illustrative listing for planning. Verify actual terms with bank.", min_loan_amount=25000, max_loan_amount=2000000, interest_rate_min=0, interest_rate_max=0, tenure_months_min=12, tenure_months_max=72, processing_fee_note="As per bank policy; verify on official site", eligibility=["KYC", "Business plan/estimate", "Bank eligibility checks"], required_documents=["Aadhaar/PAN", "Address proof", "Business estimate"], official_url="https://canarabank.bank.in/", is_demo=True),
    ]
    for s in samples:
        db.add(BankProduct(**s))
    db.commit()


@router.get("/schemes")
def schemes(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _ = user
    rows = db.query(GovernmentScheme).order_by(GovernmentScheme.max_project_cost).all()
    local = [
        {
            "id": s.id,
            "code": s.code,
            "name": s.name,
            "description": s.description,
            "max_project_cost": s.max_project_cost,
            "max_loan_amount": s.max_loan_amount,
            "interest_rate": s.interest_rate,
            "tenure_years": s.tenure_years,
            "moratorium_months": s.moratorium_months,
            "beneficiary_contribution_pct": s.beneficiary_contribution_pct,
            "source_type": "platform_rule",
            "official_url": "",
        }
        for s in rows
    ]
    return {"local_rules": local, "official_reference_schemes": list(OFFICIAL_SCHEMES.values())}


@router.get("/bank-products", response_model=list[BankProductOut])
def bank_products(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _ = user
    _ensure_seed_products(db)
    return db.query(BankProduct).filter(BankProduct.is_active.is_(True)).order_by(BankProduct.bank_name).all()


@router.post("/bank-products", response_model=BankProductOut, status_code=201)
def create_bank_product(
    payload: BankProductCreate,
    request: Request,
    admin: User = Depends(require_roles("administrator")),
    db: Session = Depends(get_db),
):
    allowed = {c.name for c in BankProduct.__table__.columns} - {"id", "created_at", "updated_at"}
    data = {k: v for k, v in payload.model_dump().items() if k in allowed}
    if not data.get("bank_name") or not data.get("product_name"):
        raise HTTPException(status_code=400, detail="bank_name and product_name are required")
    product = BankProduct(**data)
    db.add(product)
    log_action(db, admin, "bank_product_created", "bank_product", product.id, {"name": product.product_name}, client_ip(request))
    db.commit()
    db.refresh(product)
    return product


@router.post("/eligibility-check")
def eligibility_check(
    payload: EligibilityCheckRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _ = user
    project_cost = payload.project_cost
    available_margin = payload.available_margin
    business_type = payload.business_type
    requested_amount = payload.requested_amount
    schemes = db.query(GovernmentScheme).filter(GovernmentScheme.is_active.is_(True)).all()
    matches: list[dict[str, Any]] = []
    for s in schemes:
        margin_needed = project_cost * (s.beneficiary_contribution_pct or 0.1)
        reasons = []
        eligible = True
        if project_cost <= 0:
            eligible = False
            reasons.append("Enter project cost.")
        if s.max_project_cost and project_cost > s.max_project_cost:
            eligible = False
            reasons.append(f"Project cost exceeds {s.name} limit.")
        if s.min_project_cost and project_cost < s.min_project_cost and s.code == "term_loan":
            pass
        if available_margin < margin_needed:
            eligible = False
            reasons.append(f"Minimum beneficiary contribution is ₹{margin_needed:,.0f}.")
        if requested_amount and s.max_loan_amount and requested_amount > s.max_loan_amount:
            reasons.append(f"Requested amount exceeds max loan ₹{s.max_loan_amount:,.0f}.")
        matches.append({
            "scheme_code": s.code,
            "scheme_name": s.name,
            "eligible": eligible,
            "required_margin": round(margin_needed, 2),
            "max_loan_amount": s.max_loan_amount,
            "interest_rate": s.interest_rate,
            "reasons": reasons or ["Meets basic scheme limits based on entered values."],
        })
    # simple ranking
    matches.sort(key=lambda x: (not x["eligible"], abs((x["max_loan_amount"] or 0) - project_cost)))
    recommendation = next((m for m in matches if m["eligible"]), None)
    return {
        "input": {"project_cost": project_cost, "available_margin": available_margin, "requested_amount": requested_amount, "business_type": business_type},
        "matches": matches,
        "recommended_scheme": recommendation,
        "disclaimer": "Eligibility is an indicative check based on entered values and configured scheme rules. Final approval depends on lender/institution verification.",
    }


@router.get("/connect-status")
def connect_status(user: User = Depends(get_current_user)):
    _ = user
    return bank_service.connect_status()


@router.get("/partner/loan-products")
def partner_loan_products(user: User = Depends(get_current_user)):
    _ = user
    try:
        return bank_service.get_products()
    except BankAPIError as exc:
        raise HTTPException(status_code=502, detail=f"Bank partner error: {exc.message}") from exc


@router.post("/partner/eligibility")
def partner_eligibility(payload: PartnerEligibilityRequest, user: User = Depends(get_current_user)):
    _ = user
    if not payload.consent_to_share:
        raise HTTPException(
            status_code=400,
            detail="Explicit consent is required before sharing details with a bank partner.",
        )
    try:
        return bank_service.check_eligibility(payload.model_dump(exclude_none=True))
    except bank_service.BankStateError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except bank_service.BankValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except BankAPIError as exc:
        raise HTTPException(status_code=502, detail=f"Bank partner error: {exc.message}") from exc


@router.post("/enquiries", response_model=EnquiryOut, status_code=201)
def create_enquiry(payload: EnquiryCreate, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not payload.consent_to_share:
        raise HTTPException(status_code=400, detail="Explicit consent is required before sharing details with a bank/institution.")
    product = db.get(BankProduct, payload.bank_product_id) if payload.bank_product_id else None
    inst = db.get(Institution, payload.institution_id) if payload.institution_id else None
    meta = {"bank_name": product.bank_name if product else payload.bank_name, "product_name": product.product_name if product else payload.product_name}
    enquiry = LoanEnquiry(
        user_id=user.id,
        bank_product_id=product.id if product else None,
        institution_id=inst.id if inst else (product.institution_id if product else None),
        scheme_code=payload.scheme_code,
        business_name=payload.business_name,
        business_type=payload.business_type,
        requested_amount=payload.requested_amount,
        purpose=payload.purpose,
        applicant_name=payload.applicant_name or user.full_name,
        applicant_mobile=payload.applicant_mobile or user.mobile,
        applicant_email=payload.applicant_email or user.email,
        location_label=payload.location_label,
        consent_to_share=True,
        consent_text=payload.consent_text or "I consent to share my enquiry details with the selected bank/institution for contact and eligibility review.",
        status="Pending Bank Integration",
        meta=meta,
    )
    db.add(enquiry)
    db.flush()

    state = bank_service.current_state()
    if state in (bank_service.DEMO, bank_service.LIVE):
        # PII is only sent after explicit consent above, and only in demo/live.
        _submit_to_partner(enquiry)
        db.flush()

    log_action(
        db, user, "loan_enquiry_created", "loan_enquiry", enquiry.id,
        {
            "bank": meta.get("bank_name"),
            "amount": enquiry.requested_amount,
            "integration_state": state,
            "simulated": (enquiry.meta or {}).get("bank_api", {}).get("simulated", False),
        },
        client_ip(request),
    )
    db.commit()
    db.refresh(enquiry)
    return enquiry


@router.get("/enquiries", response_model=list[EnquiryOut])
def list_enquiries(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(LoanEnquiry)
    if user.role == "entrepreneur":
        q = q.filter(LoanEnquiry.user_id == user.id)
    elif user.role == "institutional_officer" and user.institution_id:
        q = q.filter(LoanEnquiry.institution_id == user.institution_id)
    # admin sees all
    return q.order_by(LoanEnquiry.created_at.desc()).all()


@router.patch("/enquiries/{enquiry_id}", response_model=EnquiryOut)
def update_enquiry(enquiry_id: str, payload: EnquiryStatusUpdate, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    enquiry = db.get(LoanEnquiry, enquiry_id)
    if not enquiry:
        raise HTTPException(status_code=404, detail="Enquiry not found")
    if user.role == "entrepreneur":
        if enquiry.user_id != user.id:
            raise HTTPException(status_code=403, detail="Not allowed")
        # entrepreneurs can only cancel
        if payload.status and payload.status not in {"Cancelled"}:
            raise HTTPException(status_code=403, detail="Entrepreneurs can only cancel enquiries")
    elif user.role == "institutional_officer":
        if user.institution_id and enquiry.institution_id and enquiry.institution_id != user.institution_id:
            raise HTTPException(status_code=403, detail="Not authorised for this institution")
    allowed = ALLOWED_ENQUIRY_STATUSES
    if payload.status and payload.status not in allowed:
        raise HTTPException(status_code=400, detail="Invalid status")
    if payload.status:
        enquiry.status = payload.status
    if payload.bank_comment is not None:
        enquiry.bank_comment = payload.bank_comment
    if user.role != "entrepreneur":
        enquiry.assigned_officer_id = user.id
    log_action(db, user, "loan_enquiry_updated", "loan_enquiry", enquiry.id, {"status": enquiry.status}, client_ip(request))
    db.commit()
    db.refresh(enquiry)
    return enquiry


@router.post("/enquiries/{enquiry_id}/submit", response_model=EnquiryOut)
def resubmit_enquiry(enquiry_id: str, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    state = bank_service.current_state()
    if state == bank_service.PENDING:
        raise HTTPException(
            status_code=409,
            detail="Bank integration is pending; enquiry remains stored locally.",
        )
    enquiry = db.get(LoanEnquiry, enquiry_id)
    if not enquiry:
        raise HTTPException(status_code=404, detail="Enquiry not found")
    if user.role == "entrepreneur" and enquiry.user_id != user.id:
        raise HTTPException(status_code=403, detail="Not allowed")
    if user.role == "institutional_officer" and user.institution_id and enquiry.institution_id and enquiry.institution_id != user.institution_id:
        raise HTTPException(status_code=403, detail="Not authorised for this institution")
    if enquiry.status in {"Approved", "Rejected", "Cancelled"}:
        raise HTTPException(status_code=409, detail=f"Cannot resubmit a {enquiry.status} enquiry")
    if enquiry.status == "Submitted to Partner":
        raise HTTPException(status_code=409, detail="Enquiry was already submitted to the bank partner")
    if not enquiry.consent_to_share:
        raise HTTPException(status_code=400, detail="Consent is required before submitting to a bank partner")
    result = _submit_to_partner(enquiry)
    log_action(
        db, user, "loan_enquiry_submitted", "loan_enquiry", enquiry.id,
        {"ok": result.get("ok"), "status": result.get("status"), "simulated": result.get("simulated", False)},
        client_ip(request),
    )
    db.commit()
    db.refresh(enquiry)
    return enquiry


@router.get("/revenue/summary")
def revenue_summary(user: User = Depends(require_roles("administrator")), db: Session = Depends(get_db)):
    _ = user
    revenue_rows = (
        db.query(RevenueEvent.event_type, func.coalesce(func.sum(RevenueEvent.amount), 0))
        .group_by(RevenueEvent.event_type)
        .all()
    )
    by_type: dict[str, float] = {str(event_type): float(total or 0) for event_type, total in revenue_rows}
    # include operational proxies that are real counts, not fake money
    reports = db.query(func.count(FeasibilityReport.id)).scalar() or 0
    enquiries = db.query(func.count(LoanEnquiry.id)).scalar() or 0
    paid_reports = by_type.get("report_sale", 0)
    subscriptions = by_type.get("subscription", 0)
    lead_fees = by_type.get("lead_fee", 0)
    featured = by_type.get("featured_listing", 0)
    total_recorded = float(paid_reports) + float(subscriptions) + float(lead_fees) + float(featured)
    return {
        "recorded_revenue": {
            "report_sale": float(paid_reports),
            "subscription": float(subscriptions),
            "lead_fee": float(lead_fees),
            "featured_listing": float(featured),
            "total": total_recorded,
        },
        "activity_metrics": {
            "feasibility_reports_generated": reports,
            "loan_enquiries": enquiries,
            "pending_bank_integration": db.query(func.count(LoanEnquiry.id)).filter(LoanEnquiry.status == "Pending Bank Integration").scalar() or 0,
            "applications": db.query(func.count(Application.id)).scalar() or 0,
        },
        "note": "Recorded revenue shows only actual recorded transactions/events. Activity metrics are operational counts, not revenue.",
    }


@router.post("/revenue/events", status_code=201)
def create_revenue_event(payload: dict, request: Request, admin: User = Depends(require_roles("administrator")), db: Session = Depends(get_db)):
    event_type = str(payload.get("event_type") or "report_sale").strip()
    if not event_type:
        raise HTTPException(status_code=400, detail="event_type is required")
    try:
        amount = float(payload.get("amount") or 0)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail="amount must be a number") from exc
    if amount < 0:
        raise HTTPException(status_code=400, detail="amount must be zero or positive")
    event = RevenueEvent(
        user_id=payload.get("user_id"),
        event_type=event_type[:60],
        amount=amount,
        currency=str(payload.get("currency") or "INR")[:10],
        status=str(payload.get("status") or "recorded")[:30],
        reference_id=payload.get("reference_id"),
        note=str(payload.get("note") or ""),
    )
    db.add(event)
    db.flush()
    log_action(db, admin, "revenue_event_created", "revenue_event", event.id, {"type": event.event_type, "amount": event.amount}, client_ip(request))
    db.commit()
    db.refresh(event)
    return {"id": event.id, "event_type": event.event_type, "amount": event.amount}


@router.get("/partner/enquiries")
def partner_enquiries(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role not in {"institutional_officer", "administrator"}:
        raise HTTPException(status_code=403, detail="Institutional access required")
    q = db.query(LoanEnquiry)
    if user.role == "institutional_officer" and user.institution_id:
        q = q.filter(LoanEnquiry.institution_id == user.institution_id)
    rows = q.order_by(LoanEnquiry.created_at.desc()).all()
    return [EnquiryOut.model_validate(r).model_dump() for r in rows]

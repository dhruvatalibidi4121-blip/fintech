from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- Auth / Users ----------
class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    mobile: str = Field(min_length=8, max_length=20)
    password: str = Field(min_length=8, max_length=72)
    state: str = ""
    district: str = ""
    block: str = ""
    gram_panchayat: str = ""
    village: str = ""
    language: str = "en"
    role: str = "entrepreneur"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserOut"


class VerifyRequest(BaseModel):
    email: EmailStr
    code: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    code: str
    new_password: str = Field(min_length=8, max_length=72)


class ProfileUpdate(BaseModel):
    full_name: str | None = None
    mobile: str | None = None
    language: str | None = None
    state: str | None = None
    district: str | None = None
    block: str | None = None
    gram_panchayat: str | None = None
    village: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    available_capital: float | None = None
    business_experience: str | None = None
    preferred_category: str | None = None
    available_resources: str | None = None
    consent_data_use: bool | None = None


class UserProfileOut(ORMModel):
    state: str = ""
    district: str = ""
    block: str = ""
    gram_panchayat: str = ""
    village: str = ""
    latitude: float | None = None
    longitude: float | None = None
    available_capital: float = 0
    business_experience: str = "none"
    preferred_category: str | None = None
    available_resources: str = ""


class UserOut(ORMModel):
    id: str
    full_name: str
    email: EmailStr
    mobile: str
    role: str
    language: str
    is_active: bool
    is_verified: bool
    consent_data_use: bool
    created_at: datetime
    profile: UserProfileOut | None = None


# ---------- Catalog ----------
class CategoryOut(ORMModel):
    id: str
    slug: str
    name: str
    name_kn: str
    name_hi: str
    icon: str
    description: str
    is_active: bool


class SchemeOut(ORMModel):
    id: str
    code: str
    name: str
    description: str
    min_project_cost: float
    max_project_cost: float
    max_loan_amount: float
    interest_rate: float
    tenure_years: int
    moratorium_months: int
    beneficiary_contribution_pct: float
    is_active: bool


# ---------- Market ----------
class MarketRequest(BaseModel):
    state: str
    district: str
    block: str = ""
    gram_panchayat: str = ""
    village: str = ""
    latitude: float | None = None
    longitude: float | None = None
    radius_km: float = Field(default=8.0, ge=5, le=10)
    category: str | None = None
    available_capital: float = Field(default=100000, ge=0)
    business_experience: str = "none"
    available_resources: str = ""


class CompetitorOut(ORMModel):
    id: str
    name: str
    category: str
    latitude: float
    longitude: float
    distance_km: float
    source: str
    is_demo: bool


class MarketResponse(BaseModel):
    analysis: dict
    competitors: list[CompetitorOut]
    gaps: list[dict]


# ---------- Geospatial Business Intelligence ----------
class GeospatialRequest(BaseModel):
    label: str = ""
    state: str = ""
    district: str = ""
    block: str = ""
    village: str = ""
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    radius_km: float = Field(default=5.0, ge=1, le=25)
    category: str | None = None
    available_capital: float = Field(default=100000, ge=0)
    business_experience: str = "none"
    available_resources: str = ""

    @model_validator(mode="after")
    def _require_location(self):
        has_coords = self.latitude is not None and self.longitude is not None
        has_name = any(
            v.strip() for v in (self.village, self.block, self.district, self.state)
        )
        if not has_coords and not has_name:
            raise ValueError(
                "Provide a map location or at least a village, block, district or state."
            )
        return self


class GeospatialReportRequest(BaseModel):
    analysis_id: str
    language: str = "en"


# ---------- Mobile search & local demand intelligence ----------
class DemandLocationRequest(BaseModel):
    state: str = Field(default="", max_length=80)
    district: str = Field(default="", max_length=80)
    taluk: str = Field(default="", max_length=80)
    village: str = Field(default="", max_length=120)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    radius_km: float = Field(default=5.0)
    consent: bool = False

    @model_validator(mode="after")
    def _validate_location(self):
        if not any(v.strip() for v in (self.village, self.taluk, self.district, self.state)):
            raise ValueError("Provide a village, taluk, district or state.")
        if not any(abs(self.radius_km - allowed) < 1e-9 for allowed in (2.0, 5.0, 10.0)):
            raise ValueError("radius_km must be one of 2, 5 or 10")
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Provide both latitude and longitude, or neither.")
        return self


class DemandAnalyseRequest(DemandLocationRequest):
    category: str | None = None


class DemandSearchEventRequest(DemandLocationRequest):
    category: str
    source: str = Field(default="internal_search", max_length=40)


class DemandSurveyRequest(DemandLocationRequest):
    category: str
    demand_level: Literal["low", "medium", "high"]
    current_source: Literal["local", "nearby_town", "online", "not_applicable"] = "local"


# ---------- Recommendations ----------
class RecommendationRequest(BaseModel):
    analysis_id: str | None = None
    category: str | None = None
    available_capital: float = Field(default=100000, ge=0)
    limit: int = Field(default=5, ge=1, le=10)


class RecommendationOut(ORMModel):
    id: str
    business_name: str
    category_slug: str
    opportunity_score: float
    estimated_investment: float
    demand_level: str
    competition_level: str
    potential_customers: int
    monthly_expenses: float
    monthly_revenue: float
    monthly_profit: float
    break_even_months: float
    risks: list
    resources: list
    reasoning: str
    payload: dict
    is_demo: bool
    created_at: datetime


# ---------- Loans ----------
class LoanRequest(BaseModel):
    available_margin: float = Field(ge=0)
    contribution_pct: float = Field(default=0.10, gt=0, le=1)
    override_project_cost: float | None = Field(default=None, ge=0)


class RepaymentRequest(BaseModel):
    loan_id: str | None = None
    principal: float | None = Field(default=None, ge=0)
    annual_rate: float | None = None
    tenure_years: int | None = None
    moratorium_months: int | None = None
    start_date: str | None = None
    capitalize_interest: bool = True
    monthly_revenue: float = Field(default=0, ge=0)
    monthly_expenses: float = Field(default=0, ge=0)
    expenses: dict | None = None


# ---------- Reports ----------
class ReportCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    recommendation_id: str | None = None
    comparison_recommendation_ids: list[str] = Field(default_factory=list)
    analysis_id: str | None = None
    loan_id: str | None = None
    business_name: str = ""
    location_label: str = ""
    language: str = "en"
    report_type: str = "feasibility"
    purchase_id: str | None = None
    payload: dict | None = None


class ReportOut(ORMModel):
    id: str
    title: str
    business_name: str
    location_label: str
    status: str
    summary: dict
    payload: dict
    data_sources: list
    is_demo: bool
    created_at: datetime
    updated_at: datetime


# ---------- Subscriptions & payments ----------
class PlanOut(ORMModel):
    id: str
    code: str
    name: str
    name_kn: str
    name_hi: str
    description: str
    price_monthly: float
    price_yearly: float
    currency: str
    audience: str
    limits: dict
    features: list
    sort_order: int


class SubscriptionInfoOut(ORMModel):
    id: str
    status: str
    billing_cycle: str
    started_at: datetime
    current_period_start: datetime
    current_period_end: datetime
    cancel_at_period_end: bool
    cancelled_at: datetime | None = None
    source: str


class UsageOut(BaseModel):
    recommendations_used: int = 0
    ai_queries_used: int = 0
    feasibility_reports_used: int = 0
    recommendations_limit: int | None = None
    ai_queries_limit: int | None = None
    feasibility_reports_limit: int | None = None
    recommendations_remaining: int | None = None
    ai_queries_remaining: int | None = None
    feasibility_reports_remaining: int | None = None


class SubscriptionOverviewOut(BaseModel):
    plan: PlanOut
    subscription: SubscriptionInfoOut
    usage: UsageOut
    payment_gateway: dict
    invoices: list["InvoiceOut"] = Field(default_factory=list)
    report_purchases: list["PremiumReportPurchaseOut"] = Field(default_factory=list)


class SubscriptionCheckoutRequest(BaseModel):
    plan_code: str
    billing_cycle: str = "monthly"


class ReportCheckoutRequest(BaseModel):
    report_type: str


class ReportCatalogItem(BaseModel):
    type: str
    name: str
    description: str
    price: float
    currency: str = "INR"
    features: list[str] = Field(default_factory=list)


class PaymentConfigOut(BaseModel):
    configured: bool
    mode: str
    provider: str = "razorpay"
    key_id: str = ""
    webhook_configured: bool = False
    message: str


class CheckoutResponse(BaseModel):
    configured: bool = True
    transaction_id: str
    provider: str = "razorpay"
    key_id: str
    order_id: str
    amount: float
    currency: str
    receipt: str
    name: str
    description: str
    prefill: dict = Field(default_factory=dict)


class PaymentVerifyRequest(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str


class PaymentVerifyResponse(BaseModel):
    status: str
    transaction_id: str
    purpose: str
    subscription_id: str | None = None
    purchase_id: str | None = None
    invoice_id: str | None = None
    message: str


class PaymentTransactionOut(ORMModel):
    id: str
    purpose: str
    plan_id: str | None = None
    report_type: str | None = None
    amount: float
    currency: str
    status: str
    provider: str
    provider_order_id: str | None = None
    provider_payment_id: str | None = None
    receipt: str
    failure_reason: str
    notes: dict
    paid_at: datetime | None = None
    refunded_at: datetime | None = None
    created_at: datetime


class PremiumReportPurchaseOut(ORMModel):
    id: str
    report_type: str
    amount: float
    status: str
    payment_transaction_id: str
    report_id: str | None = None
    purchased_at: datetime | None = None
    consumed_at: datetime | None = None
    created_at: datetime


class InvoiceOut(ORMModel):
    id: str
    invoice_number: str
    transaction_id: str
    subtotal: float
    tax: float
    total: float
    currency: str
    status: str
    line_items: list
    billing_name: str
    billing_email: str
    issued_at: datetime
    paid_at: datetime | None = None


# ---------- AI ----------
class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    language: str = "en"
    session_key: str | None = None
    context: dict | None = None


class ChatResponse(BaseModel):
    session_key: str
    reply: str
    language: str
    engine: str
    suggestions: list[str]
    conversation_id: str


# ---------- Applications ----------
class ApplicationCreate(BaseModel):
    institution_id: str | None = None
    report_id: str | None = None
    scheme_code: str = ""
    requested_amount: float = Field(default=0, ge=0)


class ApplicationReview(BaseModel):
    status: str
    officer_comments: str = ""


class ApplicationOut(ORMModel):
    id: str
    user_id: str
    institution_id: str | None
    report_id: str | None
    scheme_code: str
    requested_amount: float
    status: str
    officer_comments: str
    created_at: datetime
    updated_at: datetime


# ---------- Admin ----------
class CategoryUpsert(BaseModel):
    slug: str
    name: str
    name_kn: str = ""
    name_hi: str = ""
    icon: str = "briefcase"
    description: str = ""
    is_active: bool = True


class SchemeUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    max_project_cost: float | None = None
    max_loan_amount: float | None = None
    interest_rate: float | None = None
    tenure_years: int | None = None
    moratorium_months: int | None = None
    beneficiary_contribution_pct: float | None = None
    is_active: bool | None = None


class RoleUpdate(BaseModel):
    role: str


# ---------- Financial assistance ----------
class BankProductCreate(BaseModel):
    institution_id: str | None = None
    bank_name: str
    product_name: str
    description: str = ""
    min_loan_amount: float = 0
    max_loan_amount: float = 0
    interest_rate_min: float = 0
    interest_rate_max: float = 0
    tenure_months_min: int = 0
    tenure_months_max: int = 0
    processing_fee_note: str = "As per bank policy"
    eligibility: list[str] = Field(default_factory=list)
    required_documents: list[str] = Field(default_factory=list)
    official_url: str = ""
    is_active: bool = True
    is_demo: bool = True


class BankProductOut(ORMModel):
    id: str
    institution_id: str | None = None
    bank_name: str
    product_name: str
    description: str
    min_loan_amount: float
    max_loan_amount: float
    interest_rate_min: float
    interest_rate_max: float
    tenure_months_min: int
    tenure_months_max: int
    processing_fee_note: str
    eligibility: list
    required_documents: list
    official_url: str
    is_active: bool
    is_demo: bool
    created_at: datetime


class EnquiryCreate(BaseModel):
    bank_product_id: str | None = None
    institution_id: str | None = None
    scheme_code: str = ""
    business_name: str = ""
    business_type: str = ""
    requested_amount: float = Field(default=0, ge=0)
    purpose: str = ""
    applicant_name: str = ""
    applicant_mobile: str = ""
    applicant_email: str = ""
    location_label: str = ""
    bank_name: str = ""
    product_name: str = ""
    consent_to_share: bool = False
    consent_text: str = ""


class EnquiryStatusUpdate(BaseModel):
    status: str | None = None
    bank_comment: str | None = None


class EligibilityCheckRequest(BaseModel):
    project_cost: float = Field(default=0, ge=0)
    available_margin: float = Field(default=0, ge=0)
    requested_amount: float = Field(default=0, ge=0)
    business_type: str = Field(default="", max_length=120)


class PartnerEligibilityRequest(BaseModel):
    """Validated input for a bank-partner eligibility check.

    Known fields are validated; ``extra="allow"`` keeps the door open for
    partner-specific fields without letting unvalidated values reach the bank.
    """

    model_config = ConfigDict(extra="allow")

    consent_to_share: bool = False
    requested_amount: float = Field(default=0, ge=0)
    project_cost: float | None = Field(default=None, ge=0)
    available_margin: float | None = Field(default=None, ge=0)
    business_type: str = Field(default="", max_length=120)
    business_name: str = Field(default="", max_length=200)
    purpose: str = Field(default="", max_length=2000)
    location_label: str = Field(default="", max_length=255)


class EnquiryOut(ORMModel):
    id: str
    user_id: str
    bank_product_id: str | None
    institution_id: str | None
    scheme_code: str
    business_name: str
    business_type: str
    requested_amount: float
    purpose: str
    applicant_name: str
    applicant_mobile: str
    applicant_email: str
    location_label: str
    consent_to_share: bool
    consent_text: str
    status: str
    bank_comment: str
    source: str
    meta: dict
    created_at: datetime
    updated_at: datetime


TokenResponse.model_rebuild()
SubscriptionOverviewOut.model_rebuild()

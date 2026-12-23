from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def uid() -> str:
    return uuid.uuid4().hex


def now() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, onupdate=now
    )


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    full_name: Mapped[str] = mapped_column(String(160))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    mobile: Mapped[str] = mapped_column(String(20), index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(30), default="entrepreneur", index=True)
    language: Mapped[str] = mapped_column(String(8), default="en")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    verification_code: Mapped[str | None] = mapped_column(String(12), nullable=True)
    institution_id: Mapped[str | None] = mapped_column(
        ForeignKey("institutions.id"), nullable=True
    )
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    consent_data_use: Mapped[bool] = mapped_column(Boolean, default=False)

    profile: Mapped["UserProfile | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )


class UserProfile(Base, TimestampMixin):
    __tablename__ = "user_profiles"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    state: Mapped[str] = mapped_column(String(80), default="")
    district: Mapped[str] = mapped_column(String(80), default="")
    block: Mapped[str] = mapped_column(String(80), default="")
    gram_panchayat: Mapped[str] = mapped_column(String(120), default="")
    village: Mapped[str] = mapped_column(String(120), default="")
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    available_capital: Mapped[float] = mapped_column(Float, default=0.0)
    business_experience: Mapped[str] = mapped_column(String(40), default="none")
    preferred_category: Mapped[str | None] = mapped_column(String(80), nullable=True)
    available_resources: Mapped[str] = mapped_column(Text, default="")

    user: Mapped[User] = relationship(back_populates="profile")


class Institution(Base, TimestampMixin):
    __tablename__ = "institutions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    type: Mapped[str] = mapped_column(String(60), default="bank")
    state: Mapped[str] = mapped_column(String(80), default="")
    district: Mapped[str] = mapped_column(String(80), default="")
    contact_email: Mapped[str] = mapped_column(String(255), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class BusinessCategory(Base, TimestampMixin):
    __tablename__ = "business_categories"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    name_kn: Mapped[str] = mapped_column(String(160), default="")
    name_hi: Mapped[str] = mapped_column(String(160), default="")
    icon: Mapped[str] = mapped_column(String(60), default="briefcase")
    description: Mapped[str] = mapped_column(Text, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)


class BusinessOpportunity(Base, TimestampMixin):
    __tablename__ = "business_opportunities"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    category_slug: Mapped[str] = mapped_column(String(80), index=True)
    name: Mapped[str] = mapped_column(String(160))
    name_kn: Mapped[str] = mapped_column(String(200), default="")
    name_hi: Mapped[str] = mapped_column(String(200), default="")
    min_investment: Mapped[float] = mapped_column(Float, default=100000)
    max_investment: Mapped[float] = mapped_column(Float, default=500000)
    description: Mapped[str] = mapped_column(Text, default="")
    base_monthly_revenue: Mapped[float] = mapped_column(Float, default=60000)
    base_margin: Mapped[float] = mapped_column(Float, default=0.22)
    risk_level: Mapped[str] = mapped_column(String(20), default="medium")
    required_resources: Mapped[list] = mapped_column(JSON, default=list)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)


class Location(Base, TimestampMixin):
    __tablename__ = "locations"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    state: Mapped[str] = mapped_column(String(80))
    district: Mapped[str] = mapped_column(String(80))
    block: Mapped[str] = mapped_column(String(80), default="")
    gram_panchayat: Mapped[str] = mapped_column(String(120), default="")
    village: Mapped[str] = mapped_column(String(120), default="")
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    radius_km: Mapped[float] = mapped_column(Float, default=8.0)


class MarketAnalysis(Base, TimestampMixin):
    __tablename__ = "market_analysis"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    location_id: Mapped[str | None] = mapped_column(ForeignKey("locations.id"), nullable=True)
    radius_km: Mapped[float] = mapped_column(Float, default=8.0)
    population: Mapped[int] = mapped_column(Integer, default=0)
    households: Mapped[int] = mapped_column(Integer, default=0)
    potential_customers: Mapped[int] = mapped_column(Integer, default=0)
    purchasing_power_index: Mapped[float] = mapped_column(Float, default=0.0)
    demand_index: Mapped[float] = mapped_column(Float, default=0.0)
    accessibility_score: Mapped[float] = mapped_column(Float, default=0.0)
    competitor_count: Mapped[int] = mapped_column(Integer, default=0)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    data_source: Mapped[str] = mapped_column(String(200), default="demonstration")
    confidence: Mapped[str] = mapped_column(String(20), default="low")
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)


class CompetitorLocation(Base, TimestampMixin):
    __tablename__ = "competitor_locations"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    analysis_id: Mapped[str | None] = mapped_column(
        ForeignKey("market_analysis.id"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(200), default="Unnamed business")
    category: Mapped[str] = mapped_column(String(80), default="other", index=True)
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    distance_km: Mapped[float] = mapped_column(Float, default=0.0)
    source: Mapped[str] = mapped_column(String(120), default="OpenStreetMap")
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)


class GeospatialAnalysis(Base, TimestampMixin):
    __tablename__ = "geospatial_analysis"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(200), default="")
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    radius_km: Mapped[float] = mapped_column(Float, default=5.0)
    category: Mapped[str | None] = mapped_column(String(80), nullable=True)
    population: Mapped[int] = mapped_column(Integer, default=0)
    competitor_count: Mapped[int] = mapped_column(Integer, default=0)
    opportunity_score: Mapped[float] = mapped_column(Float, default=0.0)
    accessibility_score: Mapped[float] = mapped_column(Float, default=0.0)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    data_source: Mapped[str] = mapped_column(String(240), default="demonstration")
    confidence: Mapped[str] = mapped_column(String(20), default="low")
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)


class LocalSearchEvent(Base, TimestampMixin):
    """De-identified platform search event used only for aggregate analytics.

    Deliberately has no user_id, IP address or free-text query, so individual
    search histories cannot be reconstructed or exposed.
    """

    __tablename__ = "local_search_events"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    category: Mapped[str] = mapped_column(String(80), index=True)
    state: Mapped[str] = mapped_column(String(80), default="", index=True)
    district: Mapped[str] = mapped_column(String(80), default="", index=True)
    taluk: Mapped[str] = mapped_column(String(80), default="")
    village: Mapped[str] = mapped_column(String(120), default="")
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    radius_km: Mapped[float] = mapped_column(Float, default=5.0)
    source: Mapped[str] = mapped_column(String(40), default="internal_search", index=True)


class LocalCustomerSurvey(Base, TimestampMixin):
    """Voluntary, structured local demand survey. No names/contact details."""

    __tablename__ = "local_customer_surveys"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    category: Mapped[str] = mapped_column(String(80), index=True)
    demand_level: Mapped[str] = mapped_column(String(20), default="medium", index=True)
    current_source: Mapped[str] = mapped_column(String(30), default="local")
    state: Mapped[str] = mapped_column(String(80), default="", index=True)
    district: Mapped[str] = mapped_column(String(80), default="", index=True)
    taluk: Mapped[str] = mapped_column(String(80), default="")
    village: Mapped[str] = mapped_column(String(120), default="")
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    radius_km: Mapped[float] = mapped_column(Float, default=5.0)
    consent: Mapped[bool] = mapped_column(Boolean, default=False)
    source: Mapped[str] = mapped_column(String(40), default="voluntary_survey")


class LocalDemandAnalysis(Base, TimestampMixin):
    __tablename__ = "local_demand_analysis"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    state: Mapped[str] = mapped_column(String(80), default="")
    district: Mapped[str] = mapped_column(String(80), default="")
    taluk: Mapped[str] = mapped_column(String(80), default="")
    village: Mapped[str] = mapped_column(String(120), default="")
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    radius_km: Mapped[float] = mapped_column(Float, default=5.0)
    category: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    total_searches: Mapped[int] = mapped_column(Integer, default=0)
    survey_responses: Mapped[int] = mapped_column(Integer, default=0)
    population: Mapped[int | None] = mapped_column(Integer, nullable=True)
    competitor_count: Mapped[int] = mapped_column(Integer, default=0)
    top_category: Mapped[str | None] = mapped_column(String(80), nullable=True)
    top_opportunity_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence: Mapped[str] = mapped_column(String(20), default="low")
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    data_sources: Mapped[list] = mapped_column(JSON, default=list)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)


class BusinessRecommendation(Base, TimestampMixin):
    __tablename__ = "business_recommendations"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    analysis_id: Mapped[str | None] = mapped_column(
        ForeignKey("market_analysis.id"), nullable=True
    )
    category_slug: Mapped[str] = mapped_column(String(80), index=True)
    business_name: Mapped[str] = mapped_column(String(160))
    opportunity_score: Mapped[float] = mapped_column(Float, default=0.0)
    estimated_investment: Mapped[float] = mapped_column(Float, default=0.0)
    demand_level: Mapped[str] = mapped_column(String(20), default="medium")
    competition_level: Mapped[str] = mapped_column(String(20), default="medium")
    potential_customers: Mapped[int] = mapped_column(Integer, default=0)
    monthly_expenses: Mapped[float] = mapped_column(Float, default=0.0)
    monthly_revenue: Mapped[float] = mapped_column(Float, default=0.0)
    monthly_profit: Mapped[float] = mapped_column(Float, default=0.0)
    break_even_months: Mapped[float] = mapped_column(Float, default=0.0)
    risks: Mapped[list] = mapped_column(JSON, default=list)
    resources: Mapped[list] = mapped_column(JSON, default=list)
    reasoning: Mapped[str] = mapped_column(Text, default="")
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)


class GovernmentScheme(Base, TimestampMixin):
    __tablename__ = "government_schemes"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    min_project_cost: Mapped[float] = mapped_column(Float, default=0)
    max_project_cost: Mapped[float] = mapped_column(Float, default=0)
    max_loan_amount: Mapped[float] = mapped_column(Float, default=0)
    interest_rate: Mapped[float] = mapped_column(Float, default=0)
    tenure_years: Mapped[int] = mapped_column(Integer, default=3)
    moratorium_months: Mapped[int] = mapped_column(Integer, default=3)
    beneficiary_contribution_pct: Mapped[float] = mapped_column(Float, default=0.10)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class LoanCalculation(Base, TimestampMixin):
    __tablename__ = "loan_calculations"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    scheme_code: Mapped[str] = mapped_column(String(40), default="")
    available_margin: Mapped[float] = mapped_column(Float)
    project_cost: Mapped[float] = mapped_column(Float)
    loan_required: Mapped[float] = mapped_column(Float)
    eligible_loan: Mapped[float] = mapped_column(Float)
    beneficiary_contribution: Mapped[float] = mapped_column(Float)
    additional_funding_required: Mapped[float] = mapped_column(Float, default=0)
    interest_rate: Mapped[float] = mapped_column(Float, default=0)
    tenure_years: Mapped[int] = mapped_column(Integer, default=0)
    moratorium_months: Mapped[int] = mapped_column(Integer, default=0)
    quarterly_instalment: Mapped[float] = mapped_column(Float, default=0)
    total_interest: Mapped[float] = mapped_column(Float, default=0)
    total_repayment: Mapped[float] = mapped_column(Float, default=0)
    is_within_scheme: Mapped[bool] = mapped_column(Boolean, default=True)
    warnings: Mapped[list] = mapped_column(JSON, default=list)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)


class RepaymentSchedule(Base, TimestampMixin):
    __tablename__ = "repayment_schedules"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    loan_id: Mapped[str] = mapped_column(ForeignKey("loan_calculations.id"), index=True)
    schedule: Mapped[list] = mapped_column(JSON, default=list)
    affordability: Mapped[dict] = mapped_column(JSON, default=dict)
    start_date: Mapped[str] = mapped_column(String(20), default="")


class OperationalExpense(Base, TimestampMixin):
    __tablename__ = "operational_expenses"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    label: Mapped[str] = mapped_column(String(120))
    raw_material: Mapped[float] = mapped_column(Float, default=0)
    labour: Mapped[float] = mapped_column(Float, default=0)
    transportation: Mapped[float] = mapped_column(Float, default=0)
    electricity: Mapped[float] = mapped_column(Float, default=0)
    maintenance: Mapped[float] = mapped_column(Float, default=0)
    working_capital: Mapped[float] = mapped_column(Float, default=0)
    monthly_revenue: Mapped[float] = mapped_column(Float, default=0)


class FeasibilityReport(Base, TimestampMixin):
    __tablename__ = "feasibility_reports"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    business_name: Mapped[str] = mapped_column(String(160), default="")
    location_label: Mapped[str] = mapped_column(String(255), default="")
    recommendation_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    loan_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="draft", index=True)
    summary: Mapped[dict] = mapped_column(JSON, default=dict)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    data_sources: Mapped[list] = mapped_column(JSON, default=list)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)


class AIConversation(Base, TimestampMixin):
    __tablename__ = "ai_conversations"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    session_key: Mapped[str] = mapped_column(String(64), index=True)
    title: Mapped[str] = mapped_column(String(200), default="New conversation")
    language: Mapped[str] = mapped_column(String(8), default="en")
    messages: Mapped[list] = mapped_column(JSON, default=list)
    engine: Mapped[str] = mapped_column(String(40), default="rule-based")


class Application(Base, TimestampMixin):
    __tablename__ = "applications"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    institution_id: Mapped[str | None] = mapped_column(
        ForeignKey("institutions.id"), nullable=True, index=True
    )
    report_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    scheme_code: Mapped[str] = mapped_column(String(40), default="")
    requested_amount: Mapped[float] = mapped_column(Float, default=0)
    status: Mapped[str] = mapped_column(String(30), default="submitted", index=True)
    officer_comments: Mapped[str] = mapped_column(Text, default="")
    reviewed_by: Mapped[str | None] = mapped_column(String(32), nullable=True)


class AuditLog(Base, TimestampMixin):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    actor_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    actor_role: Mapped[str] = mapped_column(String(30), default="")
    action: Mapped[str] = mapped_column(String(80), index=True)
    entity: Mapped[str] = mapped_column(String(80), default="")
    entity_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    ip_address: Mapped[str | None] = mapped_column(String(60), nullable=True)


class BankProduct(Base, TimestampMixin):
    __tablename__ = "bank_products"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    institution_id: Mapped[str | None] = mapped_column(ForeignKey("institutions.id"), nullable=True, index=True)
    bank_name: Mapped[str] = mapped_column(String(200))
    product_name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    min_loan_amount: Mapped[float] = mapped_column(Float, default=0)
    max_loan_amount: Mapped[float] = mapped_column(Float, default=0)
    interest_rate_min: Mapped[float] = mapped_column(Float, default=0)
    interest_rate_max: Mapped[float] = mapped_column(Float, default=0)
    tenure_months_min: Mapped[int] = mapped_column(Integer, default=0)
    tenure_months_max: Mapped[int] = mapped_column(Integer, default=0)
    processing_fee_note: Mapped[str] = mapped_column(String(255), default="As per bank policy")
    eligibility: Mapped[list] = mapped_column(JSON, default=list)
    required_documents: Mapped[list] = mapped_column(JSON, default=list)
    official_url: Mapped[str] = mapped_column(String(500), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)


class LoanEnquiry(Base, TimestampMixin):
    __tablename__ = "loan_enquiries"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    bank_product_id: Mapped[str | None] = mapped_column(ForeignKey("bank_products.id"), nullable=True, index=True)
    institution_id: Mapped[str | None] = mapped_column(ForeignKey("institutions.id"), nullable=True, index=True)
    scheme_code: Mapped[str] = mapped_column(String(40), default="")
    business_name: Mapped[str] = mapped_column(String(200), default="")
    business_type: Mapped[str] = mapped_column(String(120), default="")
    requested_amount: Mapped[float] = mapped_column(Float, default=0)
    purpose: Mapped[str] = mapped_column(Text, default="")
    applicant_name: Mapped[str] = mapped_column(String(160), default="")
    applicant_mobile: Mapped[str] = mapped_column(String(20), default="")
    applicant_email: Mapped[str] = mapped_column(String(255), default="")
    location_label: Mapped[str] = mapped_column(String(255), default="")
    consent_to_share: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_text: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(40), default="Pending Bank Integration", index=True)
    bank_comment: Mapped[str] = mapped_column(Text, default="")
    assigned_officer_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    source: Mapped[str] = mapped_column(String(40), default="web")
    meta: Mapped[dict] = mapped_column(JSON, default=dict)


class SubscriptionPlan(Base, TimestampMixin):
    __tablename__ = "subscription_plans"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    name_kn: Mapped[str] = mapped_column(String(160), default="")
    name_hi: Mapped[str] = mapped_column(String(160), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    price_monthly: Mapped[float] = mapped_column(Float, default=0)
    price_yearly: Mapped[float] = mapped_column(Float, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="INR")
    audience: Mapped[str] = mapped_column(String(40), default="all", index=True)
    limits: Mapped[dict] = mapped_column(JSON, default=dict)
    features: Mapped[list] = mapped_column(JSON, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    subscriptions: Mapped[list["UserSubscription"]] = relationship(back_populates="plan")


class UserSubscription(Base, TimestampMixin):
    __tablename__ = "user_subscriptions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    plan_id: Mapped[str] = mapped_column(ForeignKey("subscription_plans.id"), index=True)
    status: Mapped[str] = mapped_column(String(30), default="active", index=True)
    billing_cycle: Mapped[str] = mapped_column(String(20), default="monthly")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    current_period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    current_period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    cancel_at_period_end: Mapped[bool] = mapped_column(Boolean, default=False)
    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    source: Mapped[str] = mapped_column(String(40), default="free")
    last_payment_transaction_id: Mapped[str | None] = mapped_column(
        ForeignKey("payment_transactions.id"), nullable=True
    )

    plan: Mapped[SubscriptionPlan] = relationship(back_populates="subscriptions")
    usage: Mapped[list["SubscriptionUsage"]] = relationship(
        back_populates="subscription", cascade="all, delete-orphan"
    )


class SubscriptionUsage(Base, TimestampMixin):
    __tablename__ = "subscription_usage"
    __table_args__ = (
        UniqueConstraint("subscription_id", "period_start", name="uq_usage_subscription_period"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    subscription_id: Mapped[str] = mapped_column(
        ForeignKey("user_subscriptions.id"), index=True
    )
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    recommendations_used: Mapped[int] = mapped_column(Integer, default=0)
    ai_queries_used: Mapped[int] = mapped_column(Integer, default=0)
    feasibility_reports_used: Mapped[int] = mapped_column(Integer, default=0)

    subscription: Mapped[UserSubscription] = relationship(back_populates="usage")


class PaymentTransaction(Base, TimestampMixin):
    __tablename__ = "payment_transactions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    purpose: Mapped[str] = mapped_column(String(30), index=True)  # subscription/report
    plan_id: Mapped[str | None] = mapped_column(
        ForeignKey("subscription_plans.id"), nullable=True, index=True
    )
    report_type: Mapped[str | None] = mapped_column(String(60), nullable=True, index=True)
    amount: Mapped[float] = mapped_column(Float, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="INR")
    status: Mapped[str] = mapped_column(String(30), default="created", index=True)
    provider: Mapped[str] = mapped_column(String(30), default="razorpay")
    provider_order_id: Mapped[str | None] = mapped_column(
        String(120), unique=True, nullable=True, index=True
    )
    provider_payment_id: Mapped[str | None] = mapped_column(
        String(120), nullable=True, index=True
    )
    receipt: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    failure_reason: Mapped[str] = mapped_column(Text, default="")
    notes: Mapped[dict] = mapped_column(JSON, default=dict)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    refunded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class PremiumReportPurchase(Base, TimestampMixin):
    __tablename__ = "premium_report_purchases"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    report_type: Mapped[str] = mapped_column(String(60), index=True)
    amount: Mapped[float] = mapped_column(Float, default=0)
    status: Mapped[str] = mapped_column(String(30), default="pending", index=True)
    payment_transaction_id: Mapped[str] = mapped_column(
        ForeignKey("payment_transactions.id"), unique=True, index=True
    )
    report_id: Mapped[str | None] = mapped_column(
        ForeignKey("feasibility_reports.id"), nullable=True, index=True
    )
    purchased_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    consumed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class Invoice(Base, TimestampMixin):
    __tablename__ = "invoices"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    invoice_number: Mapped[str] = mapped_column(String(60), unique=True, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    transaction_id: Mapped[str] = mapped_column(
        ForeignKey("payment_transactions.id"), unique=True, index=True
    )
    subtotal: Mapped[float] = mapped_column(Float, default=0)
    tax: Mapped[float] = mapped_column(Float, default=0)
    total: Mapped[float] = mapped_column(Float, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="INR")
    status: Mapped[str] = mapped_column(String(30), default="paid", index=True)
    line_items: Mapped[list] = mapped_column(JSON, default=list)
    billing_name: Mapped[str] = mapped_column(String(160), default="")
    billing_email: Mapped[str] = mapped_column(String(255), default="")
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RevenueEvent(Base, TimestampMixin):
    __tablename__ = "revenue_events"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(String(60), index=True)  # report_sale/subscription/lead_fee/featured_listing
    amount: Mapped[float] = mapped_column(Float, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="INR")
    status: Mapped[str] = mapped_column(String(30), default="recorded")
    reference_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    note: Mapped[str] = mapped_column(Text, default="")


Index("ix_market_user_created", MarketAnalysis.user_id, MarketAnalysis.created_at)
Index("ix_reco_user_created", BusinessRecommendation.user_id, BusinessRecommendation.created_at)
Index("ix_subscription_user_status", UserSubscription.user_id, UserSubscription.status)
Index("ix_usage_user_period", SubscriptionUsage.user_id, SubscriptionUsage.period_start)
Index("ix_payment_user_status", PaymentTransaction.user_id, PaymentTransaction.status)
Index("ix_purchase_user_status", PremiumReportPurchase.user_id, PremiumReportPurchase.status)
Index("ix_local_search_created", LocalSearchEvent.created_at)
Index("ix_local_search_geo", LocalSearchEvent.state, LocalSearchEvent.district, LocalSearchEvent.created_at)
Index("ix_local_survey_created", LocalCustomerSurvey.created_at)
Index("ix_local_survey_geo", LocalCustomerSurvey.state, LocalCustomerSurvey.district, LocalCustomerSurvey.created_at)
Index("ix_local_demand_user_created", LocalDemandAnalysis.user_id, LocalDemandAnalysis.created_at)

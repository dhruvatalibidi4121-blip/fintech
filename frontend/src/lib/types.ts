export interface UserProfile {
  state: string
  district: string
  block: string
  gram_panchayat: string
  village: string
  latitude: number | null
  longitude: number | null
  available_capital: number
  business_experience: string
  preferred_category: string | null
  available_resources: string
}

export interface User {
  id: string
  full_name: string
  email: string
  mobile: string
  role: "entrepreneur" | "institutional_officer" | "administrator"
  language: string
  is_active: boolean
  is_verified: boolean
  consent_data_use: boolean
  created_at: string
  profile: UserProfile | null
}

export interface Category {
  id: string
  slug: string
  name: string
  name_kn: string
  name_hi: string
  icon: string
  description: string
  is_active: boolean
}

export interface Scheme {
  id: string
  code: string
  name: string
  description: string
  min_project_cost: number
  max_project_cost: number
  max_loan_amount: number
  interest_rate: number
  tenure_years: number
  moratorium_months: number
  beneficiary_contribution_pct: number
  is_active: boolean
}

export interface LoanResult {
  id: string
  scheme: string | null
  scheme_code: string | null
  available_margin: number
  project_cost: number
  beneficiary_contribution: number
  loan_required: number
  eligible_loan: number
  additional_funding_required: number
  is_within_scheme: boolean
  interest_rate: number
  tenure_years: number
  moratorium_months: number
  warnings: string[]
}

export interface Competitor {
  id: string
  name: string
  category: string
  latitude: number
  longitude: number
  distance_km: number
  source: string
  is_demo: boolean
}

export interface MarketAnalysis {
  id: string
  radius_km: number
  population: number
  households: number
  potential_customers: number
  purchasing_power_index: number
  demand_index: number
  accessibility_score: number
  competitor_count: number
  data_source: string
  confidence: string
  is_demo: boolean
  payload: {
    latitude: number
    longitude: number
    village: string
    district: string
    state: string
    gaps: Gap[]
    data_sources: { name: string; freshness: string; live: boolean }[]
    population_estimate: Record<string, unknown>
    competitor_source: string
    coordinate_source: string
    [key: string]: unknown
  }
  created_at: string
}

export interface Gap {
  category: string
  category_name: string
  supply_listings: number
  gap_level: string
  note: string
}

export interface MarketResponse {
  analysis: MarketAnalysis
  competitors: Competitor[]
  gaps: Gap[]
}

export interface Recommendation {
  id: string
  business_name: string
  category_slug: string
  opportunity_score: number
  estimated_investment: number
  demand_level: string
  competition_level: string
  potential_customers: number
  monthly_expenses: number
  monthly_revenue: number
  monthly_profit: number
  break_even_months: number
  risks: string[]
  resources: string[]
  reasoning: string
  payload: {
    swot?: { strengths: string[]; weaknesses: string[]; opportunities: string[]; threats: string[] }
    pricing?: Record<string, unknown>
    demand_score?: number
    competition_score?: number
    capital_fit?: number
    competitor_listings?: number
    investment_range?: number[]
    assumptions?: string[]
    confidence?: string
    [key: string]: unknown
  }
  is_demo: boolean
  created_at: string
}

export interface RepaymentRow {
  period: number
  label: string
  opening_balance: number
  principal: number
  interest: number
  instalment: number
  closing_balance: number
}

export interface RepaymentResult {
  loan_id: string | null
  schedule_id: string | null
  schedule: {
    principal: number
    annual_rate: number
    quarterly_instalment: number
    total_interest: number
    total_repayment: number
    total_principal: number
    start_date: string
    moratorium_periods: number
    rows: RepaymentRow[]
  }
  expenses: { items: { label: string; amount: number }[]; total_monthly_expenses: number }
  affordability: {
    monthly_cash_flow: number
    monthly_instalment: number
    coverage_ratio: number | null
    band: string
    note: string
  }
  monthly_revenue: number
  monthly_expenses: number
  monthly_cash_flow: number
}

export interface Report {
  id: string
  title: string
  business_name: string
  location_label: string
  status: string
  summary: Record<string, unknown>
  payload: Record<string, unknown>
  data_sources: string[]
  is_demo: boolean
  created_at: string
  updated_at: string
}

export interface ChatResponse {
  session_key: string
  reply: string
  language: string
  engine: string
  suggestions: string[]
  conversation_id: string
}

export interface BankProduct {
  id: string
  institution_id?: string | null
  bank_name: string
  product_name: string
  description: string
  min_loan_amount: number
  max_loan_amount: number
  interest_rate_min: number
  interest_rate_max: number
  tenure_months_min: number
  tenure_months_max: number
  processing_fee_note: string
  eligibility: string[]
  required_documents: string[]
  official_url: string
  is_active: boolean
  is_demo: boolean
  simulated?: boolean
  created_at: string
}

export interface BankConnectStatus {
  state: "pending" | "demo" | "live"
  mode: "pending" | "demo" | "live"
  connected: boolean
  label: string
  indicator: "red" | "yellow" | "green"
  provider: string
  message: string
  requirements: string[]
  can_submit: boolean
  demo: boolean
  enabled?: boolean
  has_credentials?: boolean
  base_url_configured?: boolean
  https?: boolean
  environment?: string
}

export interface PartnerProductsResponse {
  state: "pending" | "demo" | "live"
  simulated: boolean
  products: BankProduct[]
}

export interface LoanEnquiry {
  id: string
  user_id: string
  bank_product_id?: string | null
  institution_id?: string | null
  scheme_code: string
  business_name: string
  business_type: string
  requested_amount: number
  purpose: string
  applicant_name: string
  applicant_mobile: string
  applicant_email: string
  location_label: string
  consent_to_share: boolean
  consent_text: string
  status: string
  bank_comment: string
  source: string
  meta: Record<string, unknown>
  created_at: string
  updated_at: string
}


export interface DashboardData {
  user: { name: string; language: string; location: string }
  stats: {
    available_margin_capital: number
    estimated_project_cost: number
    potential_loan_eligibility: number
    business_opportunities: number
    saved_reports: number
  }
  market: {
    demand_index: number
    competitor_count: number
    population: number
    village: string
    is_demo: boolean
    analysis_id: string
  } | null
  loan: {
    scheme: string | null
    project_cost: number | null
    eligible_loan: number | null
    quarterly_instalment: number | null
    total_repayment: number | null
    loan_id: string
  } | null
  recommendations: {
    id: string
    business_name: string
    category_slug: string
    opportunity_score: number
    estimated_investment: number
    monthly_profit: number
    demand_level: string
    competition_level: string
    reasoning: string
  }[]
  recent_reports: {
    id: string
    title: string
    business_name: string
    status: string
    created_at: string
  }[]
}

export interface Institution {
  id: string
  name: string
  type: string
  state: string
  district: string
}

export interface Application {
  id: string
  user_id: string
  institution_id: string | null
  report_id: string | null
  scheme_code: string
  requested_amount: number
  status: string
  officer_comments: string
  created_at: string
  updated_at: string
}

export interface SubscriptionPlan {
  id: string
  code: string
  name: string
  name_kn: string
  name_hi: string
  description: string
  price_monthly: number
  price_yearly: number
  currency: string
  audience: string
  limits: Record<string, number | boolean>
  features: string[]
  sort_order: number
}

export interface SubscriptionInfo {
  id: string
  status: string
  billing_cycle: string
  started_at: string
  current_period_start: string
  current_period_end: string
  cancel_at_period_end: boolean
  cancelled_at: string | null
  source: string
}

export interface SubscriptionUsage {
  recommendations_used: number
  ai_queries_used: number
  feasibility_reports_used: number
  recommendations_limit: number | null
  ai_queries_limit: number | null
  feasibility_reports_limit: number | null
  recommendations_remaining: number | null
  ai_queries_remaining: number | null
  feasibility_reports_remaining: number | null
}

export interface Invoice {
  id: string
  invoice_number: string
  transaction_id: string
  subtotal: number
  tax: number
  total: number
  currency: string
  status: string
  line_items: { description: string; amount: number; quantity: number }[]
  billing_name: string
  billing_email: string
  issued_at: string
  paid_at: string | null
}

export interface PaymentTransaction {
  id: string
  purpose: string
  plan_id: string | null
  report_type: string | null
  amount: number
  currency: string
  status: string
  provider: string
  provider_order_id: string | null
  provider_payment_id: string | null
  receipt: string
  failure_reason: string
  notes: Record<string, unknown>
  paid_at: string | null
  refunded_at: string | null
  created_at: string
}

export interface PremiumReportPurchase {
  id: string
  report_type: string
  amount: number
  status: string
  payment_transaction_id: string
  report_id: string | null
  purchased_at: string | null
  consumed_at: string | null
  created_at: string
}

export interface PaymentConfig {
  configured: boolean
  mode: "pending" | "test" | "live"
  provider: string
  key_id: string
  webhook_configured: boolean
  message: string
}

export interface SubscriptionOverview {
  plan: SubscriptionPlan
  subscription: SubscriptionInfo
  usage: SubscriptionUsage
  payment_gateway: PaymentConfig
  invoices: Invoice[]
  report_purchases: PremiumReportPurchase[]
}

export interface PremiumReportCatalogItem {
  type: string
  name: string
  description: string
  price: number
  currency: string
  features: string[]
}

export interface CheckoutResponse {
  configured: boolean
  transaction_id: string
  provider: string
  key_id: string
  order_id: string
  amount: number
  currency: string
  receipt: string
  name: string
  description: string
  prefill: Record<string, string>
}

export interface PaymentVerifyResponse {
  status: string
  transaction_id: string
  purpose: string
  subscription_id: string | null
  purchase_id: string | null
  invoice_id: string | null
  message: string
}

export interface AdminMonetization {
  stats: {
    total_revenue: number
    mrr: number
    arr: number
    total_users: number
    free_users: number
    paid_users: number
    conversion_rate: number
    cancellation_rate: number
    failed_payments: number
    premium_report_revenue: number
    premium_reports_sold: number
    active_paid_subscriptions: number
  }
  payment_gateway: { mode: string; configured: boolean; message: string }
  monthly_revenue: { month: string; revenue: number; subscriptions: number }[]
  subscriber_growth: { month: string; subscribers: number }[]
  plan_subscribers: { plan: string; name: string; subscribers: number }[]
  revenue_by_plan: { plan: string; name: string; revenue: number }[]
  revenue_by_report: { type: string; name: string; revenue: number; purchases: number }[]
  recent_transactions: {
    id: string
    purpose: string
    description: string
    amount: number
    currency: string
    status: string
    created_at: string
  }[]
}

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

export interface GeoPlace {
  name: string
  display_name: string
  latitude: number
  longitude: number
  type: string
  state: string
  district: string
  village: string
}

export interface GeoFacility {
  name: string
  kind: string
  latitude: number
  longitude: number
  distance_km: number
}

export interface GeoAnalysis {
  id: string
  title: string
  created_at: string
  location: {
    label: string
    state: string
    district: string
    block: string
    village: string
    coordinate_source: string
  }
  center: [number, number]
  radius_km: number
  category: string | null
  population: {
    population: number
    households: number
    density_per_sqkm: number
    source: string
    assumptions: string
    confidence: string
    is_demo: boolean
    live: boolean
    area_name: string
  }
  accessibility: {
    live: boolean
    source: string
    counts: Record<string, number>
    score: number
    assumptions: string
  }
  facilities: GeoFacility[]
  competitors: GeoFeatureCollection
  competitor_list: Competitor[]
  heatmap: GeoFeatureCollection
  gaps: Gap[]
  opportunity_score: number
  ai: {
    engine: string
    verdict: string
    summary: string
    strengths: string[]
    risks: string[]
    next_steps: string[]
    confidence: string
  }
  data_sources: { name: string; freshness: string; live: boolean; used_for: string }[]
  is_demo: boolean
  confidence: string
}

export interface GeoFeatureCollection {
  type: "FeatureCollection"
  features: {
    type: "Feature"
    geometry: { type: "Point"; coordinates: [number, number] }
    properties: {
      name?: string
      category?: string
      distance_km?: number
      source?: string
      is_demo?: boolean
      score?: number
      nearby_competitors?: number
    }
  }[]
}

export interface GeePopulation {
  status: "ok" | "not_configured" | "authentication_failed" | "no_data" | "error" | string
  message: string
  coordinates: { latitude: number; longitude: number }
  radius_km: number
  area_sq_km: number
  population: number | null
  population_density_per_sq_km: number | null
  statistics: {
    total_population: number
    area_sq_km: number
    density_per_sq_km: number | null
    aggregation: string
    native_resolution_m: number
    cell_count_approx: number | null
  } | null
  dataset: {
    id: string
    band: string | null
    name?: string
    producer?: string
    epoch?: number
    native_resolution_m?: number
    units?: string
    aggregation?: string
    license?: string
    citation?: string
    validated_at_runtime?: boolean
    available_bands?: string[]
  }
  analysis: {
    engine: string
    project: string | null
    computed_at: string | null
    cached: boolean
    method: string | null
  }
}

export interface GeoSummary {
  id: string
  title: string
  latitude: number
  longitude: number
  radius_km: number
  category: string | null
  population: number
  competitor_count: number
  opportunity_score: number
  accessibility_score: number
  confidence: string
  is_demo: boolean
  created_at: string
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

export interface DemandIntegration {
  name: string
  status: string
  detail?: string
  message?: string
  enabled?: boolean
  configured?: boolean
  available?: boolean
  note?: string
  cache_seconds?: number
}

export interface DemandCategorySignal {
  slug: string
  label: string
  local_search_count: number | null
  local_search_share_pct: number | null
  global_search_count: number
  survey_count: number | null
  survey_share_pct: number | null
  trend_relative_interest: number | null
  trend_direction: string | null
  competitor_count: number | null
  total_competitors_fetched: number | null
  competitor_pressure: number | null
  demand_score: number | null
  opportunity_score: number | null
  opportunity_level: "high" | "medium" | "low" | null
  confidence: string
  data_status: string
  reasons: string[]
  recommended_action: string
}

export interface DemandTrendPoint {
  date?: string
  month?: string
  interest: number
}

export interface DemandTrends {
  status: string
  message?: string
  source?: string
  keyword?: string | null
  geo?: string | null
  geo_label?: string | null
  timeframe?: string | null
  cached?: boolean
  relative_interest: DemandTrendPoint[]
  monthly_relative_interest: DemandTrendPoint[]
  direction: string | null
  change_pct: number | null
  state_relative_interest?: number | null
  state_rank?: number | null
  related_queries?: {
    top: { query: string; value: number }[]
    rising: { query: string; value: number }[]
  }
  note?: string
}

export interface DemandAnalysis {
  id: string
  created_at: string
  updated_at?: string
  is_demo: boolean
  source: string
  location: {
    label: string
    state: string
    district: string
    taluk: string
    village: string
    latitude: number
    longitude: number
    radius_km: number
    coordinate_source: string
  }
  category: { slug: string; label: string } | null
  searches: {
    global_total: number
    local_total: number | null
    local_available: boolean
    local_suppressed: boolean
    min_group_size: number
    window_days: number
    categories: {
      slug: string
      label: string
      global_count: number
      local_count: number | null
      local_share_pct: number | null
    }[]
  }
  surveys: {
    local_total: number | null
    local_available: boolean
    local_suppressed: boolean
    min_group_size: number
    demand_distribution: Record<string, number>
    average_demand_index: number | null
    categories: { slug: string; label: string; count: number | null; share_pct: number | null }[]
  }
  trends: DemandTrends
  competitors: {
    status: string
    source?: string
    live?: boolean
    message?: string
    total: number | null
    counts_by_category: Record<string, number>
    businesses: {
      name: string
      category: string | null
      latitude: number
      longitude: number
      distance_km: number | null
      source: string
      is_demo: boolean
    }[]
    fresh_fetched_at: string
  }
  population: {
    status: string
    message?: string
    population: number | null
    population_density_per_sq_km: number | null
    area_sq_km: number | null
    dataset?: { id?: string; name?: string; band?: string; native_resolution_m?: number } | null
    analysis?: { engine?: string; project?: string | null; cached?: boolean } | null
  }
  categories: DemandCategorySignal[]
  top_category: DemandCategorySignal | null
  selected_category: DemandCategorySignal | null
  map: {
    center: { latitude: number; longitude: number }
    radius_km: number
    competitors: {
      type: "FeatureCollection"
      features: {
        type: "Feature"
        geometry: { type: "Point"; coordinates: [number, number] }
        properties: {
          name?: string
          category?: string | null
          distance_km?: number | null
          source?: string
          is_demo?: boolean
        }
      }[]
    }
    demand_heatmap: {
      type: "FeatureCollection"
      features: {
        type: "Feature"
        geometry: { type: "Point"; coordinates: [number, number] }
        properties: {
          opportunity_score: number
          nearby_competitors: number | null
          competitor_data?: string
          distance_km: number
          modeled: boolean
          basis: string
        }
      }[]
      note?: string
    }
  }
  alternatives: {
    latitude: number
    longitude: number
    opportunity_score: number | null
    nearby_competitors: number | null
    competitor_data?: string
    distance_from_center_km: number
    label: string
    note: string
  }[]
  integration_status: DemandIntegration[]
  privacy: {
    min_group_size: number
    note: string
    [key: string]: unknown
  }
  methodology: {
    opportunity_formula: string
    demand_signals: string
    confidence: string
    note: string
    [key: string]: string
  }
  generated_at: string
}

export interface DemandSummary {
  id: string
  category: string | null
  location: {
    state: string
    district: string
    taluk: string
    village: string
    latitude: number
    longitude: number
    radius_km: number
  }
  top_category: string | null
  top_opportunity_score: number | null
  confidence: string
  population: number | null
  competitor_count: number
  is_demo: boolean
  created_at: string
}

export interface DemandOverview {
  platform: {
    window_days: number
    total_search_events: number
    total_survey_responses: number
    categories: { slug: string; label: string; searches: number; share_pct: number | null }[]
    note: string
  }
  latest_analysis: DemandAnalysis | null
  integrations: DemandIntegration[]
  categories: { slug: string; label: string }[]
  privacy: { min_group_size: number; de_identified_search_events: boolean; note: string }
}

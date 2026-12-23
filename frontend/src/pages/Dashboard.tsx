import { useEffect, useState } from "react"
import { Link, useNavigate } from "react-router-dom"
import {
  ArrowRight,
  ArrowUpRight,
  Bot,
  CalendarClock,
  Calculator,
  CreditCard,
  FileText,
  Landmark,
  Loader2,
  MapPin,
  Signal,
  Sparkles,
  Store,
  Target,
  TrendingUp,
  Users,
  Wallet,
} from "lucide-react"
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  RadialBar,
  RadialBarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts"
import toast from "react-hot-toast"
import { useI18n } from "@/lib/i18n"
import { api, apiError } from "@/lib/api"
import type { DashboardData, SubscriptionOverview } from "@/lib/types"
import { formatDate, inr, num, titleCase } from "@/lib/utils"
import { ConfidenceBadge, EmptyState, LevelBadge, ScoreRing, StatCard } from "@/components/shared"

const QUICK_ACTIONS = [
  { to: "/dashboard/market", labelKey: "dashboard.analyseVillage", label: "Analyse My Village", icon: MapPin },
  { to: "/dashboard/demand", labelKey: "dashboard.localDemand", label: "Local Demand Intelligence", icon: Signal },
  { to: "/dashboard/opportunities", labelKey: "dashboard.findBusiness", label: "Find a Business", icon: Store },
  { to: "/dashboard/calculator", labelKey: "dashboard.calculateLoan", label: "Calculate My Loan", icon: Calculator },
  { to: "/dashboard/assistant", labelKey: "dashboard.askAdvisor", label: "Ask AI Advisor", icon: Bot },
  { to: "/dashboard/reports", labelKey: "dashboard.generateReport", label: "Generate Feasibility Report", icon: FileText },
]

const CATEGORY_COLORS = ["#087653", "#16834A", "#2f9374", "#6bb497", "#B7791F", "#8A5A12"]

export default function Dashboard() {
  const { t } = useI18n()
  const navigate = useNavigate()
  const [data, setData] = useState<DashboardData | null>(null)
  const [trends, setTrends] = useState<{ category: string; score: number }[]>([])
  const [subscription, setSubscription] = useState<SubscriptionOverview | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true
    async function load() {
      try {
        const [dash, tr, sub] = await Promise.all([
          api.get<DashboardData>("/dashboard/entrepreneur"),
          api.get("/dashboard/trends"),
          api.get<SubscriptionOverview>("/subscriptions/me").catch(() => null),
        ])
        if (!active) return
        setData(dash.data)
        setTrends(tr.data.opportunity_by_category)
        setSubscription(sub?.data ?? null)
      } catch (err) {
        toast.error(apiError(err))
      } finally {
        if (active) setLoading(false)
      }
    }
    void load()
    return () => { active = false }
  }, [])

  if (loading) {
    return (
      <div className="grid h-[60vh] place-items-center text-muted">
        <div className="flex flex-col items-center gap-3"><Loader2 className="size-6 animate-spin text-forest-500" /><p className="text-sm">Loading your dashboard…</p></div>
      </div>
    )
  }
  if (!data) return null

  const demandData = data.market
    ? [
        { name: "Demand", value: data.market.demand_index, fill: "#087653" },
        { name: "Population reach", value: Math.min(100, data.market.population / 300), fill: "#16834A" },
        { name: "Opportunity", value: data.recommendations[0]?.opportunity_score ?? 0, fill: "#B7791F" },
      ]
    : []

  const trendData = trends.slice(0, 6).map((t) => ({ category: titleCase(t.category), score: t.score }))
  const paymentForecast = data.loan?.quarterly_instalment
    ? Array.from({ length: 8 }).map((_, i) => ({
        quarter: `Q${i + 1}`,
        amount: Math.round(data.loan!.quarterly_instalment! * (1 + (i % 3 === 0 ? 0.02 : 0))),
      }))
    : []

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <p className="section-label">{t("nav.overview")}</p>
          <h1 className="mt-1 font-display text-[26px] font-semibold text-heading sm:text-[28px]">
            Namaskara, {data.user.name.split(" ")[0]} 👋
          </h1>
          <p className="mt-1 flex items-center gap-1.5 text-sm text-muted">
            <MapPin className="size-3.5 text-forest-500" /> {data.user.location || "Set your location in Profile"}
          </p>
        </div>
        <div className="flex gap-2">
          <Link to="/dashboard/market" className="btn-secondary"><MapPin className="size-4" /> Analyse village</Link>
          <Link to="/dashboard/opportunities" className="btn-primary"><Target className="size-4" /> Find businesses</Link>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
        <StatCard label={t("dashboard.margin")} value={inr(data.stats.available_margin_capital, true)} icon={Wallet} hint="10% beneficiary share" delay={0} />
        <StatCard label={t("dashboard.projectCost")} value={inr(data.stats.estimated_project_cost, true)} icon={Landmark} accent="emerald" hint="Capital ÷ 0.10" delay={50} />
        <StatCard label={t("dashboard.loanEligibility")} value={inr(data.stats.potential_loan_eligibility, true)} icon={Calculator} accent="gold" hint="Capped to scheme limit" delay={100} />
        <StatCard label={t("dashboard.opportunities")} value={num(data.stats.business_opportunities)} icon={Store} accent="slate" hint="Scored opportunities" delay={150} />
        <StatCard label={t("dashboard.reports")} value={num(data.stats.saved_reports)} icon={FileText} accent="forest" hint="PDF-ready plans" delay={200} />
      </div>

      {subscription && (
        <div className="card-surface flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex items-start gap-3">
            <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-forest-50 text-forest-600">
              <Sparkles className="size-5" />
            </span>
            <div>
              <p className="text-[12px] font-bold uppercase tracking-wide text-muted">Your plan</p>
              <p className="font-display text-lg font-semibold text-heading">{subscription.plan.name}</p>
              <p className="text-[12px] text-muted">
                Renews {formatDate(subscription.subscription.current_period_end)}
                {!subscription.payment_gateway.configured && ` · ${subscription.payment_gateway.message}`}
              </p>
            </div>
          </div>
          <div className="grid grid-cols-3 gap-2">
            <div className="rounded-lg bg-canvas px-3 py-2 text-center">
              <p className="text-[11px] text-muted">Recommendations</p>
              <p className="text-sm font-bold text-ink">{subscription.usage.recommendations_remaining ?? "∞"} left</p>
            </div>
            <div className="rounded-lg bg-canvas px-3 py-2 text-center">
              <p className="text-[11px] text-muted">AI questions</p>
              <p className="text-sm font-bold text-ink">{subscription.usage.ai_queries_remaining ?? "∞"} left</p>
            </div>
            <div className="rounded-lg bg-canvas px-3 py-2 text-center">
              <p className="text-[11px] text-muted">Reports</p>
              <p className="text-sm font-bold text-ink">{subscription.usage.feasibility_reports_remaining ?? "∞"} left</p>
            </div>
          </div>
          <Link to="/dashboard/subscription" className="btn-secondary shrink-0 justify-center">
            <CreditCard className="size-4" /> Manage plan
          </Link>
        </div>
      )}

      <div className="card-surface">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="font-display text-[17px] font-semibold text-heading">{t("dashboard.quick")}</h2>
        </div>
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-5">
          {QUICK_ACTIONS.map((a) => (
            <Link key={a.to} to={a.to} className="group flex items-center gap-2.5 rounded-xl border border-[#EAF1EC] bg-canvas px-3 py-2.5 text-[13px] font-semibold text-ink transition hover:border-forest-200 hover:bg-forest-50">
              <span className="grid size-8 place-items-center rounded-lg bg-white text-forest-500 shadow-sm transition group-hover:bg-forest-500 group-hover:text-white"><a.icon className="size-4" /></span>
              <span className="truncate">{t(a.labelKey)}</span>
            </Link>
          ))}
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <div className="card-surface lg:col-span-2">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="font-display text-lg font-semibold text-heading">{t("dashboard.recommendations")}</h2>
              <p className="text-[13px] text-muted">Top scored opportunities from your latest analysis</p>
            </div>
            <Link to="/dashboard/opportunities" className="text-xs font-bold text-forest-600 hover:underline">{t("common.viewAll")}</Link>
          </div>
          {data.recommendations.length === 0 ? (
            <div className="mt-3">
              <EmptyState icon={Store} title="No recommendations yet" description="Run a village market analysis to generate ranked business opportunities with transparent reasoning." action={<Link to="/dashboard/market" className="btn-primary">Analyse my village</Link>} />
            </div>
          ) : (
            <div className="mt-3 space-y-2.5">
              {data.recommendations.map((r, i) => (
                <Link key={r.id} to="/dashboard/opportunities" className="flex items-center gap-3 rounded-xl border border-[#EAF1EC] p-3 transition hover:border-forest-200 hover:bg-forest-50/40">
                  <span className="grid size-7 shrink-0 place-items-center rounded-lg bg-forest-500 font-display text-xs font-bold text-white">{i + 1}</span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-bold text-ink">{r.business_name}</p>
                    <p className="truncate text-[13px] text-muted">{titleCase(r.category_slug)} · {inr(r.estimated_investment, true)} investment</p>
                  </div>
                  <div className="hidden text-right sm:block">
                    <p className="text-xs font-bold text-forest-600">{inr(r.monthly_profit)}/mo</p>
                    <div className="mt-1 flex gap-1">
                      <LevelBadge level={r.demand_level} />
                      <LevelBadge level={r.competition_level} />
                    </div>
                  </div>
                  <ScoreRing score={r.opportunity_score} size={48} />
                </Link>
              ))}
            </div>
          )}
        </div>

        <div className="space-y-5">
          <div className="card-surface">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-lg font-semibold text-heading">{t("dashboard.repayment")}</h2>
              {data.loan && <Link to="/dashboard/repayment" className="text-xs font-bold text-forest-600 hover:underline">Plan</Link>}
            </div>
            {data.loan?.quarterly_instalment ? (
              <>
                <div className="mt-2 flex items-end justify-between">
                  <div>
                    <p className="text-[13px] text-muted">Quarterly instalment</p>
                    <p className="font-display text-2xl font-extrabold text-ink">{inr(data.loan.quarterly_instalment)}</p>
                  </div>
                  <span className="rounded-lg bg-forest-50 px-2 py-1 text-xs font-bold text-forest-600">{data.loan.scheme ? titleCase(data.loan.scheme) : "Loan"}</span>
                </div>
                <div className="mt-3 h-32">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={paymentForecast} barCategoryGap={8}>
                      <CartesianGrid vertical={false} stroke="#EAF1EC" />
                      <XAxis dataKey="quarter" tickLine={false} axisLine={false} fontSize={12} stroke="#6B7C74" />
                      <YAxis hide />
                      <Tooltip formatter={(v: number) => inr(v)} cursor={{ fill: "#f0f7f3" }} />
                      <Bar dataKey="amount" radius={[4, 4, 0, 0]} fill="#16834A" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
                <p className="text-[13px] text-muted">Total repayment {inr(data.loan.total_repayment, true)} · estimates only</p>
              </>
            ) : (
              <div className="mt-3 rounded-xl border border-dashed border-[#CFE0D6] p-4 text-center">
                <p className="text-sm font-semibold text-ink">No repayment plan yet</p>
                <Link to="/dashboard/calculator" className="mt-2 inline-flex text-xs font-bold text-forest-600 hover:underline">Calculate a loan <ArrowRight className="ml-1 size-3.5" /></Link>
              </div>
            )}
          </div>

          <div className="card-surface">
            <h2 className="font-display text-lg font-semibold text-heading">{t("dashboard.demand")}</h2>
            {data.market ? (
              <>
                <div className="mt-2 flex items-center gap-4">
                  <div className="h-28 w-28 shrink-0">
                    <ResponsiveContainer width="100%" height="100%">
                      <RadialBarChart innerRadius="70%" outerRadius="100%" data={demandData} startAngle={90} endAngle={-270}>
                        <RadialBar background dataKey="value" cornerRadius={8}>
                          {demandData.map((_, i) => <Cell key={i} fill={demandData[i].fill} />)}
                        </RadialBar>
                      </RadialBarChart>
                    </ResponsiveContainer>
                  </div>
                  <div className="min-w-0 flex-1 space-y-1.5 text-xs">
                    <div className="flex justify-between"><span className="text-muted">Village</span><strong className="text-ink">{data.market.village || "—"}</strong></div>
                    <div className="flex justify-between"><span className="text-muted">Demand index</span><strong className="text-ink">{data.market.demand_index}/100</strong></div>
                    <div className="flex justify-between"><span className="text-muted">Population est.</span><strong className="text-ink">{num(data.market.population)}</strong></div>
                    <div className="flex justify-between"><span className="text-muted">Competitors</span><strong className="text-ink">{data.market.competitor_count}</strong></div>
                    <ConfidenceBadge demo={data.market.is_demo} />
                  </div>
                </div>
              </>
            ) : (
              <div className="mt-3 rounded-xl border border-dashed border-[#CFE0D6] p-4 text-center">
                <p className="text-sm font-semibold text-ink">No market analysis yet</p>
                <Link to="/dashboard/market" className="mt-2 inline-flex text-xs font-bold text-forest-600 hover:underline">Analyse village <ArrowRight className="ml-1 size-3.5" /></Link>
              </div>
            )}
          </div>
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <div className="card-surface lg:col-span-2">
          <h2 className="font-display text-lg font-semibold text-heading">Opportunity score by category</h2>
          <p className="text-[13px] text-muted">Highest score per category from your analyses</p>
          {trendData.length ? (
            <div className="mt-3 h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={trendData} layout="vertical" margin={{ left: 8, right: 16 }}>
                  <CartesianGrid horizontal={false} stroke="#EAF1EC" />
                  <XAxis type="number" domain={[0, 100]} tickLine={false} axisLine={false} fontSize={12} stroke="#6B7C74" />
                  <YAxis type="category" dataKey="category" width={110} tickLine={false} axisLine={false} fontSize={12} stroke="#5a6b63" />
                  <Tooltip cursor={{ fill: "#f0f7f3" }} />
                  <Bar dataKey="score" radius={[0, 6, 6, 0]} barSize={16}>
                    {trendData.map((_, i) => <Cell key={i} fill={CATEGORY_COLORS[i % CATEGORY_COLORS.length]} />)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="mt-6 text-sm text-muted">Run an analysis to populate this chart.</p>
          )}
        </div>

        <div className="card-surface">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-lg font-semibold text-heading">{t("dashboard.recent")}</h2>
            <Link to="/dashboard/reports" className="text-xs font-bold text-forest-600 hover:underline">{t("common.viewAll")}</Link>
          </div>
          {data.recent_reports.length === 0 ? (
            <div className="mt-3 rounded-xl border border-dashed border-[#CFE0D6] p-4 text-center">
              <p className="text-sm font-semibold text-ink">No reports yet</p>
              <Link to="/dashboard/feasibility" className="mt-2 inline-flex text-xs font-bold text-forest-600 hover:underline">Generate one <ArrowRight className="ml-1 size-3.5" /></Link>
            </div>
          ) : (
            <div className="mt-3 space-y-2">
              {data.recent_reports.map((r) => (
                <button key={r.id} onClick={() => navigate(`/dashboard/reports/${r.id}`)} className="flex w-full items-center gap-2.5 rounded-xl border border-[#EAF1EC] p-2.5 text-left transition hover:border-forest-200 hover:bg-forest-50/40">
                  <span className="grid size-8 shrink-0 place-items-center rounded-lg bg-forest-50 text-forest-600"><FileText className="size-4" /></span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-xs font-bold text-ink">{r.title}</p>
                    <p className="text-[13px] text-muted">{formatDate(r.created_at)} · {titleCase(r.status)}</p>
                  </div>
                  <ArrowUpRight className="size-3.5 text-muted" />
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="rounded-2xl border border-forest-200 bg-forest-50/60 p-4">
        <div className="flex items-start gap-3">
          <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-forest-500 text-white"><Bot className="size-4" /></span>
          <div className="flex-1">
            <p className="text-sm font-bold text-ink">Need direction? Ask GRAM-SETU AI Advisor</p>
            <p className="text-[13px] text-muted">Explain schemes, compare businesses or plan repayment in your language.</p>
          </div>
          <Link to="/dashboard/assistant" className="btn-primary shrink-0"><Bot className="size-4" /> <span className="hidden sm:inline">Chat now</span></Link>
        </div>
      </div>

      <div className="flex flex-wrap gap-3 text-[13px] text-muted">
        <span className="flex items-center gap-1.5"><Users className="size-3.5" /> {num(data.stats.business_opportunities)} opportunities discovered</span>
        <span className="flex items-center gap-1.5"><TrendingUp className="size-3.5" /> {data.market ? `${data.market.competitor_count} competitors mapped` : "Market not analysed"}</span>
        <span className="flex items-center gap-1.5"><CalendarClock className="size-3.5" /> Scheme-aware planning</span>
      </div>
    </div>
  )
}

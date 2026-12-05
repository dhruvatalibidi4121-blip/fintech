import { useCallback, useEffect, useState } from "react"
import {
  Bot,
  CalendarClock,
  CreditCard,
  FileText,
  Loader2,
  Receipt,
  ShieldCheck,
  Sparkles,
  TrendingUp,
} from "lucide-react"
import toast from "react-hot-toast"
import { PlanCards } from "@/components/PlanCards"
import { PageHeader, StatCard } from "@/components/shared"
import { api, apiError } from "@/lib/api"
import { openRazorpayCheckout } from "@/lib/razorpay"
import type {
  CheckoutResponse,
  PremiumReportCatalogItem,
  SubscriptionOverview,
  SubscriptionPlan,
} from "@/lib/types"
import { formatDate, inr } from "@/lib/utils"

function UsageMeter({
  label,
  used,
  limit,
  icon: Icon,
}: {
  label: string
  used: number
  limit: number | null
  icon: typeof Bot
}) {
  const pct = limit === null ? 0 : Math.min(100, Math.round((used / Math.max(limit, 1)) * 100))
  return (
    <div className="rounded-xl border border-[#EAF1EC] p-3">
      <div className="flex items-center justify-between">
        <p className="flex items-center gap-1.5 text-[13px] font-semibold text-ink">
          <Icon className="size-3.5 text-forest-500" /> {label}
        </p>
        <p className="text-[12px] font-bold text-muted">
          {used} / {limit === null ? "Unlimited" : limit}
        </p>
      </div>
      <div className="mt-2 h-2 overflow-hidden rounded-full bg-canvas">
        <div
          className={`h-full rounded-full ${pct >= 100 ? "bg-[#C0392B]" : "bg-forest-500"}`}
          style={{ width: limit === null ? "100%" : `${pct}%` }}
        />
      </div>
      <p className="mt-1 text-[12px] text-muted">
        {limit === null ? "Fair-use unlimited" : `${Math.max(limit - used, 0)} remaining this cycle`}
      </p>
    </div>
  )
}

export default function Subscription() {
  const [overview, setOverview] = useState<SubscriptionOverview | null>(null)
  const [plans, setPlans] = useState<SubscriptionPlan[]>([])
  const [reports, setReports] = useState<PremiumReportCatalogItem[]>([])
  const [cycle, setCycle] = useState<"monthly" | "yearly">("monthly")
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState("")

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const [subscription, planRows, reportRows] = await Promise.all([
        api.get<SubscriptionOverview>("/subscriptions/me"),
        api.get<SubscriptionPlan[]>("/plans"),
        api.get<PremiumReportCatalogItem[]>("/payments/reports/catalog"),
      ])
      setOverview(subscription.data)
      setPlans(planRows.data)
      setReports(reportRows.data)
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  async function choosePlan(plan: SubscriptionPlan) {
    if (plan.price_monthly <= 0) {
      toast("You are on the free plan until you upgrade")
      return
    }
    if (!overview?.payment_gateway.configured) {
      toast.error(overview?.payment_gateway.message ?? "Payment Gateway Configuration Pending")
      return
    }
    const selectedCycle = plan.price_yearly > 0 ? cycle : "monthly"
    setBusy(plan.code)
    try {
      const { data } = await api.post<CheckoutResponse>("/subscriptions/checkout", {
        plan_code: plan.code,
        billing_cycle: selectedCycle,
      })
      await openRazorpayCheckout(
        data,
        async (response) => {
          try {
            await api.post("/payments/verify", {
              razorpay_order_id: response.razorpay_order_id,
              razorpay_payment_id: response.razorpay_payment_id,
              razorpay_signature: response.razorpay_signature,
            })
            toast.success(`${plan.name} plan activated`)
            await load()
          } catch (err) {
            toast.error(apiError(err))
          }
        },
        () => toast("Payment cancelled — no money was deducted"),
      )
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setBusy("")
    }
  }

  async function buyReport(report: PremiumReportCatalogItem) {
    if (!overview?.payment_gateway.configured) {
      toast.error(overview?.payment_gateway.message ?? "Payment Gateway Configuration Pending")
      return
    }
    setBusy(report.type)
    try {
      const { data } = await api.post<CheckoutResponse>("/payments/reports/checkout", {
        report_type: report.type,
      })
      await openRazorpayCheckout(
        data,
        async (response) => {
          try {
            await api.post("/payments/verify", {
              razorpay_order_id: response.razorpay_order_id,
              razorpay_payment_id: response.razorpay_payment_id,
              razorpay_signature: response.razorpay_signature,
            })
            toast.success(`${report.name} purchased`)
            await load()
          } catch (err) {
            toast.error(apiError(err))
          }
        },
        () => toast("Payment cancelled — no money was deducted"),
      )
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setBusy("")
    }
  }

  async function cancelPlan() {
    setBusy("cancel")
    try {
      const { data } = await api.post<SubscriptionOverview>("/subscriptions/cancel")
      setOverview(data)
      toast.success("Subscription will stop at the end of the current cycle")
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setBusy("")
    }
  }

  async function resumePlan() {
    setBusy("resume")
    try {
      const { data } = await api.post<SubscriptionOverview>("/subscriptions/resume")
      setOverview(data)
      toast.success("Subscription resumed")
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setBusy("")
    }
  }

  if (loading && !overview) {
    return <div className="space-y-4">{[0, 1, 2].map((i) => <div key={i} className="card-surface h-36 animate-pulse" />)}</div>
  }
  if (!overview) return null

  const paidPlan = overview.plan.price_monthly > 0
  const gateway = overview.payment_gateway

  return (
    <div className="space-y-6">
      <PageHeader
        icon={CreditCard}
        eyebrow="Plans & billing"
        title="Subscription & Payments"
        description="Manage your plan, track monthly usage, purchase premium reports and download invoices."
      />

      {!gateway.configured && (
        <div className="rounded-2xl border border-gold-soft/40 bg-[#fdf3e2] p-4">
          <p className="flex items-center gap-2 text-sm font-bold text-[#8a5a12]">
            <ShieldCheck className="size-4" /> {gateway.message}
          </p>
          <p className="mt-1 text-[13px] text-[#8a5a12]">
            Paid upgrades and report purchases stay disabled until Razorpay test credentials are configured. No payment is simulated.
          </p>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Current plan" value={overview.plan.name} icon={Sparkles} accent="forest" hint={paidPlan ? `${overview.subscription.billing_cycle} billing` : "Free forever"} />
        <StatCard label="Renews / expires" value={formatDate(overview.subscription.current_period_end)} icon={CalendarClock} accent="gold" hint={overview.subscription.cancel_at_period_end ? "Cancels at cycle end" : "Auto-renews"} delay={60} />
        <StatCard label="Invoices" value={overview.invoices.length} icon={Receipt} accent="emerald" hint="Downloadable records" delay={120} />
        <StatCard label="Report purchases" value={overview.report_purchases.filter((p) => p.status === "paid").length} icon={FileText} accent="slate" hint="Unused premium reports" delay={180} />
      </div>

      <div className="grid gap-5 lg:grid-cols-[1.3fr_1fr]">
        <div className="card-surface">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 className="font-display text-[17px] font-semibold text-heading">Monthly usage</h2>
              <p className="text-[13px] text-muted">Resets on {formatDate(overview.subscription.current_period_end)}</p>
            </div>
            {paidPlan && (
              <button
                onClick={overview.subscription.cancel_at_period_end ? resumePlan : cancelPlan}
                disabled={busy === "cancel" || busy === "resume"}
                className="btn-secondary !py-1.5 text-xs"
              >
                {busy === "cancel" || busy === "resume" ? <Loader2 className="size-3.5 animate-spin" /> : null}
                {overview.subscription.cancel_at_period_end ? "Resume plan" : "Cancel plan"}
              </button>
            )}
          </div>
          <div className="mt-3 grid gap-2 sm:grid-cols-3">
            <UsageMeter label="Recommendations" used={overview.usage.recommendations_used} limit={overview.usage.recommendations_limit} icon={TrendingUp} />
            <UsageMeter label="AI questions" used={overview.usage.ai_queries_used} limit={overview.usage.ai_queries_limit} icon={Bot} />
            <UsageMeter label="Feasibility reports" used={overview.usage.feasibility_reports_used} limit={overview.usage.feasibility_reports_limit} icon={FileText} />
          </div>
          <div className="mt-4 flex flex-wrap gap-1.5">
            {Object.entries(overview.plan.limits)
              .filter(([, value]) => typeof value === "boolean")
              .map(([key, value]) => (
                <span key={key} className={`rounded-full px-2 py-0.5 text-[12px] font-bold ${value ? "bg-forest-50 text-forest-600" : "bg-canvas text-muted"}`}>
                  {key.replace(/_/g, " ")}: {value ? "Included" : "Locked"}
                </span>
              ))}
          </div>
        </div>

        <div className="card-surface">
          <h2 className="font-display text-[17px] font-semibold text-heading">Billing status</h2>
          <div className="mt-3 space-y-2 text-[13px]">
            <div className="flex justify-between gap-3"><span className="text-muted">Plan</span><span className="font-bold text-ink">{overview.plan.name}</span></div>
            <div className="flex justify-between gap-3"><span className="text-muted">Status</span><span className="font-bold capitalize text-ink">{overview.subscription.status}</span></div>
            <div className="flex justify-between gap-3"><span className="text-muted">Billing cycle</span><span className="font-bold capitalize text-ink">{overview.subscription.billing_cycle}</span></div>
            <div className="flex justify-between gap-3"><span className="text-muted">Payment gateway</span><span className={`font-bold capitalize ${gateway.configured ? "text-forest-600" : "text-[#8a5a12]"}`}>{gateway.mode}</span></div>
            <div className="flex justify-between gap-3"><span className="text-muted">Started</span><span className="font-bold text-ink">{formatDate(overview.subscription.started_at)}</span></div>
          </div>
          <div className="mt-3 rounded-xl bg-canvas p-3 text-[13px] text-muted">
            Government schemes, scheme information, basic eligibility and the basic EMI calculator remain free forever.
          </div>
        </div>
      </div>

      <div>
        <div className="mb-3 flex flex-wrap items-end justify-between gap-2">
          <div>
            <h2 className="font-display text-xl font-semibold text-heading">Change plan</h2>
            <p className="text-[13px] text-muted">Upgrade any time. Online checkout is enabled only when the gateway is configured.</p>
          </div>
          <div className="inline-flex rounded-xl border border-[#DCE6DF] bg-white p-1">
            {(["monthly", "yearly"] as const).map((option) => (
              <button key={option} onClick={() => setCycle(option)} className={`rounded-lg px-3 py-1 text-xs font-bold capitalize ${cycle === option ? "bg-forest-500 text-white" : "text-muted"}`}>{option}</button>
            ))}
          </div>
        </div>
        <PlanCards
          plans={plans}
          cycle={cycle}
          currentPlanCode={overview.plan.code}
          onChoose={choosePlan}
          busy={Boolean(busy)}
        />
      </div>

      <div>
        <h2 className="font-display text-xl font-semibold text-heading">Premium report store</h2>
        <p className="text-[13px] text-muted">Buy one report at a time. Purchased reports can be generated from the Feasibility Reports page.</p>
        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {reports.map((report) => (
            <div key={report.type} className="card-surface flex flex-col">
              <span className="grid size-9 place-items-center rounded-xl bg-forest-50 text-forest-600"><FileText className="size-4" /></span>
              <h3 className="mt-2 text-sm font-bold text-ink">{report.name}</h3>
              <p className="mt-1 flex-1 text-[12px] text-muted">{report.description}</p>
              <p className="mt-2 font-display text-xl font-extrabold text-ink">₹{report.price}</p>
              <button onClick={() => buyReport(report)} disabled={busy === report.type} className="btn-secondary mt-2 w-full justify-center !py-1.5 text-xs">
                {busy === report.type ? <Loader2 className="size-3.5 animate-spin" /> : <CreditCard className="size-3.5" />} Buy report
              </button>
            </div>
          ))}
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <div className="card-surface">
          <h2 className="flex items-center gap-1.5 font-display text-[17px] font-semibold text-heading"><Receipt className="size-4 text-forest-500" /> Invoices</h2>
          <div className="mt-2 divide-y divide-[#F1F6F2]">
            {overview.invoices.length === 0 && <p className="py-3 text-[13px] text-muted">No invoices yet.</p>}
            {overview.invoices.map((invoice) => (
              <div key={invoice.id} className="flex items-center justify-between gap-2 py-2 text-[13px]">
                <div className="min-w-0">
                  <p className="truncate font-semibold text-ink">{invoice.invoice_number}</p>
                  <p className="text-[12px] text-muted">{formatDate(invoice.issued_at)} · {invoice.status}</p>
                </div>
                <p className="shrink-0 font-bold text-ink">{inr(invoice.total)}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="card-surface">
          <h2 className="flex items-center gap-1.5 font-display text-[17px] font-semibold text-heading"><FileText className="size-4 text-forest-500" /> Report purchases</h2>
          <div className="mt-2 divide-y divide-[#F1F6F2]">
            {overview.report_purchases.length === 0 && <p className="py-3 text-[13px] text-muted">No premium reports purchased yet.</p>}
            {overview.report_purchases.map((purchase) => (
              <div key={purchase.id} className="flex items-center justify-between gap-2 py-2 text-[13px]">
                <div className="min-w-0">
                  <p className="truncate font-semibold capitalize text-ink">{purchase.report_type.replace(/_/g, " ")}</p>
                  <p className="text-[12px] capitalize text-muted">{purchase.status} · {formatDate(purchase.purchased_at ?? purchase.created_at)}</p>
                </div>
                <p className="shrink-0 font-bold text-ink">{inr(purchase.amount)}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}

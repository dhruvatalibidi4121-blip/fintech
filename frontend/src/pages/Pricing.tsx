import { useEffect, useState } from "react"
import { Link, useNavigate } from "react-router-dom"
import { ArrowLeft, FileText, Loader2, ShieldCheck } from "lucide-react"
import toast from "react-hot-toast"
import { Logo } from "@/components/Logo"
import { PlanCards } from "@/components/PlanCards"
import { useAuth } from "@/contexts/AuthContext"
import { api, apiError } from "@/lib/api"
import { useI18n } from "@/lib/i18n"
import { openRazorpayCheckout } from "@/lib/razorpay"
import type {
  CheckoutResponse,
  PaymentConfig,
  PremiumReportCatalogItem,
  SubscriptionOverview,
  SubscriptionPlan,
} from "@/lib/types"

export default function Pricing() {
  const navigate = useNavigate()
  const { user } = useAuth()
  const { t } = useI18n()
  const [plans, setPlans] = useState<SubscriptionPlan[]>([])
  const [reports, setReports] = useState<PremiumReportCatalogItem[]>([])
  const [gateway, setGateway] = useState<PaymentConfig | null>(null)
  const [currentPlan, setCurrentPlan] = useState<string | undefined>()
  const [cycle, setCycle] = useState<"monthly" | "yearly">("monthly")
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState("")

  useEffect(() => {
    let active = true
    Promise.all([
      api.get<SubscriptionPlan[]>("/plans"),
      api.get<PaymentConfig>("/payments/config"),
      api.get<PremiumReportCatalogItem[]>("/payments/reports/catalog"),
      user ? api.get<SubscriptionOverview>("/subscriptions/me") : Promise.resolve(null),
    ])
      .then(([p, g, r, sub]) => {
        if (!active) return
        setPlans(p.data)
        setGateway(g.data)
        setReports(r.data)
        setCurrentPlan(sub?.data.plan.code ?? (user ? undefined : "free"))
      })
      .catch((err) => toast.error(apiError(err)))
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [user])

  async function choosePlan(plan: SubscriptionPlan) {
    if (plan.price_monthly <= 0) {
      navigate(user ? "/dashboard/subscription" : "/register")
      return
    }
    if (!user) {
      navigate("/login", { state: { from: "/pricing" } })
      return
    }
    if (!gateway?.configured) {
      toast.error(gateway?.message ?? "Payment Gateway Configuration Pending")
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
            navigate("/dashboard/subscription")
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

  return (
    <div className="min-h-screen bg-canvas">
      <header className="sticky top-0 z-40 border-b border-[#DCE6DF]/70 bg-canvas/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6">
          <Logo />
          <div className="flex items-center gap-2">
            <Link to={user ? "/dashboard" : "/"} className="hidden items-center gap-1.5 text-sm font-semibold text-muted hover:text-forest-600 sm:flex">
              <ArrowLeft className="size-4" /> {user ? "Dashboard" : "Home"}
            </Link>
            {user ? (
              <Link to="/dashboard/subscription" className="btn-primary">My subscription</Link>
            ) : (
              <>
                <Link to="/login" className="btn-secondary">Log in</Link>
                <Link to="/register" className="btn-primary">Get started</Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:py-14">
        <div className="mx-auto max-w-3xl text-center">
          <p className="section-label">Plans & pricing</p>
          <h1 className="mt-2 font-display text-[32px] font-semibold text-heading sm:text-[40px]">
            {t("pricing.title")}
          </h1>
          <p className="mx-auto mt-3 max-w-2xl text-[15px] text-body">
            {t("pricing.subtitle")}
          </p>
          <div className="mt-5 inline-flex rounded-xl border border-[#DCE6DF] bg-white p-1">
            {(["monthly", "yearly"] as const).map((option) => (
              <button
                key={option}
                onClick={() => setCycle(option)}
                className={`rounded-lg px-4 py-1.5 text-sm font-bold capitalize transition ${cycle === option ? "bg-forest-500 text-white" : "text-muted hover:text-forest-600"}`}
              >
                {option}
                {option === "yearly" && <span className="ml-1.5 text-[11px] text-emerald-100">Save more</span>}
              </button>
            ))}
          </div>
        </div>

        {!gateway?.configured && (
          <div className="mx-auto mt-6 max-w-3xl rounded-2xl border border-gold-soft/40 bg-[#fdf3e2] p-4 text-center">
            <p className="flex items-center justify-center gap-2 text-sm font-bold text-[#8a5a12]">
              <ShieldCheck className="size-4" />
              {gateway?.message ?? "Payment Gateway Configuration Pending"}
            </p>
            <p className="mt-1 text-[13px] text-[#8a5a12]">
              Online checkout will open after Razorpay test credentials are configured. No payment is simulated.
            </p>
          </div>
        )}

        <div className="mt-8">
          {loading ? (
            <div className="grid gap-4 lg:grid-cols-3">{[0, 1, 2].map((i) => <div key={i} className="h-[420px] animate-pulse rounded-2xl bg-white" />)}</div>
          ) : (
            <PlanCards
              plans={plans}
              cycle={cycle}
              currentPlanCode={currentPlan}
              onChoose={choosePlan}
              busy={Boolean(busy)}
            />
          )}
        </div>

        <section className="mt-12">
          <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-end">
            <div>
              <p className="section-label">Pay per report</p>
              <h2 className="mt-1 font-display text-2xl font-semibold text-heading">Premium reports, no subscription needed</h2>
              <p className="mt-1 text-[14px] text-muted">Buy only the report you need. Prices are one-time and include a downloadable PDF.</p>
            </div>
            {user && <Link to="/dashboard/reports" className="btn-secondary">Go to reports</Link>}
          </div>
          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            {reports.map((report) => (
              <div key={report.type} className="card-surface flex flex-col">
                <span className="grid size-9 place-items-center rounded-xl bg-forest-50 text-forest-600"><FileText className="size-4" /></span>
                <h3 className="mt-2 text-sm font-bold text-ink">{report.name}</h3>
                <p className="mt-1 flex-1 text-[12px] text-muted">{report.description}</p>
                <p className="mt-2 font-display text-xl font-extrabold text-ink">₹{report.price}</p>
                <p className="text-[11px] text-muted">one-time</p>
              </div>
            ))}
          </div>
        </section>

        <div className="mt-10 rounded-2xl border border-forest-200 bg-forest-50/60 p-4 text-[13px] text-body">
          <strong className="text-ink">Free forever:</strong> government loan scheme discovery, scheme information, basic eligibility, basic EMI calculator, financial education and official government application links.
        </div>
        <p className="mt-6 text-center text-[12px] text-muted">
          Payments are processed by Razorpay after configuration. GRAM-SETU AI never stores card or UPI credentials.
        </p>
        {loading && <p className="mt-4 flex items-center justify-center gap-2 text-xs text-muted"><Loader2 className="size-3.5 animate-spin" /> Loading plans…</p>}
      </main>
    </div>
  )
}

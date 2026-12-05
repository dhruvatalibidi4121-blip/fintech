import { useCallback, useEffect, useMemo, useState } from "react"
import { Link, useNavigate, useParams } from "react-router-dom"
import {
  ArrowLeft,
  CreditCard,
  Download,
  FileText,
  Loader2,
  Plus,
  Printer,
  Trash2,
} from "lucide-react"
import toast from "react-hot-toast"
import { api, apiError } from "@/lib/api"
import { openRazorpayCheckout } from "@/lib/razorpay"
import type {
  CheckoutResponse,
  PaymentConfig,
  PremiumReportCatalogItem,
  PremiumReportPurchase,
  Recommendation,
  Report,
} from "@/lib/types"
import { formatDate, inr } from "@/lib/utils"
import { ConfidenceBadge, EmptyState, PageHeader } from "@/components/shared"
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog"

interface LoanOption { id: string; scheme: string; project_cost: number; eligible_loan: number }

const SECTION_LABELS: Record<string, string> = {
  profile: "Beneficiary profile",
  location: "Location",
  business: "Business",
  market: "Market intelligence",
  recommendation: "Recommendation",
  comparison: "Comparison of selected opportunities",
  swot: "SWOT analysis",
  pricing: "Pricing guidance",
  loan: "Loan structure",
  expenses: "Operating expenses",
  competitors: "Competitors",
  gaps: "Market gaps",
  final_recommendations: "Final recommendations",
}

function isObject(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null && !Array.isArray(v)
}

function renderValue(v: unknown): string {
  if (v === null || v === undefined || v === "") return "—"
  if (typeof v === "number") return Number.isInteger(v) ? String(v) : inr(v)
  if (typeof v === "boolean") return v ? "Yes" : "No"
  return String(v)
}

function KeyValues({ data }: { data: Record<string, unknown> }) {
  return (
    <div className="grid gap-x-4 gap-y-1 sm:grid-cols-2">
      {Object.entries(data).map(([k, v]) => {
        if (isObject(v) || Array.isArray(v)) return null
        return (
          <div key={k} className="flex items-center justify-between gap-3 border-b border-[#F1F6F2] py-1.5 text-[13px]">
            <span className="capitalize text-muted">{k.replace(/_/g, " ")}</span>
            <span className="text-right font-semibold text-ink">{renderValue(v)}</span>
          </div>
        )
      })}
    </div>
  )
}

export default function Reports() {
  const { reportId } = useParams()
  const navigate = useNavigate()
  const [reports, setReports] = useState<Report[]>([])
  const [detail, setDetail] = useState<Report | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState("")
  const [open, setOpen] = useState(false)
  const [recs, setRecs] = useState<Recommendation[]>([])
  const [loans, setLoans] = useState<LoanOption[]>([])
  const [catalog, setCatalog] = useState<PremiumReportCatalogItem[]>([])
  const [purchases, setPurchases] = useState<PremiumReportPurchase[]>([])
  const [gateway, setGateway] = useState<PaymentConfig | null>(null)
  const [buying, setBuying] = useState("")
  const [form, setForm] = useState({
    title: "",
    recommendation_id: "",
    loan_id: "",
    business_name: "",
    report_type: "feasibility",
    purchase_id: "",
  })
  const [creating, setCreating] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      if (reportId) {
        const { data } = await api.get<Report>(`/reports/${reportId}`)
        setDetail(data)
      } else {
        const { data } = await api.get<Report[]>("/reports/")
        setReports(data)
      }
    } catch (err) {
      toast.error(apiError(err))
      if (reportId) navigate("/dashboard/reports")
    } finally {
      setLoading(false)
    }
  }, [reportId, navigate])

  useEffect(() => { void load() }, [load])

  const loadExtras = useCallback(async () => {
    try {
      const [catalogRes, purchasesRes, gatewayRes] = await Promise.all([
        api.get<PremiumReportCatalogItem[]>("/payments/reports/catalog"),
        api.get<PremiumReportPurchase[]>("/payments/report-purchases"),
        api.get<PaymentConfig>("/payments/config"),
      ])
      setCatalog(catalogRes.data)
      setPurchases(purchasesRes.data)
      setGateway(gatewayRes.data)
    } catch {
      setCatalog([])
    }
  }, [])

  useEffect(() => {
    if (reportId) return
    void loadExtras()
  }, [reportId, loadExtras])

  useEffect(() => {
    if (!open) return
    Promise.all([api.get<Recommendation[]>("/market/recommendations"), api.get<LoanOption[]>("/loans/")])
      .then(([r, l]) => {
        setRecs(r.data)
        setLoans(l.data)
        const first = r.data[0]
        if (first) {
          setForm((f) => (f.recommendation_id ? f : { ...f, recommendation_id: first.id, business_name: first.business_name, title: `${first.business_name} — Feasibility & Business Plan` }))
        }
      })
      .catch(() => {})
  }, [open])

  const summary = useMemo(() => {
    if (!detail) return []
    const s = detail.summary as Record<string, unknown>
    return [
      { k: "Business", v: (s.business_name as string) || detail.business_name },
      { k: "Opportunity score", v: s.opportunity_score ? Math.round(Number(s.opportunity_score)) : "—" },
      { k: "Project cost", v: s.project_cost ? inr(Number(s.project_cost), true) : "—" },
      { k: "Eligible loan", v: s.eligible_loan ? inr(Number(s.eligible_loan), true) : "—" },
      { k: "Monthly profit", v: s.monthly_profit ? inr(Number(s.monthly_profit), true) : "—" },
      { k: "Break-even", v: s.break_even_months ? `${Math.round(Number(s.break_even_months))} mo` : "—" },
    ]
  }, [detail])

  async function download(r: Report) {
    setBusy(r.id)
    try {
      const lang = localStorage.getItem("gramsetu_lang") || "en"
      const res = await api.get(`/reports/${r.id}/pdf?language=${encodeURIComponent(lang)}`, { responseType: "blob" })
      const url = URL.createObjectURL(res.data)
      const a = document.createElement("a")
      a.href = url
      a.download = `${r.title.replace(/[^\w-]+/g, "_").slice(0, 60)}.pdf`
      a.click()
      URL.revokeObjectURL(url)
      toast.success("PDF downloaded")
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setBusy("")
    }
  }

  async function print(r: Report) {
    setBusy(r.id)
    try {
      const lang = localStorage.getItem("gramsetu_lang") || "en"
      const res = await api.get(`/reports/${r.id}/pdf?language=${encodeURIComponent(lang)}`, { responseType: "blob" })
      const url = URL.createObjectURL(res.data)
      window.open(url, "_blank")
      setTimeout(() => URL.revokeObjectURL(url), 60000)
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setBusy("")
    }
  }

  async function remove(r: Report) {
    if (!confirm(`Delete “${r.title}”?`)) return
    try {
      await api.delete(`/reports/${r.id}`)
      toast.success("Report deleted")
      if (reportId) navigate("/dashboard/reports")
      else load()
    } catch (err) {
      toast.error(apiError(err))
    }
  }

  async function buyReport(report: PremiumReportCatalogItem) {
    if (!gateway?.configured) {
      toast.error(gateway?.message ?? "Payment Gateway Configuration Pending")
      return
    }
    setBuying(report.type)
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
            await loadExtras()
          } catch (err) {
            toast.error(apiError(err))
          }
        },
        () => toast("Payment cancelled — no money was deducted"),
      )
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setBuying("")
    }
  }

  async function create() {
    if (form.title.trim().length < 2) { toast.error("Add a title"); return }
    setCreating(true)
    try {
      const { data } = await api.post<Report>("/reports/", {
        title: form.title,
        recommendation_id: form.recommendation_id || undefined,
        loan_id: form.loan_id || undefined,
        business_name: form.business_name,
        report_type: form.report_type,
        purchase_id: form.purchase_id || undefined,
        language: localStorage.getItem("gramsetu_lang") || "en",
      })
      toast.success("Feasibility report generated")
      setOpen(false)
      navigate(`/dashboard/reports/${data.id}`)
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setCreating(false)
    }
  }

  if (reportId) {
    if (loading) return <div className="card-surface h-64 animate-pulse" />
    if (!detail) return <EmptyState icon={FileText} title="Report not found" description="This report may have been deleted." action={<Link to="/dashboard/reports" className="btn-primary">Back to reports</Link>} />

    const payload = detail.payload
    const sections = Object.entries(SECTION_LABELS).filter(([k]) => {
      const v = payload[k]
      return isObject(v) ? Object.keys(v).length > 0 : Array.isArray(v) && v.length > 0
    })

    return (
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <button onClick={() => navigate("/dashboard/reports")} className="inline-flex items-center gap-1.5 text-sm font-semibold text-muted hover:text-forest-600"><ArrowLeft className="size-4" /> All reports</button>
          <div className="flex flex-wrap gap-2">
            <button onClick={() => print(detail)} disabled={busy === detail.id} className="btn-secondary">{busy === detail.id ? <Loader2 className="size-4 animate-spin" /> : <Printer className="size-4" />} Print</button>
            <button onClick={() => download(detail)} disabled={busy === detail.id} className="btn-primary">{busy === detail.id ? <Loader2 className="size-4 animate-spin" /> : <Download className="size-4" />} Download PDF</button>
            <button onClick={() => remove(detail)} className="btn-secondary !text-[#C0392B]"><Trash2 className="size-4" /> Delete</button>
          </div>
        </div>

        <div className="card-surface">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <ConfidenceBadge demo={detail.is_demo} />
                <span className="rounded-full bg-canvas px-2 py-0.5 text-[12px] font-bold uppercase text-muted">{detail.status}</span>
              </div>
              <h1 className="mt-2 font-display text-[26px] font-semibold text-heading">{detail.title}</h1>
              <p className="mt-1 text-[13px] text-muted">{detail.business_name} · {detail.location_label || "Location not specified"} · {formatDate(detail.created_at)}</p>
            </div>
          </div>
          <div className="mt-4 grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
            {summary.map((s) => (
              <div key={s.k} className="rounded-xl bg-canvas p-3">
                <p className="text-[12px] font-semibold uppercase text-muted">{s.k}</p>
                <p className="mt-0.5 font-display text-[17px] font-semibold text-heading">{s.v}</p>
              </div>
            ))}
          </div>
          {detail.data_sources.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-1.5">
              {detail.data_sources.map((d) => <span key={d} className="rounded-full border border-[#DCE6DF] px-2 py-0.5 text-[12px] text-muted">{d}</span>)}
            </div>
          )}
        </div>

        <div className="grid gap-5 lg:grid-cols-2">
          {sections.map(([key, label]) => {
            const value = payload[key]
            return (
              <div key={key} className={`card-surface ${key === "swot" || key === "final_recommendations" || key === "comparison" ? "lg:col-span-2" : ""}`}>
                <h2 className="font-display text-[17px] font-semibold text-heading">{label}</h2>
                <div className="mt-2">
                  {key === "comparison" && Array.isArray(value) ? (
                    <div className="overflow-x-auto">
                      <p className="mb-2 text-[13px] text-muted">Comparing {value.length} selected opportunities (side by side).</p>
                      <table className="w-full min-w-[720px] text-left text-sm">
                        <thead>
                          <tr className="border-b border-[#EAF1EC] text-[13px] text-muted">
                            {["Business", "Score", "Investment", "Revenue/mo", "Expenses/mo", "Profit/mo", "Break-even", "Demand", "Competition", "Customers"].map((h) => <th key={h} className="py-2 pr-3 font-semibold">{h}</th>)}
                          </tr>
                        </thead>
                        <tbody className="text-xs">
                          {(value as Record<string, unknown>[]).map((row, i) => (
                            <tr key={String(row.id ?? i)} className="border-b border-[#F1F6F2] align-top">
                              <td className="py-2 pr-3 font-semibold text-ink">{String(row.business_name ?? "—")}<div className="mt-1 text-[11px] font-normal text-muted capitalize">{String(row.category ?? "").replace(/_/g," ")}</div></td>
                              <td className="py-2 pr-3 text-ink">{String(row.opportunity_score ?? "—")}/100</td>
                              <td className="py-2 pr-3 text-ink">{inr(Number(row.estimated_investment || 0), true)}</td>
                              <td className="py-2 pr-3 text-ink">{inr(Number(row.monthly_revenue || 0), true)}</td>
                              <td className="py-2 pr-3 text-ink">{inr(Number(row.monthly_expenses || 0), true)}</td>
                              <td className="py-2 pr-3 text-forest-600 font-semibold">{inr(Number(row.monthly_profit || 0), true)}</td>
                              <td className="py-2 pr-3 text-ink">{row.break_even_months ? `${row.break_even_months} mo` : "—"}</td>
                              <td className="py-2 pr-3 text-ink capitalize">{String(row.demand_level ?? "—")}</td>
                              <td className="py-2 pr-3 text-ink capitalize">{String(row.competition_level ?? "—")}</td>
                              <td className="py-2 pr-3 text-ink">{String(row.potential_customers ?? "—")}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : isObject(value) ? (
                    <>
                      <KeyValues data={value} />
                      {key === "swot" && (
                        <div className="mt-2 grid grid-cols-2 gap-2">
                          {Object.entries(value).map(([k, v]) => (
                            <div key={k} className="rounded-lg bg-canvas p-2">
                              <p className="text-[12px] font-bold uppercase text-muted">{k}</p>
                              <ul className="mt-1 space-y-0.5">{(Array.isArray(v) ? v : [v]).slice(0, 4).map((x, i) => <li key={i} className="text-[13px] text-ink">• {String(x)}</li>)}</ul>
                            </div>
                          ))}
                        </div>
                      )}
                      {key === "expenses" && isObject(value.items) === false && Array.isArray(value.items) && (
                        <div className="mt-2 space-y-1">{(value.items as { label: string; amount: number }[]).map((it) => <div key={it.label} className="flex justify-between text-[13px]"><span className="text-muted">{it.label}</span><span className="font-semibold text-ink">{inr(it.amount)}</span></div>)}</div>
                      )}
                    </>
                  ) : Array.isArray(value) ? (
                    <ul className="space-y-1">
                      {value.slice(0, 12).map((item, i) => (
                        <li key={i} className="flex items-start gap-1.5 text-[13px] text-muted"><span className="mt-1 size-1.5 shrink-0 rounded-full bg-forest-400" /> {isObject(item) ? Object.values(item).filter((x) => typeof x === "string" || typeof x === "number").slice(0, 4).map(String).join(" · ") : String(item)}</li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-[13px] text-muted">{renderValue(value)}</p>
                  )}
                </div>
              </div>
            )
          })}
        </div>

        <div className="flex items-start gap-2 rounded-xl border border-gold-soft/30 bg-gold-soft/10 p-3 text-[13px] text-[#8A5A12]">
          <FileText className="mt-0.5 size-4 shrink-0" />
          <span>This feasibility report is advisory. Figures may include demonstration estimates; verify before submitting to an institution. It is not an official loan approval.</span>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        icon={FileText}
        eyebrow="Business plans"
        title="Feasibility Reports"
        description="Generate, review, print and download bank-ready feasibility reports combining market, business and financial analysis."
        actions={<button onClick={() => setOpen(true)} className="btn-primary"><Plus className="size-4" /> New report</button>}
      />

      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{[0, 1, 2].map((i) => <div key={i} className="card-surface h-40 animate-pulse" />)}</div>
      ) : reports.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="No feasibility reports yet"
          description="Create a report from a recommendation and your latest loan calculation to get a printable business plan."
          action={<button onClick={() => setOpen(true)} className="btn-primary"><Plus className="size-4" /> Create your first report</button>}
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {reports.map((r) => {
            const s = r.summary as Record<string, unknown>
            return (
              <div key={r.id} className="card-surface flex flex-col">
                <div className="flex items-start justify-between gap-2">
                  <span className="grid size-10 place-items-center rounded-xl bg-forest-50 text-forest-600"><FileText className="size-5" /></span>
                  <ConfidenceBadge demo={r.is_demo} />
                </div>
                <Link to={`/dashboard/reports/${r.id}`} className="mt-3 font-display text-[17px] font-semibold text-heading hover:text-forest-600">{r.title}</Link>
                <p className="mt-1 text-[13px] text-muted">{r.business_name} · {formatDate(r.created_at)}</p>
                <div className="mt-3 grid grid-cols-2 gap-2">
                  <div className="rounded-lg bg-canvas p-2"><p className="text-[12px] text-muted">Project cost</p><p className="text-xs font-bold text-ink">{s.project_cost ? inr(Number(s.project_cost), true) : "—"}</p></div>
                  <div className="rounded-lg bg-canvas p-2"><p className="text-[12px] text-muted">Eligible loan</p><p className="text-xs font-bold text-ink">{s.eligible_loan ? inr(Number(s.eligible_loan), true) : "—"}</p></div>
                </div>
                <div className="mt-4 flex flex-wrap gap-2">
                  <Link to={`/dashboard/reports/${r.id}`} className="btn-secondary flex-1 justify-center !py-1.5 text-xs">Open</Link>
                  <button onClick={() => download(r)} disabled={busy === r.id} title="Download PDF" className="grid size-8 place-items-center rounded-lg border border-[#DCE6DF] text-muted hover:text-forest-600">
                    {busy === r.id ? <Loader2 className="size-3.5 animate-spin" /> : <Download className="size-3.5" />}
                  </button>
                  <button onClick={() => remove(r)} title="Delete" className="grid size-8 place-items-center rounded-lg border border-[#DCE6DF] text-muted hover:text-[#C0392B]"><Trash2 className="size-3.5" /></button>
                </div>
              </div>
            )
          })}
        </div>
      )}

      {catalog.length > 0 && (
        <section>
          <div className="mb-3 flex flex-wrap items-end justify-between gap-2">
            <div>
              <h2 className="font-display text-xl font-semibold text-heading">Premium report store</h2>
              <p className="text-[13px] text-muted">Buy a report once and generate it here. No subscription required.</p>
            </div>
            {!gateway?.configured && (
              <span className="rounded-full bg-[#fdf3e2] px-3 py-1 text-[12px] font-bold text-[#8a5a12]">
                {gateway?.message ?? "Payment Gateway Configuration Pending"}
              </span>
            )}
          </div>
          {purchases.some((p) => p.status === "paid") && (
            <div className="mb-3 rounded-xl border border-forest-200 bg-forest-50/70 px-3 py-2 text-[13px] text-forest-700">
              You have {purchases.filter((p) => p.status === "paid").length} unused premium report purchase(s). Select one when generating a report.
            </div>
          )}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            {catalog.map((report) => (
              <div key={report.type} className="card-surface flex flex-col">
                <span className="grid size-9 place-items-center rounded-xl bg-forest-50 text-forest-600"><FileText className="size-4" /></span>
                <h3 className="mt-2 text-sm font-bold text-ink">{report.name}</h3>
                <p className="mt-1 flex-1 text-[12px] text-muted">{report.description}</p>
                <p className="mt-2 font-display text-xl font-extrabold text-ink">{inr(report.price)}</p>
                <p className="text-[11px] text-muted">one-time payment</p>
                <button onClick={() => buyReport(report)} disabled={buying === report.type} className="btn-secondary mt-2 w-full justify-center !py-1.5 text-xs">
                  {buying === report.type ? <Loader2 className="size-3.5 animate-spin" /> : <CreditCard className="size-3.5" />} Buy report
                </button>
              </div>
            ))}
          </div>
        </section>
      )}

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader><DialogTitle>Generate a feasibility report</DialogTitle></DialogHeader>
          <div className="space-y-3">
            <div>
              <label className="field-label">Report title</label>
              <input value={form.title} onChange={(e) => setForm((f) => ({ ...f, title: e.target.value }))} className="field-input" placeholder="Business — Feasibility & Business Plan" />
            </div>
            <div>
              <label className="field-label">Business recommendation</label>
              <select value={form.recommendation_id} onChange={(e) => { const r = recs.find((x) => x.id === e.target.value); setForm((f) => ({ ...f, recommendation_id: e.target.value, business_name: r?.business_name ?? "", title: r ? `${r.business_name} — Feasibility & Business Plan` : f.title })) }} className="field-input">
                <option value="">None (general report)</option>
                {recs.map((r) => <option key={r.id} value={r.id}>{r.business_name}</option>)}
              </select>
            </div>
            <div>
              <label className="field-label">Loan calculation (optional)</label>
              <select value={form.loan_id} onChange={(e) => setForm((f) => ({ ...f, loan_id: e.target.value }))} className="field-input">
                <option value="">Use latest loan</option>
                {loans.map((l) => <option key={l.id} value={l.id}>{inr(l.project_cost, true)} project · {inr(l.eligible_loan, true)} loan</option>)}
              </select>
            </div>
            <div>
              <label className="field-label">Report type</label>
              <select
                value={form.purchase_id}
                onChange={(e) => {
                  const purchase = purchases.find((p) => p.id === e.target.value)
                  setForm((f) => ({
                    ...f,
                    purchase_id: e.target.value,
                    report_type: purchase?.report_type ?? "feasibility",
                  }))
                }}
                className="field-input"
              >
                <option value="">Feasibility report (included in plan)</option>
                {purchases.filter((p) => p.status === "paid").map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.report_type.replace(/_/g, " ")} · paid {inr(p.amount)}
                  </option>
                ))}
              </select>
              <p className="mt-1 text-[12px] text-muted">
                Premium report types need a prior purchase. The free plan includes no detailed feasibility reports.
              </p>
            </div>
            <button onClick={create} disabled={creating} className="btn-primary w-full">{creating ? <Loader2 className="size-4 animate-spin" /> : <FileText className="size-4" />} Generate report</button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}

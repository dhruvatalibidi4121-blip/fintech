import { useEffect, useState } from "react"
import { Link, useNavigate, useSearchParams } from "react-router-dom"
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FileCheck2,
  FileText,
  Loader2,
  Printer,
  Save,
  Sparkles,
} from "lucide-react"
import toast from "react-hot-toast"
import { api, apiError } from "@/lib/api"
import { useAuth } from "@/contexts/AuthContext"
import type { LoanResult, Recommendation, Report } from "@/lib/types"
import { inr, num, titleCase } from "@/lib/utils"
import { ConfidenceBadge, EmptyState, PageHeader, ScoreRing } from "@/components/shared"

export default function Feasibility() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const requestedRec = searchParams.get("recommendation")
  const [recs, setRecs] = useState<Recommendation[]>([])
  const [loans, setLoans] = useState<LoanResult[]>([])
  const [recId, setRecId] = useState("")
  const [loanId, setLoanId] = useState("")
  const [title, setTitle] = useState("")
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const [report, setReport] = useState<Report | null>(null)

  useEffect(() => {
    async function load() {
      try {
        const [r, l] = await Promise.all([
          api.get<Recommendation[]>("/market/recommendations"),
          api.get("/loans/"),
        ])
        setRecs(r.data)
        setLoans(l.data)
        const initial = (requestedRec && r.data.find((x) => x.id === requestedRec)) || r.data[0]
        if (initial) {
          setRecId(initial.id)
          setTitle(`${initial.business_name} — Feasibility Report`)
        }
        if (l.data[0]) setLoanId(l.data[0].id)
      } catch (err) {
        toast.error(apiError(err))
      } finally {
        setLoading(false)
      }
    }
    void load()
  }, [requestedRec])

  const rec = recs.find((r) => r.id === recId) ?? recs[0]
  const loan = loans.find((l) => l.id === loanId) ?? loans[0]

  async function generate() {
    if (!rec) {
      toast.error("Select a recommended business first")
      return
    }
    setSaving(true)
    try {
      const lang = localStorage.getItem("gramsetu_lang") || user?.language || "en"
      const { data } = await api.post<Report>("/reports/", {
        title: title || `${rec.business_name} — ${lang==="kn"?"ಸಾಧ್ಯತೆ ವರದಿ":lang==="hi"?"व्यवहार्यता रिपोर्ट":"Feasibility Report"}`,
        recommendation_id: rec.id,
        loan_id: loan?.id,
        business_name: rec.business_name,
        location_label: [user?.profile?.village, user?.profile?.district].filter(Boolean).join(", "),
        language: lang,
      })
      setReport(data)
      toast.success("Feasibility report generated and saved")
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setSaving(false)
    }
  }

  async function download() {
    if (!report) return
    setDownloading(true)
    try {
      const res = await api.get(`/reports/${report.id}/pdf`, { responseType: "blob" })
      const url = URL.createObjectURL(new Blob([res.data], { type: "application/pdf" }))
      const a = document.createElement("a")
      a.href = url
      a.download = `gram-setu-${report.business_name.replace(/\s+/g, "-").toLowerCase()}.pdf`
      a.click()
      URL.revokeObjectURL(url)
      toast.success("PDF downloaded")
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setDownloading(false)
    }
  }

  if (loading) {
    return <div className="grid h-[60vh] place-items-center"><Loader2 className="size-6 animate-spin text-forest-500" /></div>
  }

  return (
    <div className="space-y-6">
      <PageHeader
        icon={FileCheck2}
        eyebrow="Report generator"
        title="Business Feasibility Analysis"
        description="Assemble a complete, downloadable feasibility report from your recommendation, market data and loan calculation."
        actions={report && (
          <>
            <button onClick={() => window.print()} className="btn-secondary"><Printer className="size-4" /> Print</button>
            <button onClick={download} disabled={downloading} className="btn-primary">{downloading ? <Loader2 className="size-4 animate-spin" /> : <Download className="size-4" />} Download PDF</button>
          </>
        )}
      />

      {!rec ? (
        <EmptyState
          icon={FileText}
          title="No recommendation to report on"
          description="Generate business recommendations from a market analysis, then come back to build your feasibility report."
          action={<Link to="/dashboard/opportunities" className="btn-primary">Find opportunities</Link>}
        />
      ) : (
        <div className="grid gap-5 lg:grid-cols-[1fr_340px]">
          <div className="space-y-5">
            <div className="card-surface">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <p className="section-label">Recommended business</p>
                  <h2 className="mt-1 font-display text-xl font-extrabold text-ink">{rec.business_name}</h2>
                  <p className="text-sm text-muted">{titleCase(rec.category_slug)} · {user?.profile?.village || "Village"}, {user?.profile?.district || "District"}</p>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    <ConfidenceBadge demo={rec.is_demo} confidence={rec.payload.confidence} />
                    <span className="rounded-full bg-forest-50 px-2 py-0.5 text-[13px] font-bold text-forest-600">{titleCase(rec.demand_level)} demand</span>
                    <span className="rounded-full bg-gold-soft/15 px-2 py-0.5 text-[13px] font-bold text-[#8A5A12]">{titleCase(rec.competition_level)} competition</span>
                  </div>
                </div>
                <ScoreRing score={rec.opportunity_score} size={72} />
              </div>

              <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
                {[
                  { k: "Investment", v: inr(rec.estimated_investment) },
                  { k: "Monthly profit", v: inr(rec.monthly_profit) },
                  { k: "Break-even", v: rec.break_even_months ? `${rec.break_even_months} mo` : "—" },
                  { k: "Customers", v: num(rec.potential_customers) },
                ].map((x) => (
                  <div key={x.k} className="rounded-xl bg-canvas p-2.5">
                    <p className="text-[12px] font-semibold uppercase text-muted">{x.k}</p>
                    <p className="mt-0.5 text-sm font-extrabold text-ink">{x.v}</p>
                  </div>
                ))}
              </div>
              <p className="mt-3 rounded-xl bg-forest-50/70 p-3 text-xs leading-relaxed text-forest-800">
                <Sparkles className="mr-1 inline size-3.5" /> {rec.reasoning}
              </p>
            </div>

            <div className="card-surface">
              <h3 className="font-display text-lg font-semibold text-heading">SWOT analysis</h3>
              {rec.payload.swot ? (
                <div className="mt-3 grid gap-2 sm:grid-cols-2">
                  {[
                    { key: "strengths" as const, label: "Strengths", tone: "bg-forest-50 text-forest-700" },
                    { key: "weaknesses" as const, label: "Weaknesses", tone: "bg-gold-soft/15 text-[#8A5A12]" },
                    { key: "opportunities" as const, label: "Opportunities", tone: "bg-sky-50 text-sky-700" },
                    { key: "threats" as const, label: "Threats", tone: "bg-red-50 text-[#C0392B]" },
                  ].map((s) => (
                    <div key={s.key} className={`rounded-xl p-3 ${s.tone}`}>
                      <p className="text-[13px] font-bold uppercase tracking-wide">{s.label}</p>
                      <ul className="mt-1 space-y-0.5 text-[13px]">
                        {(rec.payload.swot?.[s.key] ?? []).map((item) => <li key={item}>• {item}</li>)}
                      </ul>
                    </div>
                  ))}
                </div>
              ) : <p className="mt-2 text-sm text-muted">SWOT not available for this recommendation.</p>}
            </div>

            <div className="card-surface">
              <h3 className="font-display text-lg font-semibold text-heading">Financing & loan eligibility</h3>
              {loan ? (
                <>
                  <div className="mt-3 grid gap-2 sm:grid-cols-3">
                    {[
                      { k: "Project cost", v: inr(loan.project_cost) },
                      { k: "Eligible loan", v: inr(loan.eligible_loan) },
                      { k: "Beneficiary share", v: inr(loan.beneficiary_contribution) },
                      { k: "Scheme", v: loan.scheme ?? "—" },
                      { k: "Interest", v: `${loan.interest_rate}% p.a.` },
                      { k: "Tenure / moratorium", v: `${loan.tenure_years} yr / ${loan.moratorium_months} mo` },
                    ].map((x) => (
                      <div key={x.k} className="rounded-xl border border-[#EAF1EC] p-2.5">
                        <p className="text-[12px] font-semibold uppercase text-muted">{x.k}</p>
                        <p className="mt-0.5 text-sm font-bold text-ink">{x.v}</p>
                      </div>
                    ))}
                  </div>
                  {loan.warnings.map((w) => (
                    <p key={w} className="mt-2 flex items-start gap-1.5 rounded-lg bg-gold-soft/10 p-2 text-[13px] text-[#8A5A12]"><AlertTriangle className="mt-0.5 size-3.5 shrink-0" /> {w}</p>
                  ))}
                </>
              ) : (
                <p className="mt-2 text-sm text-muted">No loan calculation linked. <Link to="/dashboard/calculator" className="font-bold text-forest-600 hover:underline">Calculate now</Link></p>
              )}
            </div>

            {report && (
              <div className="rounded-2xl border border-forest-200 bg-forest-50/60 p-4">
                <div className="flex items-center gap-2 text-sm font-bold text-forest-700"><CheckCircle2 className="size-4" /> Report saved successfully</div>
                <p className="mt-1 text-[13px] text-muted">{report.title} · generated {new Date(report.created_at).toLocaleString("en-IN")}</p>
                <div className="mt-3 flex flex-wrap gap-2">
                  <button onClick={download} className="btn-primary py-2 text-xs"><Download className="size-3.5" /> Download PDF</button>
                  <button onClick={() => navigate(`/dashboard/reports/${report.id}`)} className="btn-secondary py-2 text-xs">Open report</button>
                  <button onClick={() => navigate("/dashboard/feasibility")} className="btn-secondary py-2 text-xs">New report</button>
                </div>
              </div>
            )}
          </div>

          <div className="space-y-4">
            <div className="card-surface">
              <h3 className="font-display text-lg font-semibold text-heading">Report settings</h3>
              <div className="mt-3 space-y-3">
                <div>
                  <label className="field-label">Report title</label>
                  <input value={title} onChange={(e) => setTitle(e.target.value)} className="field-input" placeholder="My feasibility report" />
                </div>
                <div>
                  <label className="field-label">Business recommendation</label>
                  <select value={recId} onChange={(e) => { setRecId(e.target.value); const r = recs.find((x) => x.id === e.target.value); if (r) setTitle(`${r.business_name} — Feasibility Report`) }} className="field-input">
                    {recs.map((r) => <option key={r.id} value={r.id}>{r.business_name}</option>)}
                  </select>
                </div>
                <div>
                  <label className="field-label">Loan calculation</label>
                  <select value={loanId} onChange={(e) => setLoanId(e.target.value)} className="field-input">
                    <option value="">No loan linked</option>
                    {loans.map((l) => <option key={l.id} value={l.id}>{inr(l.project_cost, true)} project · {inr(l.eligible_loan, true)} loan</option>)}
                  </select>
                </div>
                <button onClick={generate} disabled={saving} className="btn-primary h-11 w-full">
                  {saving ? <Loader2 className="size-4 animate-spin" /> : <Save className="size-4" />} Generate & save report
                </button>
              </div>
            </div>

            <div className="card-surface">
              <h3 className="font-display text-[17px] font-semibold text-heading">The report includes</h3>
              <ul className="mt-2 space-y-1.5 text-[13px] text-muted">
                {["Entrepreneur & location profile", "Market, population & competitor analysis", "Market gaps, SWOT & pricing", "Investment, loan & eligibility", "Operational expenses & projections", "Break-even, risks & repayment schedule", "Final recommendations & data sources"].map((x) => (
                  <li key={x} className="flex items-start gap-1.5"><CheckCircle2 className="mt-0.5 size-3 shrink-0 text-emerald-brand" /> {x}</li>
                ))}
              </ul>
            </div>

            <div className="rounded-xl border border-gold-soft/30 bg-gold-soft/10 p-3 text-[13px] text-[#8A5A12]">
              <AlertTriangle className="mr-1 inline size-3.5" /> Reports clearly state that AI recommendations are advisory and not official loan approvals.
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

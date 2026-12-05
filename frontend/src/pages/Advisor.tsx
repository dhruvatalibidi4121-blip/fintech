import { useEffect, useMemo, useState } from "react"
import { useNavigate } from "react-router-dom"
import {
  ArrowRight,
  Bot,
  Briefcase,
  CheckCircle2,
  FileText,
  Lightbulb,
  Loader2,
  MapPin,
  ShieldAlert,
  Sparkles,
  TrendingUp,
  Wallet,
} from "lucide-react"
import toast from "react-hot-toast"
import { api, apiError } from "@/lib/api"
import type { Recommendation } from "@/lib/types"
import { inr } from "@/lib/utils"
import { EmptyState, LevelBadge, PageHeader, ScoreRing } from "@/components/shared"

interface Dashboard {
  user: { name: string; location: string }
  stats: { available_margin_capital: number; potential_loan_eligibility: number; estimated_project_cost: number }
  recommendations: { id: string; business_name: string }[]
}

const SWOT_META = [
  { key: "strengths", label: "Strengths", tone: "border-forest-200 bg-forest-50/60 text-forest-700" },
  { key: "weaknesses", label: "Weaknesses", tone: "border-red-100 bg-red-50 text-[#C0392B]" },
  { key: "opportunities", label: "Opportunities", tone: "border-sky-100 bg-sky-50 text-sky-700" },
  { key: "threats", label: "Threats", tone: "border-gold-soft/30 bg-gold-soft/10 text-[#8A5A12]" },
] as const

export default function Advisor() {
  const navigate = useNavigate()
  const [recs, setRecs] = useState<Recommendation[]>([])
  const [dashboard, setDashboard] = useState<Dashboard | null>(null)
  const [selectedId, setSelectedId] = useState("")
  const [loading, setLoading] = useState(true)
  const [creating, setCreating] = useState(false)

  useEffect(() => {
    Promise.all([
      api.get<Recommendation[]>("/market/recommendations"),
      api.get<Dashboard>("/dashboard/entrepreneur"),
    ])
      .then(([r, d]) => {
        setRecs(r.data)
        setDashboard(d.data)
        setSelectedId(r.data[0]?.id ?? "")
      })
      .catch((err) => toast.error(apiError(err)))
      .finally(() => setLoading(false))
  }, [])

  const rec = useMemo(() => recs.find((r) => r.id === selectedId) ?? recs[0], [recs, selectedId])
  const swot = rec?.payload?.swot
  const pricing = rec?.payload?.pricing as Record<string, unknown> | undefined

  async function createReport() {
    if (!rec) return
    setCreating(true)
    try {
      const { data } = await api.post("/reports/", {
        title: `${rec.business_name} — Feasibility & Business Plan`,
        recommendation_id: rec.id,
        business_name: rec.business_name,
      })
      toast.success("Feasibility report created")
      navigate(`/dashboard/reports/${data.id}`)
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setCreating(false)
    }
  }

  if (loading) return <div className="card-surface h-64 animate-pulse" />

  if (!recs.length) {
    return (
      <div className="space-y-6">
        <PageHeader icon={Bot} eyebrow="Strategic advisory" title="AI Business Advisor" description="A guided view of your best-fit business with reasoning, SWOT, costs and next actions." />
        <EmptyState
          icon={Sparkles}
          title="No recommendations yet"
          description="Run a market analysis first so the advisor can evaluate business opportunities for your location and capital."
          action={<button onClick={() => navigate("/dashboard/market")} className="btn-primary">Run market analysis <ArrowRight className="size-4" /></button>}
        />
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        icon={Bot}
        eyebrow="Strategic advisory"
        title="AI Business Advisor"
        description="A structured, explainable view of your best-fit business — with costs, SWOT, pricing and a path to a feasibility report."
        actions={
          <button onClick={createReport} disabled={creating} className="btn-primary">
            {creating ? <Loader2 className="size-4 animate-spin" /> : <FileText className="size-4" />} Create feasibility report
          </button>
        }
      />

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="card-surface flex items-center gap-3">
          <span className="grid size-10 place-items-center rounded-xl bg-forest-50 text-forest-600"><Wallet className="size-5" /></span>
          <div><p className="text-[13px] font-semibold uppercase text-muted">Your margin capital</p><p className="font-display text-xl font-semibold text-heading">{inr(dashboard?.stats.available_margin_capital ?? 0)}</p></div>
        </div>
        <div className="card-surface flex items-center gap-3">
          <span className="grid size-10 place-items-center rounded-xl bg-emerald-brand/10 text-emerald-brand"><TrendingUp className="size-5" /></span>
          <div><p className="text-[13px] font-semibold uppercase text-muted">Project cost supported</p><p className="font-display text-xl font-semibold text-heading">{inr(dashboard?.stats.estimated_project_cost ?? 0)}</p></div>
        </div>
        <div className="card-surface flex items-center gap-3">
          <span className="grid size-10 place-items-center rounded-xl bg-gold-soft/15 text-[#8A5A12]"><MapPin className="size-5" /></span>
          <div><p className="text-[13px] font-semibold uppercase text-muted">Advisory location</p><p className="truncate font-display text-[17px] font-semibold text-heading">{dashboard?.user.location || "Not set"}</p></div>
        </div>
      </div>

      <div className="card-surface">
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
          <div>
            <p className="section-label">Recommended business</p>
            <h2 className="font-display text-xl font-extrabold text-ink">{rec.business_name}</h2>
            <div className="mt-1 flex flex-wrap items-center gap-2 text-[13px]">
              <LevelBadge level={rec.demand_level} /> demand
              <LevelBadge level={rec.competition_level} /> competition
              <span className="rounded-full bg-canvas px-2 py-0.5 font-semibold capitalize text-muted">{rec.category_slug.replace(/_/g, " ")}</span>
            </div>
          </div>
          <div className="flex items-center gap-3">
            {recs.length > 1 && (
              <select value={selectedId} onChange={(e) => setSelectedId(e.target.value)} className="field-input h-9 w-auto text-xs">
                {recs.map((r) => <option key={r.id} value={r.id}>{r.business_name}</option>)}
              </select>
            )}
            <div className="text-center">
              <ScoreRing score={rec.opportunity_score} size={64} />
              <p className="mt-0.5 text-[12px] font-semibold uppercase text-muted">Opportunity</p>
            </div>
          </div>
        </div>

        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { k: "Investment", v: inr(rec.estimated_investment, true) },
            { k: "Monthly profit", v: inr(rec.monthly_profit, true) },
            { k: "Monthly revenue", v: inr(rec.monthly_revenue, true) },
            { k: "Break-even", v: `${Math.round(rec.break_even_months)} months` },
          ].map((x) => (
            <div key={x.k} className="rounded-xl bg-canvas p-3">
              <p className="text-[12px] font-semibold uppercase text-muted">{x.k}</p>
              <p className="mt-0.5 font-display text-lg font-semibold text-heading">{x.v}</p>
            </div>
          ))}
        </div>

        <div className="mt-4 rounded-xl border border-forest-100 bg-forest-50/40 p-3">
          <p className="flex items-center gap-1.5 text-xs font-bold text-forest-700"><Lightbulb className="size-4" /> Why the advisor recommends this</p>
          <p className="mt-1 text-[13px] leading-relaxed text-muted">{rec.reasoning}</p>
          {rec.payload?.confidence && <p className="mt-1 text-[12px] font-semibold uppercase text-muted">Confidence · {rec.payload.confidence} {rec.is_demo && "· demonstration data"}</p>}
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <div className="card-surface">
          <h3 className="flex items-center gap-1.5 font-display text-[17px] font-semibold text-heading"><Briefcase className="size-4 text-forest-500" /> SWOT analysis</h3>
          {swot ? (
            <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
              {SWOT_META.map((m) => (
                <div key={m.key} className={`rounded-xl border p-3 ${m.tone}`}>
                  <p className="text-[13px] font-extrabold uppercase">{m.label}</p>
                  <ul className="mt-1 space-y-1">
                    {(swot[m.key] ?? []).slice(0, 4).map((x, i) => <li key={i} className="text-[13px] leading-snug text-body">• {x}</li>)}
                    {(!swot[m.key] || swot[m.key].length === 0) && <li className="text-[13px] text-muted">None noted</li>}
                  </ul>
                </div>
              ))}
            </div>
          ) : (
            <p className="mt-2 text-[13px] text-muted">SWOT details will appear when available for this recommendation.</p>
          )}
        </div>

        <div className="space-y-5">
          <div className="card-surface">
            <h3 className="flex items-center gap-1.5 font-display text-[17px] font-semibold text-heading"><ShieldAlert className="size-4 text-forest-500" /> Key risks</h3>
            <ul className="mt-2 space-y-1.5">
              {(rec.risks ?? []).map((r) => <li key={r} className="flex items-start gap-1.5 text-[13px] text-muted"><span className="mt-1 size-1.5 shrink-0 rounded-full bg-[#C0392B]" /> {r}</li>)}
            </ul>
          </div>
          <div className="card-surface">
            <h3 className="flex items-center gap-1.5 font-display text-[17px] font-semibold text-heading"><CheckCircle2 className="size-4 text-forest-500" /> Resources & support</h3>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {(rec.resources ?? []).map((r) => <span key={r} className="rounded-full bg-canvas px-2.5 py-1 text-[13px] font-semibold text-muted">{r}</span>)}
            </div>
          </div>
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <div className="card-surface">
          <h3 className="font-display text-[17px] font-semibold text-heading">Pricing guidance</h3>
          {pricing && Object.keys(pricing).length > 0 ? (
            <div className="mt-2 space-y-1">
              {Object.entries(pricing).slice(0, 6).map(([k, v]) => (
                <div key={k} className="flex items-center justify-between border-b border-[#F1F6F2] py-1.5 text-[13px] last:border-0">
                  <span className="capitalize text-muted">{k.replace(/_/g, " ")}</span>
                  <span className="font-semibold text-ink">{typeof v === "number" ? inr(v) : String(v)}</span>
                </div>
              ))}
            </div>
          ) : (
            <p className="mt-2 text-[13px] text-muted">Pricing guidance is generated during a fuller feasibility analysis.</p>
          )}
        </div>

        <div className="card-surface">
          <h3 className="font-display text-[17px] font-semibold text-heading">Recommended next actions</h3>
          <ol className="mt-2 space-y-2">
            {[
              "Confirm local demand and competitor activity with a field visit.",
              "Validate costs and pricing with 2–3 local suppliers.",
              "Review the applicable scheme and your beneficiary contribution.",
              "Generate the feasibility report and share it with your institution.",
            ].map((step, i) => (
              <li key={step} className="flex items-start gap-2 text-[13px] text-muted">
                <span className="grid size-5 shrink-0 place-items-center rounded-full bg-forest-50 text-[12px] font-extrabold text-forest-600">{i + 1}</span>
                {step}
              </li>
            ))}
          </ol>
          <div className="mt-3 flex gap-2">
            <button onClick={() => navigate("/dashboard/assistant")} className="btn-secondary flex-1 justify-center"><Sparkles className="size-4" /> Ask a question</button>
            <button onClick={() => navigate("/dashboard/calculator")} className="btn-secondary flex-1 justify-center"><Wallet className="size-4" /> Model the loan</button>
          </div>
        </div>
      </div>

      <div className="flex items-start gap-2 rounded-xl border border-gold-soft/30 bg-gold-soft/10 p-3 text-[13px] text-[#8A5A12]">
        <ShieldAlert className="mt-0.5 size-4 shrink-0" />
        <span>Advisory output is informational and may use demonstration data. It is not an official loan approval or a guarantee of profitability.</span>
      </div>
    </div>
  )
}

import { useEffect, useMemo, useState } from "react"
import { Link, useNavigate } from "react-router-dom"
import {
  ArrowRight,
  Check,
  CircleDollarSign,
  FileText,
  Info,
  Loader2,
  Scale,
  Sparkles,
  Target,
  TrendingUp,
  X,
} from "lucide-react"
import toast from "react-hot-toast"
import { api, apiError } from "@/lib/api"
import { useAuth } from "@/contexts/AuthContext"
import { useI18n } from "@/lib/i18n"
import type { Category, Recommendation } from "@/lib/types"
import { inr, num, titleCase } from "@/lib/utils"
import { ConfidenceBadge, EmptyState, LevelBadge, PageHeader, ScoreRing } from "@/components/shared"
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog"

const SWOT_LABELS: { key: "strengths" | "weaknesses" | "opportunities" | "threats"; label: string; tone: string }[] = [
  { key: "strengths", label: "Strengths", tone: "bg-forest-50 text-forest-700" },
  { key: "weaknesses", label: "Weaknesses", tone: "bg-gold-soft/15 text-[#8A5A12]" },
  { key: "opportunities", label: "Opportunities", tone: "bg-sky-50 text-sky-700" },
  { key: "threats", label: "Threats", tone: "bg-red-50 text-[#C0392B]" },
]

export default function Opportunities() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const { lang } = useI18n()
  const [recs, setRecs] = useState<Recommendation[]>([])
  const [categories, setCategories] = useState<Category[]>([])
  const [loading, setLoading] = useState(true)
  const [generating, setGenerating] = useState(false)
  const [category, setCategory] = useState(user?.profile?.preferred_category || "")
  const [capital, setCapital] = useState(user?.profile?.available_capital || 100000)
  const [selected, setSelected] = useState<Recommendation | null>(null)
  const [compare, setCompare] = useState<string[]>([])
  const [showCompare, setShowCompare] = useState(false)
  const [hasAnalysis, setHasAnalysis] = useState(true)
  const [buildingReport, setBuildingReport] = useState<string | null>(null)

  const load = async () => {
    try {
      const [r, c, a] = await Promise.all([
        api.get<Recommendation[]>("/market/recommendations"),
        api.get<Category[]>("/catalog/categories"),
        api.get("/market/analyses"),
      ])
      setRecs(r.data)
      setCategories(c.data)
      setHasAnalysis(a.data.length > 0)
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { void load() }, [])

  async function generate() {
    setGenerating(true)
    try {
      const { data } = await api.post<Recommendation[]>("/market/recommendations", {
        available_capital: capital,
        category: category || null,
        limit: 5,
      })
      setRecs(data)
      setHasAnalysis(true)
      toast.success("Fresh recommendations generated")
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setGenerating(false)
    }
  }

  const compared = useMemo(() => recs.filter((r) => compare.includes(r.id)), [recs, compare])

  function toggleCompare(id: string) {
    setCompare((c) => (c.includes(id) ? c.filter((x) => x !== id) : c.length >= 3 ? c : [...c, id]))
  }

  async function buildReport(primary: Recommendation, comparisonIds: string[] = []) {
    setBuildingReport(primary.id)
    const unique = Array.from(new Set([primary.id, ...comparisonIds]))
    const comparison = recs.filter((r) => unique.includes(r.id))
    try {
      const { data } = await api.post("/reports/", {
        title: comparison.length > 1 ? (lang==="kn"?"ವ್ಯಾಪಾರ ಹೋಲಿಕೆ ಸಾಧ್ಯತೆ ವರದಿ":lang==="hi"?"व्यवसाय तुलना व्यवहार्यता रिपोर्ट":"Business Comparison Feasibility Report") : `${primary.business_name} — ${lang==="kn"?"ಸಾಧ್ಯತೆ ವರದಿ":lang==="hi"?"व्यवहार्यता रिपोर्ट":"Feasibility Report"}`,
        recommendation_id: primary.id,
        comparison_recommendation_ids: unique,
        business_name: primary.business_name,
        location_label: [user?.profile?.village, user?.profile?.district].filter(Boolean).join(", "),
        language: lang,
      })
      toast.success(comparison.length > 1 ? "Comparison report generated" : "Report generated")
      setShowCompare(false)
      setSelected(null)
      navigate(`/dashboard/reports/${data.id}`)
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setBuildingReport(null)
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        icon={Target}
        eyebrow="AI recommendation engine"
        title="Business Opportunity Recommendations"
        description="Five scored opportunities with demand, competition, investment, profit, break-even and explainable reasoning."
        actions={recs.length > 0 ? <button onClick={() => setShowCompare(true)} disabled={compare.length < 2} className="btn-secondary"><Scale className="size-4" /> Compare ({compare.length})</button> : undefined}
      />

      {!hasAnalysis && (
        <div className="rounded-2xl border border-gold-soft/30 bg-gold-soft/10 p-4 text-sm text-[#8A5A12]">
          <Info className="mr-1.5 inline size-4" /> Run a <Link to="/dashboard/market" className="font-bold underline">village market analysis</Link> first — recommendations are derived from your local catchment.
        </div>
      )}

      <div className="card-surface flex flex-col gap-3 sm:flex-row sm:items-end">
        <div className="flex-1">
          <label className="field-label">Available margin capital (₹)</label>
          <input type="number" min={0} value={capital} onChange={(e) => setCapital(Number(e.target.value))} className="field-input" />
        </div>
        <div className="flex-1">
          <label className="field-label">Preference</label>
          <select value={category} onChange={(e) => setCategory(e.target.value)} className="field-input">
            <option value="">Balanced (all categories)</option>
            {categories.map((c) => <option key={c.slug} value={c.slug}>{c.name}</option>)}
          </select>
        </div>
        <button onClick={generate} disabled={generating || !hasAnalysis} className="btn-primary h-[42px] shrink-0">
          {generating ? <Loader2 className="size-4 animate-spin" /> : <Sparkles className="size-4" />} Generate recommendations
        </button>
      </div>

      {loading ? (
        <div className="grid gap-4 md:grid-cols-2">
          {[1, 2, 3, 4].map((i) => <div key={i} className="card-surface h-52 animate-pulse" />)}
        </div>
      ) : recs.length === 0 ? (
        <EmptyState
          icon={Target}
          title="No recommendations yet"
          description={hasAnalysis ? "Generate recommendations from your latest market analysis." : "Analyse your village first, then generate ranked business opportunities."}
          action={hasAnalysis ? <button onClick={generate} className="btn-primary">Generate recommendations</button> : <Link to="/dashboard/market" className="btn-primary">Analyse my village</Link>}
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {recs.map((r, i) => {
            const isCompared = compare.includes(r.id)
            return (
              <div key={r.id} className="card-surface animate-fade-up" style={{ animationDelay: `${i * 50}ms` }}>
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-start gap-3">
                    <span className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-xl bg-forest-500 font-display text-sm font-extrabold text-white">{i + 1}</span>
                    <div>
                      <h3 className="font-display text-lg font-semibold leading-tight text-heading">{r.business_name}</h3>
                      <p className="mt-0.5 text-[13px] text-muted">{titleCase(r.category_slug)}</p>
                    </div>
                  </div>
                  <ScoreRing score={r.opportunity_score} />
                </div>

                <div className="mt-3 grid grid-cols-3 gap-2">
                  <div className="rounded-xl bg-canvas p-2.5">
                    <p className="text-[12px] font-semibold uppercase text-muted">Investment</p>
                    <p className="mt-0.5 text-sm font-extrabold text-ink">{inr(r.estimated_investment, true)}</p>
                  </div>
                  <div className="rounded-xl bg-canvas p-2.5">
                    <p className="text-[12px] font-semibold uppercase text-muted">Profit / mo</p>
                    <p className="mt-0.5 text-sm font-extrabold text-forest-600">{inr(r.monthly_profit, true)}</p>
                  </div>
                  <div className="rounded-xl bg-canvas p-2.5">
                    <p className="text-[12px] font-semibold uppercase text-muted">Break-even</p>
                    <p className="mt-0.5 text-sm font-extrabold text-ink">{r.break_even_months ? `${r.break_even_months} mo` : "—"}</p>
                  </div>
                </div>

                <div className="mt-3 flex flex-wrap items-center gap-1.5">
                  <LevelBadge level={r.demand_level} />
                  <span className="text-[13px] text-muted">demand</span>
                  <LevelBadge level={r.competition_level} />
                  <span className="text-[13px] text-muted">competition</span>
                  <ConfidenceBadge demo={r.is_demo} confidence={r.payload.confidence} />
                </div>

                <p className="mt-3 line-clamp-2 text-[13px] leading-relaxed text-muted">{r.reasoning}</p>

                <div className="mt-4 flex items-center gap-2">
                  <button onClick={() => setSelected(r)} className="btn-primary flex-1 py-2 text-xs">View reasoning</button>
                  <button onClick={() => toggleCompare(r.id)} className={isCompared ? "btn-secondary border-forest-400 bg-forest-50 py-2 text-xs" : "btn-secondary py-2 text-xs"}>
                    {isCompared ? <Check className="size-3.5" /> : <Scale className="size-3.5" />} {isCompared ? "Added" : "Compare"}
                  </button>
                </div>
              </div>
            )
          })}
        </div>
      )}

      <Dialog open={!!selected} onOpenChange={(o) => !o && setSelected(null)}>
        <DialogContent className="max-h-[90vh] max-w-3xl overflow-y-auto">
          {selected && (
            <>
              <DialogHeader>
                <DialogTitle className="flex items-center justify-between gap-3">
                  <span>{selected.business_name}</span>
                  <ScoreRing score={selected.opportunity_score} size={52} />
                </DialogTitle>
              </DialogHeader>
              <div className="space-y-4">
                <p className="rounded-xl bg-forest-50/70 p-3 text-xs leading-relaxed text-forest-800">
                  <Sparkles className="mr-1 inline size-3.5" /> {selected.reasoning}
                </p>

                <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                  {[
                    { k: "Investment", v: inr(selected.estimated_investment) },
                    { k: "Monthly revenue", v: inr(selected.monthly_revenue) },
                    { k: "Monthly profit", v: inr(selected.monthly_profit) },
                    { k: "Customers", v: num(selected.potential_customers) },
                  ].map((x) => (
                    <div key={x.k} className="rounded-xl border border-[#EAF1EC] p-2.5">
                      <p className="text-[12px] font-semibold uppercase text-muted">{x.k}</p>
                      <p className="mt-0.5 text-sm font-extrabold text-ink">{x.v}</p>
                    </div>
                  ))}
                </div>

                <div className="grid gap-3 sm:grid-cols-2">
                  <div className="rounded-xl border border-[#EAF1EC] p-3">
                    <h4 className="mb-2 text-xs font-bold text-ink">Score breakdown</h4>
                    {[
                      { k: "Demand", v: selected.payload.demand_score },
                      { k: "Competition", v: selected.payload.competition_score },
                      { k: "Capital fit", v: selected.payload.capital_fit },
                    ].map((s) => (
                      <div key={s.k} className="mb-2">
                        <div className="flex justify-between text-[13px]"><span className="text-muted">{s.k}</span><span className="font-bold text-ink">{s.v ?? "—"}</span></div>
                        <div className="mt-0.5 h-1.5 rounded-full bg-[#EAF1EC]"><div className="h-1.5 rounded-full bg-forest-400" style={{ width: `${Math.min(100, Number(s.v) || 0)}%` }} /></div>
                      </div>
                    ))}
                  </div>
                  <div className="rounded-xl border border-[#EAF1EC] p-3">
                    <h4 className="mb-2 text-xs font-bold text-ink">Resources required</h4>
                    <ul className="space-y-1 text-[13px] text-muted">
                      {(selected.resources ?? []).map((r) => <li key={r} className="flex items-start gap-1.5"><Check className="mt-0.5 size-3 shrink-0 text-emerald-brand" /> {r}</li>)}
                    </ul>
                  </div>
                </div>

                {selected.payload.swot && (
                  <div>
                    <h4 className="mb-2 text-xs font-bold text-ink">SWOT analysis</h4>
                    <div className="grid gap-2 sm:grid-cols-2">
                      {SWOT_LABELS.map((s) => (
                        <div key={s.key} className={`rounded-xl p-3 ${s.tone}`}>
                          <p className="text-[13px] font-bold uppercase tracking-wide">{s.label}</p>
                          <ul className="mt-1 space-y-0.5 text-[13px]">
                            {(selected.payload.swot?.[s.key] ?? []).map((item) => <li key={item}>• {item}</li>)}
                          </ul>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                <div className="rounded-xl border border-[#EAF1EC] p-3">
                  <h4 className="mb-2 text-xs font-bold text-ink">Pricing intelligence</h4>
                  {selected.payload.pricing ? (
                    <div className="grid grid-cols-2 gap-2 text-[13px] sm:grid-cols-4">
                      <div><span className="text-muted">Suggested price</span><p className="font-bold text-ink">{inr(Number(selected.payload.pricing.suggested_selling_price))}</p></div>
                      <div><span className="text-muted">Unit cost</span><p className="font-bold text-ink">{inr(Number(selected.payload.pricing.estimated_unit_cost))}</p></div>
                      <div><span className="text-muted">Gross margin</span><p className="font-bold text-ink">{String(selected.payload.pricing.gross_margin_pct)}%</p></div>
                      <div><span className="text-muted">Competitor range</span><p className="font-bold text-ink">{String(selected.payload.pricing.competitor_price_range)}</p></div>
                    </div>
                  ) : <p className="text-[13px] text-muted">Not available</p>}
                  <p className="mt-2 text-[12px] text-muted">Pricing is an AI-generated suggestion, distinct from verified market prices.</p>
                </div>

                <div className="rounded-xl border border-[#EAF1EC] p-3">
                  <h4 className="mb-2 text-xs font-bold text-ink">Risks</h4>
                  <div className="flex flex-wrap gap-1.5">
                    {(selected.risks ?? []).map((r) => <span key={r} className="rounded-lg bg-red-50 px-2 py-1 text-[13px] font-medium text-[#C0392B]">{r}</span>)}
                  </div>
                </div>

                <div className="flex flex-col gap-2 sm:flex-row">
                  <button onClick={() => void buildReport(selected)} disabled={buildingReport === selected.id} className="btn-primary flex-1 justify-center">{buildingReport === selected.id ? <Loader2 className="size-4 animate-spin" /> : <FileText className="size-4" />} {buildingReport === selected.id ? "Building report..." : "Generate feasibility report"}</button>
                  <Link to="/dashboard/calculator" className="btn-secondary flex-1 justify-center"><CircleDollarSign className="size-4" /> Calculate financing</Link>
                </div>
                <p className="text-center text-[12px] text-muted">Estimates are derived from demonstration baselines scaled by your local demand index. Not a guarantee or loan approval.</p>
              </div>
            </>
          )}
        </DialogContent>
      </Dialog>

      <Dialog open={showCompare} onOpenChange={setShowCompare}>
        <DialogContent className="max-h-[90vh] max-w-4xl overflow-y-auto">
          <DialogHeader><DialogTitle>Compare opportunities</DialogTitle></DialogHeader>
          {compared.length === 0 ? (
            <p className="py-6 text-center text-sm text-muted">Select at least two opportunities to compare.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-[#EAF1EC] text-[13px] text-muted">
                    <th className="py-2 pr-3 font-semibold">Metric</th>
                    {compared.map((r) => <th key={r.id} className="px-3 py-2 font-semibold text-ink">{r.business_name}</th>)}
                  </tr>
                </thead>
                <tbody className="text-xs">
                  {[
                    { k: "Opportunity score", f: (r: Recommendation) => `${r.opportunity_score}/100` },
                    { k: "Investment", f: (r: Recommendation) => inr(r.estimated_investment) },
                    { k: "Monthly revenue", f: (r: Recommendation) => inr(r.monthly_revenue) },
                    { k: "Monthly profit", f: (r: Recommendation) => inr(r.monthly_profit) },
                    { k: "Break-even", f: (r: Recommendation) => `${r.break_even_months} mo` },
                    { k: "Demand", f: (r: Recommendation) => titleCase(r.demand_level) },
                    { k: "Competition", f: (r: Recommendation) => titleCase(r.competition_level) },
                    { k: "Customers", f: (r: Recommendation) => num(r.potential_customers) },
                  ].map((row) => (
                    <tr key={row.k} className="border-b border-[#F1F6F2]">
                      <td className="py-2 pr-3 font-semibold text-muted">{row.k}</td>
                      {compared.map((r) => <td key={r.id} className="px-3 py-2 text-ink">{row.f(r)}</td>)}
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className="mt-3 flex justify-end gap-2">
                <button onClick={() => setCompare([])} className="btn-secondary py-2 text-xs"><X className="size-3.5" /> Clear</button>
                <button onClick={() => { const target = compared[0]; if (target) void buildReport(target, compare) }} disabled={compared.length < 2 || !!buildingReport} className="btn-primary py-2 text-xs">{buildingReport ? <Loader2 className="size-3.5 animate-spin" /> : <FileText className="size-3.5" />} {buildingReport ? "Building..." : `Build comparison report (${compared.length})`} <ArrowRight className="size-3.5" /></button>
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>

      {recs.length > 0 && (
        <div className="flex items-center gap-2 rounded-xl border border-[#DCE6DF] bg-white p-3 text-[13px] text-muted">
          <TrendingUp className="size-4 shrink-0 text-forest-500" />
          Scores combine demand (35%), competition (30%), capital fit (25%) and preference. Everything is explainable and recalculated from your latest analysis.
        </div>
      )}
    </div>
  )
}

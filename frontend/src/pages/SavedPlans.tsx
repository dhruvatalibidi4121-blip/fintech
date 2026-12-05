import { useEffect, useMemo, useState } from "react"
import { useNavigate } from "react-router-dom"
import { ArrowRight, Bookmark, BookmarkCheck, FileText, Loader2, Store, TrendingUp } from "lucide-react"
import toast from "react-hot-toast"
import { api, apiError } from "@/lib/api"
import type { Recommendation } from "@/lib/types"
import { inr } from "@/lib/utils"
import { EmptyState, LevelBadge, PageHeader, ScoreRing } from "@/components/shared"

const KEY = "gramsetu_saved_plans"

function readSaved(): string[] {
  try {
    const raw = localStorage.getItem(KEY)
    const parsed = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? parsed.filter((x) => typeof x === "string") : []
  } catch {
    return []
  }
}

export default function SavedPlans() {
  const navigate = useNavigate()
  const [recs, setRecs] = useState<Recommendation[]>([])
  const [saved, setSaved] = useState<string[]>(readSaved)
  const [tab, setTab] = useState<"saved" | "all">("saved")
  const [loading, setLoading] = useState(true)
  const [creating, setCreating] = useState("")

  useEffect(() => {
    api.get<Recommendation[]>("/market/recommendations")
      .then((r) => setRecs(r.data))
      .catch((err) => toast.error(apiError(err)))
      .finally(() => setLoading(false))
  }, [])

  function toggle(id: string) {
    setSaved((prev) => {
      const next = prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
      localStorage.setItem(KEY, JSON.stringify(next))
      return next
    })
  }

  const savedRecs = useMemo(() => recs.filter((r) => saved.includes(r.id)), [recs, saved])
  const visible = tab === "saved" ? savedRecs : recs

  async function createReport(rec: Recommendation) {
    setCreating(rec.id)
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
      setCreating("")
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        icon={Store}
        eyebrow="Your shortlist"
        title="Saved Business Plans"
        description="Bookmark promising business ideas and come back to model the loan, build a report or ask the advisor."
        actions={<button onClick={() => navigate("/dashboard/opportunities")} className="btn-primary">Explore opportunities <ArrowRight className="size-4" /></button>}
      />

      <div className="flex items-center gap-1 rounded-xl border border-[#DCE6DF] bg-white p-1 sm:w-fit">
        {([["saved", `Saved (${savedRecs.length})`], ["all", `All recommendations (${recs.length})`]] as const).map(([key, label]) => (
          <button key={key} onClick={() => setTab(key)} className={`flex-1 rounded-lg px-3 py-1.5 text-xs font-bold transition sm:flex-none ${tab === key ? "bg-forest-500 text-white" : "text-muted hover:text-forest-600"}`}>{label}</button>
        ))}
      </div>

      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{[0, 1, 2].map((i) => <div key={i} className="card-surface h-52 animate-pulse" />)}</div>
      ) : visible.length === 0 ? (
        <EmptyState
          icon={Bookmark}
          title={tab === "saved" ? "No saved plans yet" : "No recommendations available"}
          description={tab === "saved" ? "Tap the bookmark icon on any recommendation to shortlist it here. You can also browse all recommendations." : "Run a market analysis to generate business recommendations for your location and capital."}
          action={
            tab === "saved"
              ? <button onClick={() => setTab("all")} className="btn-primary">Browse recommendations</button>
              : <button onClick={() => navigate("/dashboard/market")} className="btn-primary">Run market analysis</button>
          }
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {visible.map((r) => {
            const isSaved = saved.includes(r.id)
            return (
              <div key={r.id} className="card-surface flex flex-col">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="rounded-full bg-canvas px-2 py-0.5 text-[12px] font-bold uppercase capitalize text-muted">{r.category_slug.replace(/_/g, " ")}</span>
                    <h3 className="mt-1.5 font-display text-[17px] font-semibold text-heading">{r.business_name}</h3>
                  </div>
                  <button onClick={() => toggle(r.id)} title={isSaved ? "Remove bookmark" : "Bookmark plan"} className={`grid size-8 shrink-0 place-items-center rounded-lg border transition ${isSaved ? "border-forest-200 bg-forest-50 text-forest-600" : "border-[#DCE6DF] text-muted hover:text-forest-600"}`}>
                    {isSaved ? <BookmarkCheck className="size-4" /> : <Bookmark className="size-4" />}
                  </button>
                </div>

                <div className="mt-2 flex items-center gap-3">
                  <ScoreRing score={r.opportunity_score} size={52} />
                  <div className="space-y-1 text-[13px]">
                    <p className="flex items-center gap-1"><span className="text-muted">Demand</span> <LevelBadge level={r.demand_level} /></p>
                    <p className="flex items-center gap-1"><span className="text-muted">Competition</span> <LevelBadge level={r.competition_level} /></p>
                  </div>
                </div>

                <div className="mt-3 grid grid-cols-2 gap-2">
                  <div className="rounded-lg bg-canvas p-2"><p className="text-[12px] text-muted">Investment</p><p className="text-xs font-bold text-ink">{inr(r.estimated_investment, true)}</p></div>
                  <div className="rounded-lg bg-canvas p-2"><p className="text-[12px] text-muted">Monthly profit</p><p className="text-xs font-bold text-forest-600">{inr(r.monthly_profit, true)}</p></div>
                </div>
                <p className="mt-2 flex items-center gap-1 text-[13px] text-muted"><TrendingUp className="size-3.5 text-forest-500" /> Break-even in {Math.round(r.break_even_months)} months</p>

                <div className="mt-3 flex gap-2">
                  <button onClick={() => createReport(r)} disabled={creating === r.id} className="btn-secondary flex-1 justify-center !py-1.5 text-xs">
                    {creating === r.id ? <Loader2 className="size-3.5 animate-spin" /> : <FileText className="size-3.5" />} Create report
                  </button>
                  <button onClick={() => navigate("/dashboard/advisor")} className="btn-primary justify-center !py-1.5 text-xs">View plan</button>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

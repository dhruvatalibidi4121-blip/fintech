import { useEffect, useMemo, useState } from "react"
import { Link } from "react-router-dom"
import { Filter, MapPinned, Search, Store } from "lucide-react"
import toast from "react-hot-toast"
import { api, apiError } from "@/lib/api"
import type { Competitor, MarketResponse } from "@/lib/types"
import { titleCase } from "@/lib/utils"
import { CompetitorMap } from "@/components/Map"
import { ConfidenceBadge, EmptyState, PageHeader } from "@/components/shared"

export default function CompetitorMapping() {
  const [data, setData] = useState<MarketResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [category, setCategory] = useState("all")
  const [query, setQuery] = useState("")

  useEffect(() => {
    let active = true
    api
      .get("/market/analyses")
      .then(async (res) => {
        if (!res.data.length) {
          setLoading(false)
          return
        }
        const latest = await api.get(`/market/analyses/${res.data[0].id}`)
        if (active) setData(latest.data)
      })
      .catch((err) => toast.error(apiError(err)))
      .finally(() => active && setLoading(false))
    return () => { active = false }
  }, [])

  const categories = useMemo(() => {
    if (!data) return []
    return Array.from(new Set(data.competitors.map((c) => c.category))).sort()
  }, [data])

  const filtered = useMemo(() => {
    if (!data) return []
    return data.competitors.filter((c) => {
      const matchCat = category === "all" || c.category === category
      const matchQ = !query || c.name.toLowerCase().includes(query.toLowerCase())
      return matchCat && matchQ
    })
  }, [data, category, query])

  const density = useMemo(() => {
    if (!data) return []
    const counts: Record<string, number> = {}
    data.competitors.forEach((c) => { counts[c.category] = (counts[c.category] ?? 0) + 1 })
    return Object.entries(counts).sort((a, b) => b[1] - a[1])
  }, [data])

  return (
    <div className="space-y-6">
      <PageHeader
        icon={MapPinned}
        eyebrow="Geospatial intelligence"
        title="Competitor Mapping"
        description="Explore mapped businesses around your village with category filters and distances from OpenStreetMap."
        actions={<Link to="/dashboard/market" className="btn-secondary">New analysis</Link>}
      />

      {loading ? (
        <div className="card-surface h-72 animate-pulse" />
      ) : !data ? (
        <EmptyState
          icon={MapPinned}
          title="No competitor map yet"
          description="Run a hyperlocal market analysis to map nearby businesses and identify underserved areas."
          action={<Link to="/dashboard/market" className="btn-primary">Analyse my village</Link>}
        />
      ) : (
        <>
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="card-surface">
              <p className="text-xs font-semibold uppercase text-muted">Mapped competitors</p>
              <p className="mt-1 font-display text-2xl font-extrabold text-ink">{data.competitors.length}</p>
            </div>
            <div className="card-surface">
              <p className="text-xs font-semibold uppercase text-muted">Categories present</p>
              <p className="mt-1 font-display text-2xl font-extrabold text-ink">{categories.length}</p>
            </div>
            <div className="card-surface">
              <div className="flex items-center justify-between">
                <p className="text-xs font-semibold uppercase text-muted">Densest category</p>
                <ConfidenceBadge demo={data.analysis.is_demo} />
              </div>
              <p className="mt-1 font-display text-2xl font-extrabold text-ink">{density[0] ? titleCase(density[0][0]) : "—"}</p>
            </div>
          </div>

          <div className="grid gap-5 lg:grid-cols-[1fr_340px]">
            <div className="card-surface">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-display text-lg font-semibold text-heading">{data.analysis.payload.village}, {data.analysis.payload.district}</h2>
                <div className="flex flex-wrap items-center gap-2">
                  <div className="relative">
                    <Search className="absolute left-2.5 top-1/2 size-3.5 -translate-y-1/2 text-muted" />
                    <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search business" className="field-input h-9 w-40 pl-8 text-xs" />
                  </div>
                  <div className="relative">
                    <Filter className="absolute left-2.5 top-1/2 size-3.5 -translate-y-1/2 text-muted" />
                    <select value={category} onChange={(e) => setCategory(e.target.value)} className="field-input h-9 w-40 pl-8 text-xs">
                      <option value="all">All categories</option>
                      {categories.map((c) => <option key={c} value={c}>{titleCase(c)}</option>)}
                    </select>
                  </div>
                </div>
              </div>
              <CompetitorMap
                center={[data.analysis.payload.latitude, data.analysis.payload.longitude]}
                radiusKm={data.analysis.radius_km}
                competitors={filtered}
                className="h-[440px]"
              />
            </div>

            <div className="card-surface">
              <h2 className="font-display text-lg font-semibold text-heading">Nearby businesses</h2>
              <p className="text-[13px] text-muted">{filtered.length} shown within {data.analysis.radius_km} km</p>
              <div className="mt-3 max-h-[460px] space-y-2 overflow-y-auto pr-1">
                {filtered.length === 0 && <p className="py-8 text-center text-sm text-muted">No businesses match your filter.</p>}
                {filtered.map((c: Competitor) => (
                  <div key={c.id} className="rounded-xl border border-[#EAF1EC] p-3">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <p className="truncate text-sm font-bold text-ink">{c.name}</p>
                        <p className="text-[13px] text-muted">{titleCase(c.category)}</p>
                      </div>
                      <span className="shrink-0 rounded-lg bg-forest-50 px-2 py-1 text-[13px] font-bold text-forest-600">{c.distance_km} km</span>
                    </div>
                    <p className="mt-1 text-[12px] text-muted">{c.source}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <div className="card-surface">
              <h2 className="font-display text-lg font-semibold text-heading">Competitor density by category</h2>
              <div className="mt-3 space-y-2">
                {density.map(([cat, count]) => {
                  const max = density[0]?.[1] ?? 1
                  return (
                    <div key={cat}>
                      <div className="flex justify-between text-xs"><span className="font-semibold text-ink">{titleCase(cat)}</span><span className="text-muted">{count}</span></div>
                      <div className="mt-1 h-2 rounded-full bg-[#EAF1EC]"><div className="h-2 rounded-full bg-forest-400 animate-grow" style={{ width: `${(count / max) * 100}%` }} /></div>
                    </div>
                  )
                })}
              </div>
            </div>
            <div className="card-surface">
              <h2 className="font-display text-lg font-semibold text-heading">Potential underserved areas</h2>
              <p className="text-[13px] text-muted">Categories with low mapped supply</p>
              <div className="mt-3 space-y-2">
                {data.gaps.slice(0, 5).map((g) => (
                  <div key={g.category} className="flex items-center gap-2.5 rounded-xl border border-[#EAF1EC] p-2.5">
                    <span className="grid size-8 place-items-center rounded-lg bg-forest-50 text-forest-600"><Store className="size-4" /></span>
                    <div className="min-w-0 flex-1">
                      <p className="text-xs font-bold text-ink">{g.category_name}</p>
                      <p className="text-[13px] text-muted">{g.supply_listings} listing(s) · {g.gap_level} gap</p>
                    </div>
                  </div>
                ))}
              </div>
              <p className="mt-3 rounded-lg bg-gold-soft/10 p-2 text-[13px] text-[#8A5A12]">Absent map listings do not prove there is no competitor. Verify locally.</p>
            </div>
          </div>
        </>
      )}
    </div>
  )
}

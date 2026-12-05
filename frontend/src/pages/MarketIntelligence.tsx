import { useEffect, useState } from "react"
import { Link } from "react-router-dom"
import {
  AlertTriangle,
  ArrowRight,
  Database,
  Globe2,
  Info,
  Layers,
  Loader2,
  LocateFixed,
  MapPin,
  Radar,
  Store,
  Target,
  Users,
} from "lucide-react"
import toast from "react-hot-toast"
import { api, apiError } from "@/lib/api"
import { useAuth } from "@/contexts/AuthContext"
import type { Category, MarketResponse } from "@/lib/types"
import { num } from "@/lib/utils"
import { CompetitorMap } from "@/components/Map"
import { ConfidenceBadge, EmptyState, PageHeader, StatCard } from "@/components/shared"
import { cn } from "@/lib/utils"

const RADII = [5, 6, 7, 8, 9, 10]

export default function MarketIntelligence() {
  const { user } = useAuth()
  const [categories, setCategories] = useState<Category[]>([])
  const [form, setForm] = useState({
    state: user?.profile?.state || "Karnataka",
    district: user?.profile?.district || "",
    block: user?.profile?.block || "",
    gram_panchayat: user?.profile?.gram_panchayat || "",
    village: user?.profile?.village || "",
    latitude: user?.profile?.latitude ?? null,
    longitude: user?.profile?.longitude ?? null,
    radius_km: 8,
    category: user?.profile?.preferred_category || "",
    available_capital: user?.profile?.available_capital || 100000,
    business_experience: user?.profile?.business_experience || "beginner",
    available_resources: user?.profile?.available_resources || "",
  })
  const [result, setResult] = useState<MarketResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [geoBusy, setGeoBusy] = useState(false)

  useEffect(() => {
    api.get<Category[]>("/catalog/categories").then((r) => setCategories(r.data)).catch(() => {})
  }, [])

  const update = <K extends keyof typeof form>(k: K, v: (typeof form)[K]) => setForm((f) => ({ ...f, [k]: v }))

  function useMyLocation() {
    if (!navigator.geolocation) {
      toast.error("Geolocation is not available in this browser")
      return
    }
    setGeoBusy(true)
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        update("latitude", Number(pos.coords.latitude.toFixed(6)))
        update("longitude", Number(pos.coords.longitude.toFixed(6)))
        setGeoBusy(false)
        toast.success("Using your current coordinates")
      },
      () => {
        setGeoBusy(false)
        toast.error("Could not access location — enter your village details instead")
      },
      { enableHighAccuracy: true, timeout: 8000 },
    )
  }

  async function run(e: React.FormEvent) {
    e.preventDefault()
    if (!form.district || !form.village) {
      toast.error("District and village are required")
      return
    }
    setLoading(true)
    try {
      const payload = { ...form, category: form.category || null }
      const { data } = await api.post<MarketResponse>("/market/analyse", payload)
      setResult(data)
      toast.success(data.analysis.is_demo ? "Analysis ready (demonstration data)" : "Live market analysis ready")
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setLoading(false)
    }
  }

  const censusSource = result?.analysis.payload.data_sources.find(
    (s) => s.name.toLowerCase().includes("census") || s.name.toLowerCase().includes("mospi"),
  )

  return (
    <div className="space-y-6">
      <PageHeader
        icon={MapPin}
        eyebrow="Module 1"
        title="Hyperlocal Market Intelligence"
        description="Analyse the 5–10 km catchment for population, demand, purchasing power and market gaps. Estimates always carry their source and confidence."
      />

      <div className="grid gap-5 lg:grid-cols-[380px_1fr]">
        <form onSubmit={run} className="card-surface h-fit space-y-4">
          <h2 className="font-display text-lg font-semibold text-heading">Analysis parameters</h2>
          <div className="grid grid-cols-2 gap-3">
            <div className="col-span-2">
              <label className="field-label">State</label>
              <input value={form.state} onChange={(e) => update("state", e.target.value)} className="field-input" />
            </div>
            <div>
              <label className="field-label">District *</label>
              <input required value={form.district} onChange={(e) => update("district", e.target.value)} className="field-input" placeholder="Mandya" />
            </div>
            <div>
              <label className="field-label">Block / Taluk</label>
              <input value={form.block} onChange={(e) => update("block", e.target.value)} className="field-input" placeholder="Srirangapatna" />
            </div>
            <div>
              <label className="field-label">Gram Panchayat</label>
              <input value={form.gram_panchayat} onChange={(e) => update("gram_panchayat", e.target.value)} className="field-input" />
            </div>
            <div>
              <label className="field-label">Village *</label>
              <input required value={form.village} onChange={(e) => update("village", e.target.value)} className="field-input" placeholder="Arakere" />
            </div>
          </div>

          <div>
            <div className="mb-1.5 flex items-center justify-between">
              <label className="field-label !mb-0">Radius</label>
              <span className="text-xs font-bold text-forest-600">{form.radius_km} km</span>
            </div>
            <div className="flex gap-1">
              {RADII.map((r) => (
                <button key={r} type="button" onClick={() => update("radius_km", r)} className={cn("flex-1 rounded-lg border py-1.5 text-xs font-semibold transition", form.radius_km === r ? "border-forest-500 bg-forest-500 text-white" : "border-[#DCE6DF] bg-white text-ink hover:border-forest-300")}>
                  {r}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="field-label">Preferred category</label>
            <select value={form.category} onChange={(e) => update("category", e.target.value)} className="field-input">
              <option value="">All categories (market gap scan)</option>
              {categories.map((c) => <option key={c.slug} value={c.slug}>{c.name}</option>)}
            </select>
          </div>

          <div>
            <label className="field-label">Available margin capital (₹)</label>
            <input type="number" min={0} value={form.available_capital} onChange={(e) => update("available_capital", Number(e.target.value))} className="field-input" />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="field-label">Experience</label>
              <select value={form.business_experience} onChange={(e) => update("business_experience", e.target.value)} className="field-input">
                <option value="none">None</option>
                <option value="beginner">Beginner</option>
                <option value="experienced">Experienced</option>
              </select>
            </div>
            <div>
              <label className="field-label">Resources</label>
              <input value={form.available_resources} onChange={(e) => update("available_resources", e.target.value)} className="field-input" placeholder="Shop, land…" />
            </div>
          </div>

          <div className="rounded-xl bg-canvas p-3">
            <div className="flex items-center justify-between">
              <p className="text-xs font-bold text-ink">Map coordinates</p>
              <button type="button" onClick={useMyLocation} className="flex items-center gap-1 text-[13px] font-bold text-forest-600 hover:underline">
                {geoBusy ? <Loader2 className="size-3 animate-spin" /> : <LocateFixed className="size-3" />} Use my location
              </button>
            </div>
            <p className="mt-1 text-[13px] text-muted">{form.latitude && form.longitude ? `${form.latitude}, ${form.longitude}` : "Optional — we geocode your village if left blank."}</p>
          </div>

          <button type="submit" disabled={loading} className="btn-primary h-11 w-full">
            {loading ? <><Loader2 className="size-4 animate-spin" /> Analysing catchment…</> : <><Radar className="size-4" /> Run market analysis</>}
          </button>
        </form>

        <div className="space-y-5">
          {!result ? (
            <div className="card-surface">
              <EmptyState icon={Radar} title="No analysis yet" description="Fill your village details and run an analysis to map competitors, demand and market gaps across the catchment." />
              <div className="mt-4 grid gap-3 sm:grid-cols-3">
                {[{ icon: Users, t: "Population & households" }, { icon: Store, t: "Competitor mapping" }, { icon: Target, t: "Market gap analysis" }].map((x) => (
                  <div key={x.t} className="flex items-center gap-2 rounded-xl border border-[#EAF1EC] p-3 text-xs font-semibold text-ink"><x.icon className="size-4 text-forest-500" /> {x.t}</div>
                ))}
              </div>
            </div>
          ) : (
            <>
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                <StatCard label="Population est." value={num(result.analysis.population)} icon={Users} hint={`${num(result.analysis.households)} households`} />
                <StatCard label="Potential customers" value={num(result.analysis.potential_customers)} icon={Target} accent="emerald" />
                <StatCard label="Demand index" value={`${result.analysis.demand_index}`} icon={Radar} accent="gold" hint="out of 100" />
                <StatCard label="Competitors" value={`${result.analysis.competitor_count}`} icon={Store} accent="slate" hint="mapped in radius" />
              </div>

              <div className="card-surface">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="font-display text-lg font-semibold text-heading">Competitor map · {result.analysis.radius_km} km</h2>
                    <p className="text-[13px] text-muted">{result.analysis.payload.village}, {result.analysis.payload.district}</p>
                  </div>
                  <ConfidenceBadge demo={result.analysis.is_demo} confidence={result.analysis.confidence} />
                </div>
                <CompetitorMap
                  center={[result.analysis.payload.latitude, result.analysis.payload.longitude]}
                  radiusKm={result.analysis.radius_km}
                  competitors={result.competitors}
                />
                <div className="mt-3 flex flex-wrap gap-2">
                  {result.competitors.slice(0, 6).map((c) => (
                    <span key={c.id} className="rounded-lg bg-canvas px-2 py-1 text-[13px] font-medium text-muted">{c.name} · {c.distance_km} km</span>
                  ))}
                </div>
              </div>

              <div className="grid gap-5 lg:grid-cols-2">
                <div className="card-surface">
                  <h2 className="font-display text-lg font-semibold text-heading">Market gap analysis</h2>
                  <p className="text-[13px] text-muted">Underserved categories in the catchment</p>
                  <div className="mt-3 space-y-2">
                    {result.gaps.slice(0, 6).map((g) => (
                      <div key={g.category} className="rounded-xl border border-[#EAF1EC] p-3">
                        <div className="flex items-center justify-between">
                          <p className="text-sm font-bold text-ink">{g.category_name}</p>
                          <span className={cn("rounded-full px-2 py-0.5 text-[13px] font-bold capitalize", g.gap_level === "high" ? "bg-forest-50 text-forest-600" : "bg-gold-soft/15 text-[#8A5A12]")}>{g.gap_level} gap</span>
                        </div>
                        <p className="mt-1 text-[13px] leading-relaxed text-muted">{g.note}</p>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="card-surface">
                  <h2 className="font-display text-lg font-semibold text-heading">Data provenance</h2>
                  <p className="text-[13px] text-muted">Source and freshness of every figure</p>
                  <div className="mt-3 space-y-2">
                    {result.analysis.payload.data_sources.map((s) => (
                      <div key={s.name} className="flex items-start gap-2.5 rounded-xl border border-[#EAF1EC] p-3">
                        <span className={cn("mt-0.5 grid size-7 shrink-0 place-items-center rounded-lg", s.live ? "bg-forest-50 text-forest-600" : "bg-gold-soft/15 text-[#8A5A12]")}>
                          {s.live ? <Globe2 className="size-3.5" /> : <Database className="size-3.5" />}
                        </span>
                        <div>
                          <p className="text-xs font-bold text-ink">{s.name}</p>
                          <p className="text-[13px] text-muted">{s.freshness}</p>
                        </div>
                      </div>
                    ))}
                    <div className="flex items-start gap-2 rounded-xl bg-canvas p-3 text-[13px] text-muted">
                      <Info className="mt-0.5 size-3.5 shrink-0 text-forest-500" />
                      <span>{censusSource?.live ? "Population is derived from official Census of India 2011 data for the selected block or district; the catchment figure is a derived estimate." : "Population figures are demonstration estimates, not verified census data."} Competitor listings come from {result.analysis.payload.competitor_source}. An absent listing is not proof of no competition.</span>
                    </div>
                  </div>
                </div>
              </div>

              <div className="flex flex-col gap-3 rounded-2xl border border-forest-200 bg-forest-50/60 p-4 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex items-center gap-3">
                  <span className="grid size-9 place-items-center rounded-xl bg-forest-500 text-white"><Layers className="size-4" /></span>
                  <div>
                    <p className="text-sm font-bold text-ink">Next: ranked business recommendations</p>
                    <p className="text-[13px] text-muted">Generate five scored opportunities with SWOT and break-even.</p>
                  </div>
                </div>
                <Link to="/dashboard/opportunities" className="btn-primary shrink-0">View recommendations <ArrowRight className="size-4" /></Link>
              </div>

              <div className="flex items-center gap-2 rounded-xl border border-gold-soft/30 bg-gold-soft/10 p-3 text-[13px] text-[#8A5A12]">
                <AlertTriangle className="size-4 shrink-0" />
                <span>Verify on the ground before investing. All monetary and population figures are planning estimates with stated confidence.</span>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  )
}

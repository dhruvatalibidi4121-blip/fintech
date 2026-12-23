import { useEffect, useMemo, useState } from "react"
import {
  AlertTriangle,
  CheckCircle2,
  Database,
  Download,
  Globe2,
  Layers,
  Loader2,
  LocateFixed,
  Map as MapIcon,
  MapPin,
  Radar,
  RefreshCw,
  Route,
  Search,
  Sparkles,
  Store,
  Target,
  Trash2,
  Users,
} from "lucide-react"
import toast from "react-hot-toast"
import { api, apiError } from "@/lib/api"
import { useAuth } from "@/contexts/AuthContext"
import type { Category, GeePopulation, GeoAnalysis, GeoPlace, GeoSummary } from "@/lib/types"
import { cn, num } from "@/lib/utils"
import { GeospatialMap } from "@/components/GeospatialMap"
import { ConfidenceBadge, EmptyState, PageHeader, StatCard } from "@/components/shared"

const RADII = [1, 2, 3, 5, 10, 15, 25]

export default function GeospatialIntelligence() {
  const { user } = useAuth()
  const [categories, setCategories] = useState<Category[]>([])
  const [search, setSearch] = useState("")
  const [places, setPlaces] = useState<GeoPlace[]>([])
  const [searching, setSearching] = useState(false)
  const [geoBusy, setGeoBusy] = useState(false)
  const [loading, setLoading] = useState(false)
  const [exporting, setExporting] = useState(false)
  const [result, setResult] = useState<GeoAnalysis | null>(null)
  const [history, setHistory] = useState<GeoSummary[]>([])
  const [showHeatmap, setShowHeatmap] = useState(true)
  const [showFacilities, setShowFacilities] = useState(true)
  const [gee, setGee] = useState<GeePopulation | null>(null)
  const [geeLoading, setGeeLoading] = useState(false)
  const [geeRadius, setGeeRadius] = useState(5)
  const [form, setForm] = useState({
    label: "",
    state: user?.profile?.state || "",
    district: user?.profile?.district || "",
    block: user?.profile?.block || "",
    village: user?.profile?.village || "",
    latitude: user?.profile?.latitude ?? null,
    longitude: user?.profile?.longitude ?? null,
    radius_km: 5,
    category: user?.profile?.preferred_category || "",
  })

  const update = <K extends keyof typeof form>(k: K, v: (typeof form)[K]) =>
    setForm((f) => ({ ...f, [k]: v }))

  const center = useMemo<[number, number]>(() => {
    if (result) return [result.center[1], result.center[0]]
    return [form.latitude ?? 20.5937, form.longitude ?? 78.9629]
  }, [result, form.latitude, form.longitude])

  useEffect(() => {
    api.get<Category[]>("/catalog/categories").then((r) => setCategories(r.data)).catch(() => {})
    loadHistory()
  }, [])

  useEffect(() => {
    const q = search.trim()
    if (q.length < 2) {
      setPlaces([])
      return
    }
    const timer = setTimeout(() => {
      setSearching(true)
      api
        .get<{ results: GeoPlace[] }>("/geospatial/search", { params: { q, limit: 6 } })
        .then((r) => setPlaces(r.data.results))
        .catch(() => setPlaces([]))
        .finally(() => setSearching(false))
    }, 350)
    return () => clearTimeout(timer)
  }, [search])

  function loadHistory() {
    api.get<GeoSummary[]>("/geospatial/analyses").then((r) => setHistory(r.data)).catch(() => {})
  }

  function pickPlace(place: GeoPlace) {
    setPlaces([])
    setSearch(place.name)
    setForm((f) => ({
      ...f,
      label: place.name,
      state: place.state || f.state,
      district: place.district || f.district,
      village: place.village || f.village,
      latitude: Number(place.latitude.toFixed(6)),
      longitude: Number(place.longitude.toFixed(6)),
      radius_km: 3,
    }))
  }

  function pickCoords(lat: number, lon: number) {
    setForm((f) => ({ ...f, latitude: lat, longitude: lon, label: f.label || "Dropped pin" }))
    toast.success("Catchment centre moved to the selected point")
  }

  function useMyLocation() {
    if (!navigator.geolocation) {
      toast.error("Geolocation is not available in this browser")
      return
    }
    setGeoBusy(true)
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setForm((f) => ({
          ...f,
          latitude: Number(pos.coords.latitude.toFixed(6)),
          longitude: Number(pos.coords.longitude.toFixed(6)),
          label: f.label || "My location",
        }))
        setGeoBusy(false)
        toast.success("Using your current coordinates")
      },
      () => {
        setGeoBusy(false)
        toast.error("Could not access location — search for a village instead")
      },
      { enableHighAccuracy: true, timeout: 8000 },
    )
  }

  async function runAnalysis(e: React.FormEvent) {
    e.preventDefault()
    if (form.latitude == null || form.longitude == null) {
      if (!form.village && !form.district && !form.block && !form.state) {
        toast.error("Search a village or pick a point on the map first")
        return
      }
    }
    setLoading(true)
    try {
      const { data } = await api.post<GeoAnalysis>("/geospatial/analyse", {
        ...form,
        category: form.category || null,
      })
      setResult(data)
      setGee(null)
      setGeeRadius([2, 5, 10].includes(Math.round(form.radius_km)) ? Math.round(form.radius_km) : 5)
      loadHistory()
      toast.success("Geospatial analysis ready")
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setLoading(false)
    }
  }

  async function openAnalysis(id: string) {
    setLoading(true)
    try {
      const { data } = await api.get<GeoAnalysis>(`/geospatial/analyses/${id}`)
      setResult(data)
      setGee(null)
      setGeeRadius([2, 5, 10].includes(Math.round(data.radius_km)) ? Math.round(data.radius_km) : 5)
      setForm((f) => ({
        ...f,
        label: data.location.label,
        state: data.location.state || f.state,
        district: data.location.district || f.district,
        block: data.location.block || f.block,
        village: data.location.village || f.village,
        latitude: data.center[1],
        longitude: data.center[0],
        radius_km: data.radius_km,
        category: data.category || "",
      }))
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setLoading(false)
    }
  }

  async function runGeePopulation(radius = geeRadius, refresh = false) {
    const latitude = result?.center[1] ?? form.latitude
    const longitude = result?.center[0] ?? form.longitude
    if (latitude == null || longitude == null) {
      toast.error("Select a catchment centre first")
      return
    }
    setGeeLoading(true)
    try {
      const { data } = await api.get<GeePopulation>("/geospatial/population", {
        params: { latitude, longitude, radius, refresh },
      })
      setGee(data)
      if (data.status === "ok") toast.success("Earth Engine population analysis ready")
      else toast.error(data.message)
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setGeeLoading(false)
    }
  }

  async function downloadReport() {
    if (!result) return
    setExporting(true)
    try {
      const lang = localStorage.getItem("gramsetu_lang") || "en"
      const res = await api.get(`/geospatial/analyses/${result.id}/report?language=${lang}`, {
        responseType: "blob",
      })
      const url = URL.createObjectURL(res.data)
      const a = document.createElement("a")
      a.href = url
      a.download = `geospatial-${result.title.replace(/[^\w-]+/g, "_").slice(0, 40)}.pdf`
      a.click()
      URL.revokeObjectURL(url)
      toast.success("PDF report downloaded")
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setExporting(false)
    }
  }

  async function deleteAnalysis(id: string) {
    if (!confirm("Delete this geospatial analysis?")) return
    try {
      await api.delete(`/geospatial/analyses/${id}`)
      if (result?.id === id) setResult(null)
      loadHistory()
      toast.success("Analysis deleted")
    } catch (err) {
      toast.error(apiError(err))
    }
  }

  const counts = result?.accessibility.counts ?? {}

  return (
    <div>
      <PageHeader
        eyebrow="Business intelligence"
        title="Geospatial Business Intelligence"
        description="Search a catchment, map competitors and civic infrastructure, score opportunity across a heatmap and export a geospatial report."
        icon={Globe2}
        actions={
          result ? (
            <button onClick={downloadReport} disabled={exporting} className="btn-secondary">
              {exporting ? <Loader2 className="size-4 animate-spin" /> : <Download className="size-4" />}
              Export PDF
            </button>
          ) : undefined
        }
      />

      <div className="grid gap-5 xl:grid-cols-[380px_minmax(0,1fr)]">
        <div className="space-y-5">
          <form onSubmit={runAnalysis} className="card-surface space-y-4">
            <div>
              <label className="field-label">Search village, town or district</label>
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
                <input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="e.g. Dharwad, Karnataka"
                  className="field-input pl-9"
                />
                {searching && <Loader2 className="absolute right-3 top-1/2 size-4 -translate-y-1/2 animate-spin text-muted" />}
              </div>
              {places.length > 0 && (
                <div className="mt-2 overflow-hidden rounded-xl border border-[#DCE6DF] bg-white shadow-sm">
                  {places.map((p, i) => (
                    <button
                      key={`${p.latitude}-${p.longitude}-${i}`}
                      type="button"
                      onClick={() => pickPlace(p)}
                      className="flex w-full items-start gap-2 border-b border-[#EAF1EC] px-3 py-2 text-left last:border-0 hover:bg-canvas"
                    >
                      <MapPin className="mt-0.5 size-3.5 shrink-0 text-forest-500" />
                      <span>
                        <span className="block text-xs font-bold text-ink">{p.name}</span>
                        <span className="block text-[11px] text-muted">{p.display_name}</span>
                      </span>
                    </button>
                  ))}
                </div>
              )}
              <p className="mt-1.5 text-[11px] text-muted">Live search via OpenStreetMap Nominatim (India).</p>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="field-label">State</label>
                <input value={form.state} onChange={(e) => update("state", e.target.value)} className="field-input" placeholder="Karnataka" />
              </div>
              <div>
                <label className="field-label">District</label>
                <input value={form.district} onChange={(e) => update("district", e.target.value)} className="field-input" placeholder="Dharwad" />
              </div>
              <div>
                <label className="field-label">Block</label>
                <input value={form.block} onChange={(e) => update("block", e.target.value)} className="field-input" placeholder="Optional" />
              </div>
              <div>
                <label className="field-label">Village</label>
                <input value={form.village} onChange={(e) => update("village", e.target.value)} className="field-input" placeholder="Optional" />
              </div>
            </div>

            <div>
              <div className="mb-1.5 flex items-center justify-between">
                <label className="field-label mb-0">Catchment radius</label>
                <span className="text-xs font-bold text-forest-600">{form.radius_km} km</span>
              </div>
              <div className="grid grid-cols-7 gap-1">
                {RADII.map((r) => (
                  <button
                    key={r}
                    type="button"
                    onClick={() => update("radius_km", r)}
                    className={cn(
                      "rounded-lg border py-1.5 text-[11px] font-semibold transition",
                      form.radius_km === r
                        ? "border-forest-500 bg-forest-500 text-white"
                        : "border-[#DCE6DF] bg-white text-ink hover:border-forest-300",
                    )}
                  >
                    {r}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="field-label">Category focus</label>
              <select value={form.category} onChange={(e) => update("category", e.target.value)} className="field-input">
                <option value="">All categories (broad sweep)</option>
                {categories.map((c) => (
                  <option key={c.slug} value={c.slug}>{c.name}</option>
                ))}
              </select>
            </div>

            <div className="rounded-xl bg-canvas p-3">
              <div className="flex items-center justify-between">
                <p className="text-xs font-bold text-ink">Catchment centre</p>
                <button type="button" onClick={useMyLocation} className="flex items-center gap-1 text-[13px] font-bold text-forest-600 hover:underline">
                  {geoBusy ? <Loader2 className="size-3 animate-spin" /> : <LocateFixed className="size-3" />} Use my location
                </button>
              </div>
              <p className="mt-1 text-[13px] text-muted">
                {form.latitude != null && form.longitude != null
                  ? `${form.latitude.toFixed(5)}, ${form.longitude.toFixed(5)}`
                  : "Search a place or click the map to set the centre."}
              </p>
            </div>

            <button type="submit" disabled={loading} className="btn-primary h-11 w-full">
              {loading ? (
                <><Loader2 className="size-4 animate-spin" /> Mapping catchment…</>
              ) : (
                <><Radar className="size-4" /> Run geospatial analysis</>
              )}
            </button>
            <p className="text-center text-[11px] leading-relaxed text-muted">
              Competitors and facilities come from OpenStreetMap when reachable. Population uses
              Census of India 2011 where available, otherwise a labelled demonstration estimate.
            </p>
          </form>

          <div className="card-surface">
            <div className="mb-2 flex items-center justify-between">
              <h2 className="flex items-center gap-2 font-display text-sm font-semibold text-heading">
                <Layers className="size-4 text-forest-500" /> Saved analyses
              </h2>
              <button onClick={loadHistory} className="text-muted hover:text-forest-600" aria-label="Refresh">
                <RefreshCw className="size-3.5" />
              </button>
            </div>
            {history.length === 0 ? (
              <p className="py-3 text-[13px] text-muted">No saved geospatial analyses yet.</p>
            ) : (
              <div className="max-h-72 space-y-1.5 overflow-y-auto pr-1">
                {history.map((h) => (
                  <div
                    key={h.id}
                    className={cn(
                      "group flex items-center justify-between gap-2 rounded-xl border px-2.5 py-2 transition",
                      result?.id === h.id ? "border-forest-300 bg-forest-50/50" : "border-[#EAF1EC] hover:border-forest-200",
                    )}
                  >
                    <button type="button" onClick={() => openAnalysis(h.id)} className="min-w-0 flex-1 text-left">
                      <p className="truncate text-xs font-bold text-ink">{h.title || "Untitled catchment"}</p>
                      <p className="text-[11px] text-muted">
                        {h.radius_km} km · {h.competitor_count} competitors · score {Math.round(h.opportunity_score)}
                      </p>
                    </button>
                    <button
                      type="button"
                      onClick={() => deleteAnalysis(h.id)}
                      className="text-muted opacity-0 transition group-hover:opacity-100 hover:text-[#c0392b]"
                      aria-label="Delete analysis"
                    >
                      <Trash2 className="size-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="space-y-5">
          {!result ? (
            <div className="space-y-5">
              <div className="card-surface">
                <GeospatialMap
                  center={center}
                  radiusKm={form.radius_km}
                  competitors={[]}
                  onPick={pickCoords}
                  showHeatmap={false}
                  showFacilities={false}
                />
              </div>
              <div className="card-surface">
                <EmptyState
                  icon={MapIcon}
                  title="Map your first catchment"
                  description="Pick a village or click the map, choose a radius and run the analysis to reveal competitor density, population, accessibility and an opportunity heatmap."
                />
                <div className="mt-4 grid gap-3 sm:grid-cols-4">
                  {[
                    { icon: Store, t: "Competitor mapping" },
                    { icon: Users, t: "Population & households" },
                    { icon: Route, t: "Accessibility analysis" },
                    { icon: Target, t: "Opportunity heatmap" },
                  ].map((x) => (
                    <div key={x.t} className="flex items-center gap-2 rounded-xl border border-[#EAF1EC] p-3 text-xs font-semibold text-ink">
                      <x.icon className="size-4 text-forest-500" /> {x.t}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            <>
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                <StatCard label="Opportunity score" value={`${Math.round(result.opportunity_score)}`} icon={Target} accent="emerald" hint="out of 100" />
                <StatCard label="Catchment population" value={num(result.population.population)} icon={Users} hint={`${num(result.population.households)} households`} />
                <StatCard label="Competitors" value={`${result.competitor_list.length}`} icon={Store} accent="slate" hint={`${result.radius_km} km radius`} />
                <StatCard label="Accessibility" value={`${Math.round(result.accessibility.score)}`} icon={Route} accent="gold" hint={`${counts.education ?? 0} schools · ${counts.healthcare ?? 0} health`} />
              </div>

              <div className="card-surface">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="flex items-center gap-2 font-display text-lg font-semibold text-heading">
                      <MapIcon className="size-4 text-forest-500" /> {result.location.label || "Catchment map"}
                    </h2>
                    <p className="text-[13px] text-muted">
                      {result.radius_km} km · {result.location.coordinate_source} · {result.competitor_list.length} competitor listings
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <ConfidenceBadge demo={result.is_demo} confidence={result.confidence} />
                    <button
                      type="button"
                      onClick={() => setShowHeatmap((v) => !v)}
                      className={cn("rounded-lg border px-2.5 py-1 text-[11px] font-bold transition", showHeatmap ? "border-forest-500 bg-forest-50 text-forest-600" : "border-[#DCE6DF] text-muted")}
                    >
                      Heatmap
                    </button>
                    <button
                      type="button"
                      onClick={() => setShowFacilities((v) => !v)}
                      className={cn("rounded-lg border px-2.5 py-1 text-[11px] font-bold transition", showFacilities ? "border-forest-500 bg-forest-50 text-forest-600" : "border-[#DCE6DF] text-muted")}
                    >
                      Facilities
                    </button>
                  </div>
                </div>
                <GeospatialMap
                  center={[result.center[1], result.center[0]]}
                  radiusKm={gee?.status === "ok" ? gee.radius_km : result.radius_km}
                  competitors={result.competitor_list}
                  facilities={result.facilities}
                  heatmap={result.heatmap}
                  showHeatmap={showHeatmap}
                  showFacilities={showFacilities}
                  onPick={pickCoords}
                />
                <div className="mt-3 flex flex-wrap gap-2">
                  {result.competitor_list.slice(0, 8).map((c) => (
                    <span key={c.id} className="rounded-lg bg-canvas px-2 py-1 text-[13px] font-medium text-muted">
                      {c.name} · {c.distance_km} km
                    </span>
                  ))}
                  {result.competitor_list.length === 0 && (
                    <span className="text-[13px] text-muted">No competitor listings returned for this radius.</span>
                  )}
                </div>
              </div>

              <div className="card-surface">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="max-w-2xl">
                    <h2 className="flex items-center gap-2 font-display text-lg font-semibold text-heading">
                      <Globe2 className="size-4 text-forest-500" /> Satellite population · Google Earth Engine
                    </h2>
                    <p className="mt-1 text-[13px] text-muted">
                      GHSL P2023A 2020 · 100 m native resolution · <code className="text-[12px]">population_count</code> summed within a geodesic buffer. No value is shown if Earth Engine is unavailable.
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {[2, 5, 10].map((r) => (
                      <button
                        key={r}
                        type="button"
                        onClick={() => setGeeRadius(r)}
                        className={cn(
                          "rounded-lg border px-2.5 py-1 text-[11px] font-bold transition",
                          geeRadius === r ? "border-forest-500 bg-forest-500 text-white" : "border-[#DCE6DF] bg-white text-ink hover:border-forest-300",
                        )}
                      >
                        {r} km
                      </button>
                    ))}
                    <button
                      type="button"
                      onClick={() => runGeePopulation(geeRadius, Boolean(gee))}
                      disabled={geeLoading}
                      className="btn-secondary h-9"
                    >
                      {geeLoading ? <Loader2 className="size-4 animate-spin" /> : <RefreshCw className="size-4" />}
                      {gee ? "Refresh" : "Analyse"}
                    </button>
                  </div>
                </div>

                {gee ? (
                  gee.status === "ok" ? (
                    <>
                      <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                        <div className="rounded-xl border border-[#EAF1EC] p-3">
                          <p className="text-[10px] uppercase tracking-wide text-muted">Population estimate</p>
                          <p className="mt-1 font-display text-xl font-semibold text-heading">{num(gee.population)}</p>
                          <p className="text-[11px] text-muted">persons</p>
                        </div>
                        <div className="rounded-xl border border-[#EAF1EC] p-3">
                          <p className="text-[10px] uppercase tracking-wide text-muted">Population density</p>
                          <p className="mt-1 font-display text-xl font-semibold text-heading">
                            {gee.population_density_per_sq_km != null ? num(gee.population_density_per_sq_km) : "—"}
                          </p>
                          <p className="text-[11px] text-muted">persons / km²</p>
                        </div>
                        <div className="rounded-xl border border-[#EAF1EC] p-3">
                          <p className="text-[10px] uppercase tracking-wide text-muted">Analysis radius</p>
                          <p className="mt-1 font-display text-xl font-semibold text-heading">{gee.radius_km} km</p>
                          <p className="text-[11px] text-muted">{num(gee.area_sq_km)} km² buffer</p>
                        </div>
                        <div className="rounded-xl border border-[#EAF1EC] p-3">
                          <p className="text-[10px] uppercase tracking-wide text-muted">Status</p>
                          <p className="mt-1 inline-flex items-center gap-1 text-sm font-bold text-forest-600">
                            <CheckCircle2 className="size-4" /> {gee.analysis.cached ? "Cached result" : "Live compute"}
                          </p>
                          <p className="text-[11px] text-muted">
                            {gee.analysis.computed_at ? new Date(gee.analysis.computed_at).toLocaleString() : "—"}
                          </p>
                        </div>
                      </div>
                      <div className="mt-3 grid gap-3 lg:grid-cols-2">
                        <div className="rounded-xl border border-[#EAF1EC] p-3">
                          <p className="text-xs font-bold text-ink">Dataset validation</p>
                          <p className="mt-1 text-[13px] text-body">
                            {gee.dataset.name ?? "GHSL population"} · {gee.dataset.id}
                          </p>
                          <p className="mt-1 text-[11px] text-muted">
                            Band {gee.dataset.band} · {gee.dataset.native_resolution_m ?? 100} m · {gee.dataset.aggregation}
                          </p>
                          <p className="mt-1 text-[11px] text-muted">
                            Validated at runtime: {gee.dataset.validated_at_runtime ? "yes" : "no"} · {gee.dataset.producer ?? "JRC"}
                          </p>
                        </div>
                        <div className="rounded-xl border border-[#EAF1EC] p-3">
                          <p className="text-xs font-bold text-ink">Analysis provenance</p>
                          <p className="mt-1 text-[13px] text-body">
                            {gee.analysis.engine} · project {gee.analysis.project ?? "default"}
                          </p>
                          <p className="mt-1 text-[11px] text-muted">{gee.analysis.method}</p>
                          <p className="mt-1 text-[11px] text-muted">
                            Cached: {gee.analysis.cached ? "yes" : "no"} · aggregation: {gee.statistics?.aggregation ?? "sum"}
                          </p>
                        </div>
                      </div>
                    </>
                  ) : (
                    <div className="mt-3 flex items-start gap-2 rounded-xl bg-gold-soft/10 p-3 text-[12px] leading-relaxed text-[#8A5A12]">
                      <AlertTriangle className="mt-0.5 size-4 shrink-0" />
                      <div>
                        <p className="font-bold capitalize">Earth Engine status: {gee.status.replace(/_/g, " ")}</p>
                        <p>{gee.message}</p>
                        <p className="mt-1 text-[11px]">
                          Configure <code>GEE_ENABLED</code>, <code>GEE_PROJECT</code> and service-account credentials in <code>backend/.env</code>, then restart the backend.
                        </p>
                      </div>
                    </div>
                  )
                ) : (
                  <p className="mt-3 text-[13px] text-muted">
                    Choose 2, 5 or 10 km and run the Earth Engine request for this catchment. The API returns an explicit status and never fabricates a population value.
                  </p>
                )}
              </div>

              <div className="grid gap-5 lg:grid-cols-2">
                <div className="card-surface">
                  <h2 className="flex items-center gap-2 font-display text-lg font-semibold text-heading">
                    <Sparkles className="size-4 text-forest-500" /> AI geospatial analysis
                  </h2>
                  <p className="mt-1 text-[13px] text-muted">Source-tagged estimates · {result.ai.engine}</p>
                  <p className="mt-3 rounded-xl bg-forest-50/60 p-3 text-sm font-semibold text-forest-700">{result.ai.verdict}</p>
                  <p className="mt-2 text-[13px] leading-relaxed text-body">{result.ai.summary}</p>
                  <div className="mt-4 space-y-3">
                    <AnalysisList icon={CheckCircle2} title="Strengths" items={result.ai.strengths} tone="forest" />
                    <AnalysisList icon={AlertTriangle} title="Risks" items={result.ai.risks} tone="gold" />
                    <AnalysisList icon={Target} title="Next steps" items={result.ai.next_steps} tone="slate" />
                  </div>
                </div>

                <div className="card-surface">
                  <h2 className="flex items-center gap-2 font-display text-lg font-semibold text-heading">
                    <Users className="size-4 text-forest-500" /> Population & accessibility
                  </h2>
                  <div className="mt-3 space-y-3">
                    <div className="rounded-xl border border-[#EAF1EC] p-3">
                      <div className="flex items-center justify-between">
                        <p className="text-xs font-bold text-ink">Population estimate</p>
                        <ConfidenceBadge demo={!result.population.live} confidence={result.population.confidence} />
                      </div>
                      <p className="mt-1 text-sm text-ink">
                        {num(result.population.population)} people · {num(result.population.households)} households ·{" "}
                        {num(result.population.density_per_sqkm)}/sq km
                      </p>
                      <p className="mt-1 text-[11px] text-muted">{result.population.source}</p>
                      <p className="mt-1 text-[11px] text-muted">{result.population.assumptions}</p>
                    </div>
                    <div className="rounded-xl border border-[#EAF1EC] p-3">
                      <div className="flex items-center justify-between">
                        <p className="text-xs font-bold text-ink">Accessibility score</p>
                        <ConfidenceBadge demo={!result.accessibility.live} confidence="live" />
                      </div>
                      <p className="mt-1 text-sm text-ink">{Math.round(result.accessibility.score)}/100 · {result.accessibility.source}</p>
                      <div className="mt-2 grid grid-cols-3 gap-2">
                        {[
                          ["Education", counts.education ?? 0],
                          ["Healthcare", counts.healthcare ?? 0],
                          ["Transport", counts.transport ?? 0],
                          ["Commerce", counts.commerce ?? 0],
                          ["Safety", counts.safety ?? 0],
                          ["Roads", counts.roads ?? 0],
                        ].map(([label, value]) => (
                          <div key={label} className="rounded-lg bg-canvas px-2 py-1.5">
                            <p className="text-[10px] uppercase tracking-wide text-muted">{label}</p>
                            <p className="text-sm font-bold text-ink">{value}</p>
                          </div>
                        ))}
                      </div>
                      <p className="mt-1 text-[11px] text-muted">{result.accessibility.assumptions}</p>
                    </div>
                  </div>
                </div>
              </div>

              <div className="grid gap-5 lg:grid-cols-2">
                <div className="card-surface">
                  <h2 className="flex items-center gap-2 font-display text-lg font-semibold text-heading">
                    <Target className="size-4 text-forest-500" /> Market gaps
                  </h2>
                  <p className="text-[13px] text-muted">Categories with little or no mapped supply</p>
                  <div className="mt-3 space-y-2">
                    {result.gaps.slice(0, 6).map((g) => (
                      <div key={g.category} className="rounded-xl border border-[#EAF1EC] p-3">
                        <div className="flex items-center justify-between">
                          <p className="text-sm font-bold text-ink">{g.category_name}</p>
                          <span className={cn("rounded-full px-2 py-0.5 text-[13px] font-bold capitalize", g.gap_level === "high" ? "bg-forest-50 text-forest-600" : "bg-gold-soft/15 text-[#8A5A12]")}>
                            {g.gap_level} gap
                          </span>
                        </div>
                        <p className="mt-1 text-[13px] leading-relaxed text-muted">{g.note}</p>
                      </div>
                    ))}
                    {result.gaps.length === 0 && <p className="text-[13px] text-muted">No clear supply gaps were detected.</p>}
                  </div>
                </div>

                <div className="card-surface">
                  <h2 className="flex items-center gap-2 font-display text-lg font-semibold text-heading">
                    <Database className="size-4 text-forest-500" /> Data provenance
                  </h2>
                  <p className="text-[13px] text-muted">Every figure carries its source and freshness</p>
                  <div className="mt-3 space-y-2">
                    {result.data_sources.map((s) => (
                      <div key={s.name} className="flex items-start gap-2.5 rounded-xl border border-[#EAF1EC] p-3">
                        <span className={cn("mt-0.5 grid size-7 shrink-0 place-items-center rounded-lg", s.live ? "bg-forest-50 text-forest-600" : "bg-gold-soft/15 text-[#8A5A12]")}>
                          {s.live ? <Globe2 className="size-3.5" /> : <Database className="size-3.5" />}
                        </span>
                        <div className="min-w-0">
                          <p className="text-xs font-bold text-ink">{s.name}</p>
                          <p className="text-[13px] text-muted">{s.freshness}</p>
                          <p className="text-[11px] text-muted">{s.used_for}</p>
                        </div>
                      </div>
                    ))}
                  </div>
                  <p className="mt-3 flex items-start gap-2 rounded-xl bg-gold-soft/10 p-3 text-[11px] leading-relaxed text-[#8A5A12]">
                    <AlertTriangle className="mt-0.5 size-3.5 shrink-0" />
                    AI planning estimates only. An absent map listing is not proof that no competitor or facility exists. Verify on the ground before investing.
                  </p>
                </div>
              </div>

              <div className="card-surface">
                <h2 className="flex items-center gap-2 font-display text-lg font-semibold text-heading">
                  <Store className="size-4 text-forest-500" /> Mapped competitors
                </h2>
                <div className="mt-3 overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead>
                      <tr className="border-b border-[#EAF1EC] text-[11px] uppercase tracking-wide text-muted">
                        <th className="py-2 pr-3 font-semibold">Name</th>
                        <th className="py-2 pr-3 font-semibold">Category</th>
                        <th className="py-2 pr-3 font-semibold">Distance</th>
                        <th className="py-2 font-semibold">Source</th>
                      </tr>
                    </thead>
                    <tbody>
                      {result.competitor_list.slice(0, 30).map((c) => (
                        <tr key={c.id} className="border-b border-[#F1F6F2] last:border-0">
                          <td className="py-2 pr-3 font-medium text-ink">{c.name}</td>
                          <td className="py-2 pr-3 capitalize text-muted">{c.category.replace(/_/g, " ")}</td>
                          <td className="py-2 pr-3 text-muted">{c.distance_km} km</td>
                          <td className="py-2 text-muted">{c.source}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {result.competitor_list.length === 0 && (
                    <p className="py-3 text-[13px] text-muted">No competitor listings were returned.</p>
                  )}
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  )
}

function AnalysisList({
  icon: Icon,
  title,
  items,
  tone,
}: {
  icon: typeof CheckCircle2
  title: string
  items: string[]
  tone: "forest" | "gold" | "slate"
}) {
  if (!items?.length) return null
  const tones = {
    forest: "text-forest-600",
    gold: "text-[#8A5A12]",
    slate: "text-[#475569]",
  }
  return (
    <div>
      <p className={cn("mb-1 flex items-center gap-1.5 text-xs font-bold", tones[tone])}>
        <Icon className="size-3.5" /> {title}
      </p>
      <ul className="space-y-1">
        {items.map((item, i) => (
          <li key={i} className="flex items-start gap-1.5 text-[13px] leading-relaxed text-body">
            <span className="mt-1.5 size-1 shrink-0 rounded-full bg-muted" />
            {item}
          </li>
        ))}
      </ul>
    </div>
  )
}

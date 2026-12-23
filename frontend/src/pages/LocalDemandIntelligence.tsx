import { useEffect, useMemo, useState } from "react"
import {
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  ClipboardList,
  Database,
  Globe2,
  Layers,
  Loader2,
  LocateFixed,
  MapPin,
  PlusCircle,
  RefreshCw,
  Search,
  ShieldCheck,
  Signal,
  Store,
  Target,
  TrendingUp,
  Users,
} from "lucide-react"
import toast from "react-hot-toast"
import { api, apiError } from "@/lib/api"
import { useAuth } from "@/contexts/AuthContext"
import type {
  DemandAnalysis,
  DemandCategorySignal,
  DemandIntegration,
  DemandOverview,
  DemandSummary,
  GeoPlace,
} from "@/lib/types"
import { cn, num, pct } from "@/lib/utils"
import { DemandMap } from "@/components/DemandMap"
import { ConfidenceBadge, EmptyState, PageHeader, StatCard } from "@/components/shared"

const RADII = [2, 5, 10]
const DEMAND_LEVELS = ["low", "medium", "high"] as const
const CURRENT_SOURCES = ["local", "nearby_town", "online", "not_applicable"] as const

function statusTone(status?: string): string {
  if (!status) return "bg-slate-100 text-slate-600"
  if (["ok", "ready", "configured"].includes(status)) return "bg-forest-50 text-forest-600"
  if (["disabled", "not_configured", "insufficient_data", "not_requested", "not_queried"].includes(status)) {
    return "bg-[#fdf3e2] text-[#8a5a12]"
  }
  return "bg-[#fdecea] text-[#c0392b]"
}

function opportunityTone(level?: string | null): string {
  if (level === "high") return "bg-forest-50 text-forest-600"
  if (level === "medium") return "bg-[#fdf3e2] text-[#8a5a12]"
  if (level === "low") return "bg-[#fdecea] text-[#c0392b]"
  return "bg-slate-100 text-slate-600"
}

function IntegrationCard({ item }: { item: DemandIntegration }) {
  return (
    <div className="rounded-xl border border-[#EAF1EC] p-3">
      <div className="flex items-start justify-between gap-2">
        <p className="text-xs font-bold text-ink">{item.name}</p>
        <span className={cn("rounded-full px-1.5 py-0.5 text-[10px] font-bold uppercase", statusTone(item.status))}>
          {item.status.replace(/_/g, " ")}
        </span>
      </div>
      <p className="mt-1.5 text-[11px] leading-relaxed text-muted">{item.detail ?? item.message ?? "No status detail."}</p>
    </div>
  )
}

function TrendBars({ analysis }: { analysis: DemandAnalysis }) {
  const points = analysis.trends.monthly_relative_interest ?? []
  if (analysis.trends.status !== "ok" || points.length === 0) {
    return (
      <div className="rounded-xl bg-canvas p-3 text-[12px] leading-relaxed text-muted">
        <p className="font-semibold text-ink">Google Trends: {analysis.trends.status.replace(/_/g, " ")}</p>
        <p className="mt-1">{analysis.trends.message ?? "Select a category to load relative regional interest."}</p>
      </div>
    )
  }
  return (
    <div>
      <div className="flex h-28 items-end gap-1 rounded-xl bg-canvas p-2">
        {points.map((point) => (
          <div key={point.month} className="group relative flex h-full flex-1 items-end">
            <div
              className="w-full rounded-t bg-forest-500/80 transition group-hover:bg-forest-600"
              style={{ height: `${Math.max(3, point.interest)}%` }}
            />
            <span className="pointer-events-none absolute -top-6 left-1/2 hidden -translate-x-1/2 whitespace-nowrap rounded bg-ink px-1.5 py-0.5 text-[10px] text-white group-hover:block">
              {point.month}: {point.interest}/100
            </span>
          </div>
        ))}
      </div>
      <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-muted">
        <span>
          {analysis.trends.geo_label ?? analysis.trends.geo} · {analysis.trends.keyword} · relative interest (0-100)
        </span>
        <span className="font-semibold capitalize">
          {analysis.trends.direction ?? "direction not available"}
          {analysis.trends.change_pct != null ? ` · ${analysis.trends.change_pct > 0 ? "+" : ""}${analysis.trends.change_pct}%` : ""}
        </span>
      </div>
    </div>
  )
}

function CategoryRow({
  row,
  active,
  onView,
}: {
  row: DemandCategorySignal
  active: boolean
  onView: () => void
}) {
  return (
    <div
      className={cn(
        "flex flex-col gap-2 rounded-xl border p-2.5 transition sm:flex-row sm:items-center sm:justify-between",
        active ? "border-forest-300 bg-forest-50/60" : "border-[#EAF1EC] hover:border-forest-200",
      )}
    >
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-1.5">
          <p className="truncate text-xs font-bold text-ink">{row.label}</p>
          <span className={cn("rounded-full px-1.5 py-0.5 text-[10px] font-bold uppercase", opportunityTone(row.opportunity_level))}>
            {row.opportunity_level ?? "no score"}
          </span>
          <span className="text-[10px] font-semibold uppercase text-muted">{row.data_status.replace(/_/g, " ")}</span>
        </div>
        <p className="mt-0.5 text-[11px] text-muted">
          {row.opportunity_score != null ? `Opportunity ${Math.round(row.opportunity_score)}/100` : "Insufficient demand signal"} ·{" "}
          {row.local_search_count != null ? `${row.local_search_count} local searches` : "local searches suppressed"} ·{" "}
          {row.competitor_count != null ? `${row.competitor_count} competitors` : "competitors unavailable"} ·{" "}
          {row.confidence} confidence
        </p>
      </div>
      <button type="button" onClick={onView} className="btn-secondary h-8 shrink-0 px-2.5 text-[11px]">
        View category
      </button>
    </div>
  )
}

export default function LocalDemandIntelligence() {
  const { user } = useAuth()
  const [overview, setOverview] = useState<DemandOverview | null>(null)
  const [result, setResult] = useState<DemandAnalysis | null>(null)
  const [history, setHistory] = useState<DemandSummary[]>([])
  const [loading, setLoading] = useState(false)
  const [surveyBusy, setSurveyBusy] = useState(false)
  const [eventBusy, setEventBusy] = useState(false)
  const [geoBusy, setGeoBusy] = useState(false)
  const [showHeatmap, setShowHeatmap] = useState(true)
  const [search, setSearch] = useState("")
  const [places, setPlaces] = useState<GeoPlace[]>([])
  const [searching, setSearching] = useState(false)
  const [survey, setSurvey] = useState({
    category: user?.profile?.preferred_category || "",
    demand_level: "medium" as (typeof DEMAND_LEVELS)[number],
    current_source: "local" as (typeof CURRENT_SOURCES)[number],
    consent: false,
  })
  const [form, setForm] = useState({
    state: user?.profile?.state || "",
    district: user?.profile?.district || "",
    taluk: user?.profile?.block || "",
    village: user?.profile?.village || "",
    latitude: user?.profile?.latitude ?? null,
    longitude: user?.profile?.longitude ?? null,
    radius_km: 5,
    category: user?.profile?.preferred_category || "",
    consent: false,
  })

  const update = <K extends keyof typeof form>(key: K, value: (typeof form)[K]) =>
    setForm((current) => ({ ...current, [key]: value }))

  const categoryOptions = overview?.categories ?? []

  const activeRow = useMemo(() => {
    if (!result) return null
    return result.selected_category ?? result.top_category
  }, [result])

  useEffect(() => {
    loadOverview()
    loadHistory()
    // Intentional mount-only load; the helpers are user-triggered elsewhere.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    const query = search.trim()
    if (query.length < 2) {
      setPlaces([])
      return
    }
    const timer = setTimeout(() => {
      setSearching(true)
      api
        .get<{ results: GeoPlace[] }>("/geospatial/search", { params: { q: query, limit: 6 } })
        .then((response) => setPlaces(response.data.results))
        .catch(() => setPlaces([]))
        .finally(() => setSearching(false))
    }, 350)
    return () => clearTimeout(timer)
  }, [search])

  function syncFormFromAnalysis(analysis: DemandAnalysis) {
    setForm((current) => ({
      ...current,
      state: analysis.location.state || current.state,
      district: analysis.location.district || current.district,
      taluk: analysis.location.taluk || current.taluk,
      village: analysis.location.village || current.village,
      latitude: analysis.location.latitude,
      longitude: analysis.location.longitude,
      radius_km: analysis.location.radius_km,
      category: analysis.category?.slug ?? current.category,
    }))
    if (analysis.category?.slug) {
      setSurvey((current) => ({ ...current, category: analysis.category?.slug ?? current.category }))
    }
  }

  async function loadOverview() {
    try {
      const { data } = await api.get<DemandOverview>("/demand/overview")
      setOverview(data)
      if (data.latest_analysis && !result) {
        setResult(data.latest_analysis)
        syncFormFromAnalysis(data.latest_analysis)
      }
    } catch {
      setOverview(null)
    }
  }

  async function loadHistory() {
    try {
      const { data } = await api.get<{ analyses: DemandSummary[] }>("/demand/analyses")
      setHistory(data.analyses)
    } catch {
      setHistory([])
    }
  }

  function pickPlace(place: GeoPlace) {
    setPlaces([])
    setSearch(place.name)
    setForm((current) => ({
      ...current,
      state: place.state || current.state,
      district: place.district || current.district,
      village: place.village || current.village,
      latitude: Number(place.latitude.toFixed(6)),
      longitude: Number(place.longitude.toFixed(6)),
    }))
  }

  function pickCoords(lat: number, lon: number) {
    setForm((current) => ({ ...current, latitude: lat, longitude: lon }))
    toast.success("Catchment centre moved to the selected point")
  }

  function useMyLocation() {
    if (!navigator.geolocation) {
      toast.error("Geolocation is not available in this browser")
      return
    }
    setGeoBusy(true)
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setForm((current) => ({
          ...current,
          latitude: Number(position.coords.latitude.toFixed(6)),
          longitude: Number(position.coords.longitude.toFixed(6)),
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

  async function executeAnalysis(categoryOverride?: string) {
    if (!form.consent) {
      toast.error("Please confirm consent to analyse this location")
      return
    }
    if (form.latitude == null && form.longitude == null && !form.village && !form.taluk && !form.district && !form.state) {
      toast.error("Search a village or pick a point on the map first")
      return
    }
    setLoading(true)
    try {
      const category = categoryOverride ?? (form.category || null)
      const { data } = await api.post<DemandAnalysis>("/demand/analyse", {
        ...form,
        category,
      })
      setResult(data)
      syncFormFromAnalysis(data)
      await Promise.all([loadHistory(), loadOverview()])
      toast.success("Local demand analysis ready")
    } catch (error) {
      toast.error(apiError(error))
    } finally {
      setLoading(false)
    }
  }

  async function openAnalysis(id: string) {
    setLoading(true)
    try {
      const { data } = await api.get<DemandAnalysis>(`/demand/analyses/${id}`)
      setResult(data)
      syncFormFromAnalysis(data)
    } catch (error) {
      toast.error(apiError(error))
    } finally {
      setLoading(false)
    }
  }

  async function recordSearchEvent() {
    if (!form.consent) {
      toast.error("Consent is required to record a de-identified category interest")
      return
    }
    if (!form.category) {
      toast.error("Select a business category first")
      return
    }
    setEventBusy(true)
    try {
      await api.post("/demand/search-events", {
        ...form,
        category: form.category,
        source: "internal_search",
      })
      await loadOverview()
      toast.success("De-identified category interest recorded")
    } catch (error) {
      toast.error(apiError(error))
    } finally {
      setEventBusy(false)
    }
  }

  async function submitSurvey(event: React.FormEvent) {
    event.preventDefault()
    if (!survey.consent) {
      toast.error("Consent is required to record a voluntary survey response")
      return
    }
    if (!survey.category) {
      toast.error("Select a business category first")
      return
    }
    setSurveyBusy(true)
    try {
      await api.post("/demand/surveys", {
        ...form,
        category: survey.category,
        demand_level: survey.demand_level,
        current_source: survey.current_source,
        consent: true,
      })
      await loadOverview()
      toast.success("Survey response recorded. It will appear once the privacy threshold is met.")
    } catch (error) {
      toast.error(apiError(error))
    } finally {
      setSurveyBusy(false)
    }
  }

  const top = activeRow
  const trendCategory = result?.selected_category ?? result?.top_category

  return (
    <div>
      <PageHeader
        eyebrow="Demand intelligence"
        title="Mobile Search & Local Demand Intelligence"
        description="Combine de-identified platform searches, voluntary local surveys, Google Trends relative interest, OpenStreetMap competitors and Earth Engine population to find underserved categories."
        icon={Signal}
        actions={
          <button type="button" onClick={() => { loadOverview(); loadHistory() }} className="btn-secondary">
            <RefreshCw className="size-4" /> Refresh
          </button>
        }
      />

      <div className="grid gap-5 xl:grid-cols-[380px_minmax(0,1fr)]">
        <div className="space-y-5">
          <form onSubmit={(event) => { event.preventDefault(); executeAnalysis() }} className="card-surface space-y-4">
            <div>
              <label className="field-label">Search village, town or district</label>
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
                <input
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="e.g. Devanahalli, Karnataka"
                  className="field-input pl-9"
                />
                {searching && <Loader2 className="absolute right-3 top-1/2 size-4 -translate-y-1/2 animate-spin text-muted" />}
              </div>
              {places.length > 0 && (
                <div className="mt-2 overflow-hidden rounded-xl border border-[#DCE6DF] bg-white shadow-sm">
                  {places.map((place, index) => (
                    <button
                      key={`${place.latitude}-${place.longitude}-${index}`}
                      type="button"
                      onClick={() => pickPlace(place)}
                      className="flex w-full items-start gap-2 border-b border-[#EAF1EC] px-3 py-2 text-left last:border-0 hover:bg-canvas"
                    >
                      <MapPin className="mt-0.5 size-3.5 shrink-0 text-forest-500" />
                      <span>
                        <span className="block text-xs font-bold text-ink">{place.name}</span>
                        <span className="block text-[11px] text-muted">{place.display_name}</span>
                      </span>
                    </button>
                  ))}
                </div>
              )}
              <p className="mt-1.5 text-[11px] text-muted">Live search via OpenStreetMap Nominatim.</p>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="field-label">State</label>
                <input value={form.state} onChange={(event) => update("state", event.target.value)} className="field-input" placeholder="Karnataka" />
              </div>
              <div>
                <label className="field-label">District</label>
                <input value={form.district} onChange={(event) => update("district", event.target.value)} className="field-input" placeholder="Bengaluru Rural" />
              </div>
              <div>
                <label className="field-label">Taluk / block</label>
                <input value={form.taluk} onChange={(event) => update("taluk", event.target.value)} className="field-input" placeholder="Optional" />
              </div>
              <div>
                <label className="field-label">Village</label>
                <input value={form.village} onChange={(event) => update("village", event.target.value)} className="field-input" placeholder="Optional" />
              </div>
            </div>

            <div>
              <div className="mb-1.5 flex items-center justify-between">
                <label className="field-label mb-0">Catchment radius</label>
                <span className="text-xs font-bold text-forest-600">{form.radius_km} km</span>
              </div>
              <div className="grid grid-cols-3 gap-1">
                {RADII.map((radius) => (
                  <button
                    key={radius}
                    type="button"
                    onClick={() => update("radius_km", radius)}
                    className={cn(
                      "rounded-lg border py-1.5 text-[11px] font-semibold transition",
                      form.radius_km === radius
                        ? "border-forest-500 bg-forest-500 text-white"
                        : "border-[#DCE6DF] bg-white text-ink hover:border-forest-300",
                    )}
                  >
                    {radius} km
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="field-label">Category focus</label>
              <select
                value={form.category}
                onChange={(event) => {
                  update("category", event.target.value)
                  setSurvey((current) => ({ ...current, category: event.target.value }))
                }}
                className="field-input"
              >
                <option value="">All categories (broad demand scan)</option>
                {categoryOptions.map((category) => (
                  <option key={category.slug} value={category.slug}>{category.label}</option>
                ))}
              </select>
              <p className="mt-1 text-[11px] text-muted">
                Google Trends and Google Places are queried only for the selected category to limit rate limits and billing.
              </p>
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
                  : "Search a place, use your location, or click the map after the first analysis."}
              </p>
            </div>

            <label className="flex items-start gap-2 rounded-xl border border-[#EAF1EC] p-3 text-[12px] leading-relaxed text-body">
              <input
                type="checkbox"
                checked={form.consent}
                onChange={(event) => update("consent", event.target.checked)}
                className="mt-0.5 size-4 accent-forest-500"
              />
              <span>
                I consent to analyse this location. Analysis history stores my account id and location;
                search events contain no user id, IP address or free-text query. Survey responses contain
                only structured demand fields.
              </span>
            </label>

            <button type="submit" disabled={loading} className="btn-primary h-11 w-full">
              {loading ? (
                <><Loader2 className="size-4 animate-spin" /> Analysing demand…</>
              ) : (
                <><Target className="size-4" /> Analyse local demand</>
              )}
            </button>
            <p className="text-center text-[11px] leading-relaxed text-muted">
              No demo search volumes, population or competitors are generated. Unavailable sources
              are shown as explicit integration statuses.
            </p>
          </form>

          <div className="card-surface space-y-3">
            <h2 className="flex items-center gap-2 font-display text-sm font-semibold text-heading">
              <ClipboardList className="size-4 text-forest-500" /> Add local evidence
            </h2>
            <p className="text-[12px] leading-relaxed text-muted">
              Evidence is aggregated. Location-level counts below {overview?.privacy.min_group_size ?? 5} are suppressed.
            </p>
            <button type="button" onClick={recordSearchEvent} disabled={eventBusy || !form.category} className="btn-secondary h-9 w-full">
              {eventBusy ? <Loader2 className="size-4 animate-spin" /> : <PlusCircle className="size-4" />}
              Log de-identified interest in selected category
            </button>
            <form onSubmit={submitSurvey} className="space-y-2 border-t border-[#EAF1EC] pt-3">
              <div className="grid grid-cols-2 gap-2">
                <select
                  value={survey.demand_level}
                  onChange={(event) => setSurvey((current) => ({ ...current, demand_level: event.target.value as typeof current.demand_level }))}
                  className="field-input"
                >
                  {DEMAND_LEVELS.map((level) => <option key={level} value={level}>{level} demand</option>)}
                </select>
                <select
                  value={survey.current_source}
                  onChange={(event) => setSurvey((current) => ({ ...current, current_source: event.target.value as typeof current.current_source }))}
                  className="field-input"
                >
                  {CURRENT_SOURCES.map((source) => <option key={source} value={source}>{source.replace(/_/g, " ")}</option>)}
                </select>
              </div>
              <label className="flex items-start gap-2 text-[11px] leading-relaxed text-muted">
                <input
                  type="checkbox"
                  checked={survey.consent}
                  onChange={(event) => setSurvey((current) => ({ ...current, consent: event.target.checked }))}
                  className="mt-0.5 size-3.5 accent-forest-500"
                />
                I consent to submit this voluntary, structured survey response.
              </label>
              <button type="submit" disabled={surveyBusy || !survey.category} className="btn-secondary h-9 w-full">
                {surveyBusy ? <Loader2 className="size-4 animate-spin" /> : <ClipboardList className="size-4" />}
                Submit demand survey
              </button>
            </form>
          </div>

          <div className="card-surface">
            <div className="mb-2 flex items-center justify-between">
              <h2 className="flex items-center gap-2 font-display text-sm font-semibold text-heading">
                <Layers className="size-4 text-forest-500" /> Saved analyses
              </h2>
              <button onClick={loadHistory} className="text-muted hover:text-forest-600" aria-label="Refresh history">
                <RefreshCw className="size-3.5" />
              </button>
            </div>
            {history.length === 0 ? (
              <p className="py-3 text-[13px] text-muted">No saved demand analyses yet.</p>
            ) : (
              <div className="max-h-64 space-y-1.5 overflow-y-auto pr-1">
                {history.map((row) => (
                  <button
                    key={row.id}
                    type="button"
                    onClick={() => openAnalysis(row.id)}
                    className={cn(
                      "w-full rounded-xl border px-2.5 py-2 text-left transition",
                      result?.id === row.id ? "border-forest-300 bg-forest-50/50" : "border-[#EAF1EC] hover:border-forest-200",
                    )}
                  >
                    <p className="truncate text-xs font-bold text-ink">
                      {row.category?.replace(/_/g, " ") || row.top_category?.replace(/_/g, " ") || "Broad demand scan"}
                    </p>
                    <p className="text-[11px] text-muted">
                      {row.location.district || row.location.state || "Location"} · {row.location.radius_km} km ·{" "}
                      {row.top_opportunity_score != null ? `score ${Math.round(row.top_opportunity_score)}` : "no score"} · {row.confidence}
                    </p>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="space-y-5">
          {!result ? (
            <div className="space-y-5">
              <div className="card-surface">
                <EmptyState
                  icon={BarChart3}
                  title="Map local demand before choosing a business"
                  description="Choose a village or catchment, set consent and run a demand scan. The engine will show relative demand signals, modelled opportunity and explicit integration status — never fabricated search volumes."
                />
                <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                  {[
                    { icon: Search, text: "De-identified platform searches" },
                    { icon: ClipboardList, text: "Voluntary local surveys" },
                    { icon: TrendingUp, text: "Google Trends relative interest" },
                    { icon: Store, text: "OpenStreetMap competitors" },
                  ].map((item) => (
                    <div key={item.text} className="flex items-center gap-2 rounded-xl border border-[#EAF1EC] p-3 text-xs font-semibold text-ink">
                      <item.icon className="size-4 text-forest-500" /> {item.text}
                    </div>
                  ))}
                </div>
              </div>

              {overview && (
                <div className="grid gap-5 lg:grid-cols-2">
                  <div className="card-surface">
                    <h2 className="flex items-center gap-2 font-display text-sm font-semibold text-heading">
                      <Database className="size-4 text-forest-500" /> Platform demand window
                    </h2>
                    <div className="mt-3 grid grid-cols-2 gap-3">
                      <StatCard label="Search events" value={num(overview.platform.total_search_events)} icon={Search} hint={`last ${overview.platform.window_days} days`} />
                      <StatCard label="Survey responses" value={num(overview.platform.total_survey_responses)} icon={ClipboardList} accent="gold" hint="voluntary, consent-based" />
                    </div>
                    <div className="mt-3 space-y-1.5">
                      {overview.platform.categories.slice(0, 6).map((category) => (
                        <div key={category.slug} className="flex items-center justify-between text-[12px]">
                          <span className="text-body">{category.label}</span>
                          <span className="font-semibold text-ink">{category.searches} · {pct(category.share_pct)}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                  <div className="card-surface">
                    <h2 className="flex items-center gap-2 font-display text-sm font-semibold text-heading">
                      <Globe2 className="size-4 text-forest-500" /> Integration status
                    </h2>
                    <div className="mt-3 space-y-2">
                      {overview.integrations.map((item) => <IntegrationCard key={item.name} item={item} />)}
                    </div>
                  </div>
                </div>
              )}
            </div>
          ) : (
            <>
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                <StatCard
                  label="Top opportunity"
                  value={top?.opportunity_score != null ? `${Math.round(top.opportunity_score)}` : "—"}
                  icon={Target}
                  accent="emerald"
                  hint={top ? `${top.label} · ${top.opportunity_level ?? "no score"}` : "no scored category yet"}
                />
                <StatCard
                  label="Relative demand"
                  value={top?.demand_score != null ? `${Math.round(top.demand_score)}` : "—"}
                  icon={TrendingUp}
                  hint="0-100 modelled relative index"
                />
                <StatCard
                  label="Population"
                  value={result.population.status === "ok" ? num(result.population.population) : "—"}
                  icon={Users}
                  hint={result.population.status === "ok" ? `${num(result.population.population_density_per_sq_km)} / km²` : result.population.status.replace(/_/g, " ")}
                />
                <StatCard
                  label="Competitors"
                  value={result.competitors.total != null ? num(result.competitors.total) : "—"}
                  icon={Store}
                  accent="slate"
                  hint={result.competitors.status === "ok" ? `${result.location.radius_km} km OSM sweep` : result.competitors.status.replace(/_/g, " ")}
                />
              </div>

              <div className="card-surface">
                <div className="mb-3 flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h2 className="flex items-center gap-2 font-display text-lg font-semibold text-heading">
                      <MapPin className="size-4 text-forest-500" /> {result.location.label || "Demand catchment"}
                    </h2>
                    <p className="text-[13px] text-muted">
                      {result.location.radius_km} km · {result.location.coordinate_source} ·{" "}
                      {result.competitors.total ?? "no"} competitor listings
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <ConfidenceBadge demo={result.is_demo} confidence={result.methodology.confidence} />
                    <button
                      type="button"
                      onClick={() => setShowHeatmap((value) => !value)}
                      className={cn(
                        "rounded-lg border px-2.5 py-1 text-[11px] font-bold transition",
                        showHeatmap ? "border-forest-500 bg-forest-50 text-forest-600" : "border-[#DCE6DF] text-muted",
                      )}
                    >
                      Modelled heatmap
                    </button>
                  </div>
                </div>
                <DemandMap analysis={result} showHeatmap={showHeatmap} onPick={pickCoords} />
                <p className="mt-2 text-[11px] text-muted">{result.map.demand_heatmap.note}</p>
              </div>

              <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_360px]">
                <div className="card-surface">
                  <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h2 className="flex items-center gap-2 font-display text-lg font-semibold text-heading">
                        <Target className="size-4 text-forest-500" /> Opportunity ranking
                      </h2>
                      <p className="text-[12px] text-muted">Scored only when a demand signal exists. Suppressed counts stay hidden.</p>
                    </div>
                  </div>
                  <div className="max-h-[430px] space-y-1.5 overflow-y-auto pr-1">
                    {result.categories.map((row) => (
                      <CategoryRow
                        key={row.slug}
                        row={row}
                        active={(result.selected_category ?? result.top_category)?.slug === row.slug}
                        onView={() => executeAnalysis(row.slug)}
                      />
                    ))}
                  </div>
                </div>

                <div className="card-surface space-y-3">
                  <h2 className="flex items-center gap-2 font-display text-lg font-semibold text-heading">
                    <AlertTriangle className="size-4 text-forest-500" /> Demand details
                  </h2>
                  {top ? (
                    <>
                      <div className="rounded-xl bg-canvas p-3">
                        <div className="flex items-center justify-between gap-2">
                          <p className="text-sm font-bold text-ink">{top.label}</p>
                          <span className={cn("rounded-full px-2 py-0.5 text-[10px] font-bold uppercase", opportunityTone(top.opportunity_level))}>
                            {top.opportunity_level ?? "no score"}
                          </span>
                        </div>
                        <p className="mt-1 text-[12px] leading-relaxed text-body">{top.recommended_action}</p>
                        <div className="mt-2 grid grid-cols-2 gap-2 text-[11px] text-muted">
                          <span>Demand: <strong className="text-ink">{top.demand_score != null ? `${Math.round(top.demand_score)}/100` : "—"}</strong></span>
                          <span>Competitors: <strong className="text-ink">{top.competitor_count ?? "—"}</strong></span>
                          <span>Local searches: <strong className="text-ink">{top.local_search_count ?? "suppressed"}</strong></span>
                          <span>Surveys: <strong className="text-ink">{top.survey_count ?? "suppressed"}</strong></span>
                        </div>
                      </div>
                      <div>
                        <p className="mb-1.5 text-xs font-bold text-ink">Why this score</p>
                        <ul className="space-y-1">
                          {top.reasons.map((reason) => (
                            <li key={reason} className="flex items-start gap-1.5 text-[12px] leading-relaxed text-body">
                              <CheckCircle2 className="mt-0.5 size-3.5 shrink-0 text-forest-500" /> {reason}
                            </li>
                          ))}
                        </ul>
                      </div>
                      <div>
                        <p className="mb-1.5 text-xs font-bold text-ink">Google Trends · relative interest</p>
                        <TrendBars analysis={result} />
                      </div>
                      {trendCategory?.trend_direction && (
                        <p className="text-[11px] text-muted">
                          Regional direction: <strong className="text-ink capitalize">{trendCategory.trend_direction}</strong>
                          {result.trends.state_rank ? ` · state rank ${result.trends.state_rank}` : ""}
                        </p>
                      )}
                      {result.trends.related_queries?.rising?.length ? (
                        <div>
                          <p className="mb-1 text-xs font-bold text-ink">Related rising queries</p>
                          <div className="flex flex-wrap gap-1">
                            {result.trends.related_queries.rising.slice(0, 5).map((item) => (
                              <span key={item.query} className="rounded-lg bg-canvas px-2 py-1 text-[11px] text-body">{item.query}</span>
                            ))}
                          </div>
                        </div>
                      ) : null}
                    </>
                  ) : (
                    <div className="rounded-xl bg-canvas p-3 text-[12px] leading-relaxed text-muted">
                      No category has enough local search, survey or trend signal to score yet. Add voluntary surveys or select a
                      category to load Google Trends relative interest.
                    </div>
                  )}
                </div>
              </div>

              {(result.alternatives ?? []).length > 0 && (
                <div className="card-surface">
                  <h2 className="flex items-center gap-2 font-display text-sm font-semibold text-heading">
                    <MapPin className="size-4 text-forest-500" /> Candidate micro-locations
                  </h2>
                  <p className="mt-1 text-[12px] text-muted">
                    Modelled alternatives inside the catchment. Validate access, footfall and customer demand on the ground before using them.
                  </p>
                  <div className="mt-3 grid gap-2 sm:grid-cols-3">
                    {(result.alternatives ?? []).map((point, index) => (
                      <button
                        key={`${point.latitude}-${point.longitude}-${index}`}
                        type="button"
                        onClick={() => {
                          setForm((current) => ({ ...current, latitude: point.latitude, longitude: point.longitude }))
                          toast.success("Candidate point moved onto the catchment centre")
                        }}
                        className="rounded-xl border border-[#EAF1EC] p-3 text-left transition hover:border-forest-300 hover:bg-forest-50/40"
                      >
                        <p className="text-xs font-bold text-ink">Candidate {index + 1}</p>
                        <p className="mt-0.5 text-[11px] text-muted">{point.label}</p>
                        <p className="mt-1 text-[12px] font-semibold text-forest-600">
                          {point.opportunity_score != null ? `${Math.round(point.opportunity_score)}/100 opportunity` : "No score"}
                        </p>
                        <p className="text-[11px] text-muted">
                          {point.nearby_competitors != null ? `${point.nearby_competitors} nearby competitors` : "competitor data unavailable"}
                        </p>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              <div className="grid gap-5 lg:grid-cols-2">
                <div className="card-surface">
                  <h2 className="flex items-center gap-2 font-display text-sm font-semibold text-heading">
                    <Database className="size-4 text-forest-500" /> Local demand evidence
                  </h2>
                  <div className="mt-3 grid grid-cols-2 gap-3">
                    <div className="rounded-xl border border-[#EAF1EC] p-3">
                      <p className="text-[10px] uppercase tracking-wide text-muted">Local searches</p>
                      <p className="mt-1 font-display text-xl font-semibold text-heading">
                        {result.searches.local_available ? num(result.searches.local_total) : "Suppressed"}
                      </p>
                      <p className="text-[11px] text-muted">
                        {result.searches.local_available
                          ? `last ${result.searches.window_days} days`
                          : `below privacy threshold of ${result.searches.min_group_size}`}
                      </p>
                    </div>
                    <div className="rounded-xl border border-[#EAF1EC] p-3">
                      <p className="text-[10px] uppercase tracking-wide text-muted">Local surveys</p>
                      <p className="mt-1 font-display text-xl font-semibold text-heading">
                        {result.surveys.local_available ? num(result.surveys.local_total) : "Suppressed"}
                      </p>
                      <p className="text-[11px] text-muted">
                        {result.surveys.local_available
                          ? `average demand index ${result.surveys.average_demand_index ?? "—"}/100`
                          : `below privacy threshold of ${result.surveys.min_group_size}`}
                      </p>
                    </div>
                  </div>
                  <div className="mt-3 flex items-start gap-2 rounded-xl bg-canvas p-3 text-[11px] leading-relaxed text-muted">
                    <ShieldCheck className="mt-0.5 size-4 shrink-0 text-forest-500" />
                    <span>{result.privacy.note}</span>
                  </div>
                  <p className="mt-2 text-[11px] text-muted">
                    Platform-wide: {num(result.searches.global_total)} de-identified search events in the window.
                    Local consent-based survey responses:{" "}
                    {result.surveys.local_available ? num(result.surveys.local_total) : "suppressed"}.
                  </p>
                </div>

                <div className="card-surface">
                  <h2 className="flex items-center gap-2 font-display text-sm font-semibold text-heading">
                    <Globe2 className="size-4 text-forest-500" /> Source status & competitors
                  </h2>
                  <div className="mt-3 grid gap-2 sm:grid-cols-2">
                    {result.integration_status.map((item) => <IntegrationCard key={item.name} item={item} />)}
                  </div>
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {result.competitors.businesses.slice(0, 12).map((business, index) => (
                      <span key={`${business.name}-${index}`} className="rounded-lg bg-canvas px-2 py-1 text-[11px] font-medium text-body">
                        {business.name}
                        {business.distance_km != null ? ` · ${business.distance_km} km` : ""}
                      </span>
                    ))}
                    {result.competitors.businesses.length === 0 && (
                      <span className="text-[12px] text-muted">
                        {result.competitors.status === "ok"
                          ? "No competitor listings returned for this radius."
                          : "Competitor source unavailable; no competitor count is claimed."}
                      </span>
                    )}
                  </div>
                </div>
              </div>

              <div className="card-surface">
                <h2 className="flex items-center gap-2 font-display text-sm font-semibold text-heading">
                  <ShieldCheck className="size-4 text-forest-500" /> Methodology & privacy
                </h2>
                <div className="mt-3 grid gap-3 lg:grid-cols-3">
                  <div className="rounded-xl border border-[#EAF1EC] p-3">
                    <p className="text-xs font-bold text-ink">Opportunity score</p>
                    <p className="mt-1 text-[11px] leading-relaxed text-muted">{result.methodology.opportunity_formula}</p>
                  </div>
                  <div className="rounded-xl border border-[#EAF1EC] p-3">
                    <p className="text-xs font-bold text-ink">Demand signals</p>
                    <p className="mt-1 text-[11px] leading-relaxed text-muted">{result.methodology.demand_signals}</p>
                  </div>
                  <div className="rounded-xl border border-[#EAF1EC] p-3">
                    <p className="text-xs font-bold text-ink">Privacy guardrails</p>
                    <p className="mt-1 text-[11px] leading-relaxed text-muted">
                      No names, phone numbers, individual search histories or telecom data. Minimum group size{" "}
                      {result.privacy.min_group_size}; small location cells are suppressed.
                    </p>
                  </div>
                </div>
                <p className="mt-3 text-[11px] leading-relaxed text-muted">
                  {result.methodology.note} Google Trends values are relative interest, not absolute search volumes.
                </p>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  )
}

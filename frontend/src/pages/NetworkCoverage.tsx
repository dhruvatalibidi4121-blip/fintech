import { useState } from "react"
import { AlertTriangle, Gauge, Loader2, LocateFixed, PhoneCall, RadioTower, Signal, Store, Users, Wifi } from "lucide-react"
import toast from "react-hot-toast"
import { api, apiError } from "@/lib/api"
import { useAuth } from "@/contexts/AuthContext"
import { hourLabel, parseCoordinates, runSpeedTest, STATUS_COLORS, type CoverageResult, type SourceTag, type TowerStatus, type VillageCells } from "@/lib/network"
import { cn, num } from "@/lib/utils"
import { EmptyState, PageHeader, StatCard } from "@/components/shared"
import { NetworkMap } from "@/components/NetworkMap"
import { NetworkHow } from "@/components/NetworkHow"
import { PeoplePanel } from "@/components/PeoplePanel"
import { TraiPanel } from "@/components/TraiPanel"
import { VillageCellsPanel } from "@/components/VillageCellsPanel"

const RADII = [2, 3, 4, 5]

const TAGS: Record<SourceTag, { label: string; className: string }> = {
  live: { label: "Live", className: "bg-[#e8f5ee] text-[#0d6b3e] ring-[#bfe3cf]" },
  real: { label: "Real (not live)", className: "bg-sky-50 text-sky-700 ring-sky-200" },
  estimated: { label: "Estimated", className: "bg-slate-100 text-slate-700 ring-slate-300" },
  demo: { label: "Demo", className: "bg-[#fdf3e2] text-[#8a5a12] ring-[#e8c98f]" },
}

function Tag({ tag }: { tag: SourceTag }) {
  return <span className={cn("inline-flex shrink-0 rounded-full px-2 py-0.5 text-xs font-bold ring-1", TAGS[tag].className)}>{TAGS[tag].label}</span>
}

function StatusLabel({ status }: { status: TowerStatus }) {
  return (
    <span className="inline-flex items-center gap-1.5 font-semibold capitalize text-ink">
      <span className="size-2.5 rounded-full" style={{ background: STATUS_COLORS[status] }} /> {status}
    </span>
  )
}

function SpeedTest() {
  const [reading, setReading] = useState<{ mbps: number; latencyMs: number; at: string } | null>(null)
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)

  async function start() {
    setBusy(true)
    setError("")
    try {
      const r = await runSpeedTest()
      setReading({ ...r, at: new Date().toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" }) })
    } catch {
      setReading(null)
      setError("The speed test could not finish. Check your connection and try again.")
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card-surface">
      <div className="flex items-center justify-between gap-2">
        <h2 className="font-display text-lg font-semibold text-heading">Your speed right now</h2>
        <Tag tag="live" />
      </div>
      <p className="mt-1 text-[13px] text-muted">Tests this device where you are now, not the village you searched for. Turn off Wi-Fi to test mobile data. Uses up to 11 MB.</p>
      <div aria-live="polite" className="mt-3">
        {reading && (
          <p className="text-sm text-body">
            <strong className="font-display text-2xl text-ink">{reading.mbps < 10 ? reading.mbps.toFixed(1) : Math.round(reading.mbps)} Mbps</strong> download, {Math.round(reading.latencyMs)} ms delay, at {reading.at}
          </p>
        )}
        {error && <p className="text-sm font-semibold text-[#C0392B]">{error}</p>}
      </div>
      <button type="button" onClick={start} disabled={busy} className="btn-secondary mt-3">
        {busy ? <Loader2 className="size-4 animate-spin" /> : <Gauge className="size-4" />} {busy ? "Testing…" : reading ? "Test again" : "Start speed test"}
      </button>
    </section>
  )
}

function DayChart({ result, hour, onHour }: { result: CoverageResult; hour: number; onHour: (h: number) => void }) {
  const [metric, setMetric] = useState<"data_mbps" | "calls">("data_mbps")
  const max = Math.max(1, ...result.hourly.map((h) => h[metric]))
  const show = (v: number) => (metric === "calls" ? `${num(v)} calls` : `${num(v)} Mbps`)
  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="font-display text-lg font-semibold text-heading">Through the day</h2>
          <p className="text-[13px] text-muted">{hourLabel(hour)}: <strong className="text-ink">{show(result.hourly[hour][metric])}</strong>. Pick a bar to see that hour on the map.</p>
        </div>
        <div className="flex gap-1">
          {([["data_mbps", "Internet"], ["calls", "Calls"]] as const).map(([key, label]) => (
            <button key={key} type="button" aria-pressed={metric === key} onClick={() => setMetric(key)} className={cn("rounded-lg border px-3 py-1.5 text-xs font-semibold", metric === key ? "border-forest-500 bg-forest-500 text-white" : "border-[#dce6df] text-body hover:bg-forest-50")}>{label}</button>
          ))}
        </div>
      </div>
      <div className="mt-3 flex h-36 items-end gap-0.5 sm:gap-1">
        {result.hourly.map((h) => (
          <button
            key={h.hour}
            type="button"
            aria-label={`${hourLabel(h.hour)}, ${show(h[metric])}`}
            aria-pressed={h.hour === hour}
            title={`${hourLabel(h.hour)}: ${show(h[metric])}`}
            onClick={() => onHour(h.hour)}
            className="group flex h-full min-w-0 flex-1 items-end"
          >
            <span className={cn("w-full rounded-t transition-colors", h.hour === hour ? "bg-forest-500" : "bg-forest-200 group-hover:bg-forest-300")} style={{ height: `${Math.max(2, (100 * h[metric]) / max)}%` }} />
          </button>
        ))}
      </div>
      <div className="mt-1 flex justify-between text-xs text-muted">
        {[0, 6, 12, 18, 23].map((h) => <span key={h}>{hourLabel(h)}</span>)}
      </div>
    </div>
  )
}

export default function NetworkCoverage() {
  const { user } = useAuth()
  const [form, setForm] = useState({
    state: user?.profile?.state || "Karnataka",
    district: user?.profile?.district || "",
    block: user?.profile?.block || "",
    village: user?.profile?.village || "",
  })
  const [radius, setRadius] = useState(4)
  const [coords, setCoords] = useState<{ latitude: number; longitude: number } | null>(null)
  const [coordText, setCoordText] = useState("")
  const [locating, setLocating] = useState(false)
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<CoverageResult | null>(null)
  const [hour, setHour] = useState(0)
  const [selected, setSelected] = useState<string | null>(null)
  const [showAllRanges, setShowAllRanges] = useState(false)

  function edit(key: keyof typeof form, value: string) {
    setForm((f) => ({ ...f, [key]: value }))
    setCoords(null) // the old position no longer belongs to this place
    setCoordText("")
  }

  function editCoordinates(text: string) {
    setCoordText(text)
    setCoords(parseCoordinates(text))
  }

  function locate() {
    if (!navigator.geolocation) {
      toast.error("Your browser cannot share its location")
      return
    }
    setLocating(true)
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        editCoordinates(`${pos.coords.latitude.toFixed(5)}, ${pos.coords.longitude.toFixed(5)}`)
        setLocating(false)
      },
      () => {
        setLocating(false)
        toast.error("Could not get your location. The village name will be used instead.")
      },
      { enableHighAccuracy: true, timeout: 8000 },
    )
  }

  function fillFrom(v: VillageCells, district: string, state: string) {
    setForm({ state, district, block: v.taluk, village: v.village })
    editCoordinates(`${v.latitude}, ${v.longitude}`)
    window.scrollTo({ top: 0, behavior: "smooth" })
    toast.success(`${v.village} is in the form. Choose Check coverage.`)
  }

  async function run(e: React.FormEvent) {
    e.preventDefault()
    if (coordText.trim() && !coords) {
      toast.error("Coordinates should look like 12.41, 76.82 and be in India")
      return
    }
    setLoading(true)
    try {
      const { data } = await api.post<CoverageResult>("/network/coverage", { ...form, ...coords, radius_km: radius })
      setResult(data)
      setHour(data.busy_hour)
      setSelected(data.centre.tower ?? data.towers[0].id)
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setLoading(false)
    }
  }

  const fields: { key: keyof typeof form; label: string; required: boolean }[] = [
    { key: "state", label: "State", required: true },
    { key: "district", label: "District", required: true },
    { key: "block", label: "Block / Taluk", required: false },
    { key: "village", label: "Village", required: true },
  ]
  const counts = { normal: 0, busy: 0, overloaded: 0 }
  result?.towers.forEach((t) => { counts[t.hours[hour].status] += 1 })

  return (
    <div className="space-y-6">
      <PageHeader
        icon={RadioTower}
        title="Network Coverage"
        description="See how far nearby mobile towers reach, how many calls and how much internet they carry, and whether the network can support your business."
      />

      <div className="grid gap-5 lg:grid-cols-[320px_minmax(0,1fr)]">
        <div className="space-y-5">
          <form onSubmit={run} className="card-surface space-y-4">
            {fields.map((f) => (
              <div key={f.key}>
                <label htmlFor={`net-${f.key}`} className="field-label">{f.label}{f.required ? " *" : ""}</label>
                <input id={`net-${f.key}`} required={f.required} maxLength={80} value={form[f.key]} onChange={(e) => edit(f.key, e.target.value)} className="field-input" />
              </div>
            ))}
            <fieldset>
              <legend className="field-label">Radius</legend>
              <div className="flex gap-1">
                {RADII.map((r) => (
                  <button key={r} type="button" aria-pressed={radius === r} onClick={() => setRadius(r)} className={cn("flex-1 rounded-lg border py-1.5 text-xs font-semibold", radius === r ? "border-forest-500 bg-forest-500 text-white" : "border-[#dce6df] text-body hover:bg-forest-50")}>{r} km</button>
                ))}
              </div>
            </fieldset>
            <div className="rounded-xl bg-canvas p-3 text-[13px] text-muted">
              <button type="button" onClick={locate} disabled={locating} className="flex items-center gap-1.5 font-bold text-forest-600 hover:underline">
                {locating ? <Loader2 className="size-3.5 animate-spin" /> : <LocateFixed className="size-3.5" />} Use my location
              </button>
              <label htmlFor="net-coords" className="mt-3 block font-semibold text-ink">Or paste map coordinates</label>
              <input id="net-coords" value={coordText} onChange={(e) => editCoordinates(e.target.value)} placeholder="12.41, 76.82" className="field-input mt-1" />
              <p className="mt-1">Optional. The village name is used otherwise.</p>
            </div>
            <button type="submit" disabled={loading} className="btn-primary h-11 w-full">
              {loading ? <><Loader2 className="size-4 animate-spin" /> Checking towers…</> : <><Signal className="size-4" /> Check coverage</>}
            </button>
          </form>
          <SpeedTest />
        </div>

        <div className="min-w-0 space-y-5">
          {!result ? (
            <EmptyState icon={RadioTower} title="No village checked yet" description="Enter a village and choose Check coverage to see its towers, their range and how busy they get." />
          ) : (
            <>
              {result.place.problem && (
                <div className="flex items-start gap-2 rounded-xl border border-gold-soft/30 bg-gold-soft/10 p-3 text-sm text-[#8A5A12]">
                  <AlertTriangle className="mt-0.5 size-4 shrink-0" />
                  <span><strong>{result.place.problem}.</strong> For the right place, find the village in Google Maps, right-click it, copy the two numbers and paste them in the form.</span>
                </div>
              )}

              {result.is_demo && (
                <div className="flex items-start gap-2 rounded-xl border border-gold-soft/30 bg-gold-soft/10 p-3 text-sm text-[#8A5A12]">
                  <AlertTriangle className="mt-0.5 size-4 shrink-0" />
                  <span><strong>Demo towers.</strong> {result.sources[0].note}</span>
                </div>
              )}

              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                <StatCard label="Towers" value={result.towers.length} icon={RadioTower} hint={result.is_demo ? "made up for the demo" : `about ${result.expected_towers} expected here`} />
                <StatCard label="Usable signal" value={`${Math.round(result.coverage.strong + result.coverage.weak)}%`} icon={Users} accent="emerald" hint={`of ${num(result.population)} people`} />
                <StatCard label="Calls" value={num(result.hourly[hour].calls)} icon={PhoneCall} accent="gold" hint={`per hour at ${hourLabel(hour)}`} />
                <StatCard label="Internet" value={`${num(result.hourly[hour].data_mbps)} Mbps`} icon={Wifi} accent="slate" hint={`in use at ${hourLabel(hour)}`} />
              </div>

              {result.map_share_pct < 100 && (
                <p className="rounded-xl border border-[#DCE6DF] bg-white p-3 text-sm text-body">
                  The map lists {result.towers.length} of about {result.expected_towers} towers expected for this population. So calls and internet use are counted for {result.map_share_pct}% of the people in range, and areas shown without signal may be served by unlisted towers.
                </p>
              )}

              <section className="card-surface space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="font-display text-lg font-semibold text-heading">{result.place.village}, {result.place.district}</h2>
                    <p className="text-[13px] text-muted">Tower load at {hourLabel(hour)}. Pick a tower to see its range.</p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button type="button" onClick={() => setHour(result.current_hour)} className="btn-secondary">Current hour</button>
                    <button type="button" onClick={() => setHour(result.busy_hour)} className="btn-secondary">Busiest hour</button>
                  </div>
                </div>
                <NetworkMap
                  lat={result.place.latitude}
                  lon={result.place.longitude}
                  radiusKm={result.place.radius_km}
                  towers={result.towers}
                  weakSpots={result.weak_spots}
                  hour={hour}
                  selected={selected}
                  showAllRanges={showAllRanges}
                  onSelect={setSelected}
                />
                <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-[13px] text-body">
                  {(["normal", "busy", "overloaded"] as const).map((s) => <span key={s} className="flex items-center gap-1"><StatusLabel status={s} /> {counts[s]}</span>)}
                  <span className="flex items-center gap-1.5"><span className="size-2.5 rounded-full bg-slate-400" /> Weak signal</span>
                  <span className="flex items-center gap-1.5"><span className="size-2.5 rounded-full bg-slate-600" /> No usable signal</span>
                  <label className="ml-auto flex items-center gap-1.5 font-semibold">
                    <input type="checkbox" checked={showAllRanges} onChange={(e) => setShowAllRanges(e.target.checked)} className="accent-[#087653]" /> Show every range
                  </label>
                </div>
                <DayChart result={result} hour={hour} onHour={setHour} />
              </section>

              <section className="card-surface flex items-start gap-3">
                <span className={cn("grid size-10 shrink-0 place-items-center rounded-xl", result.insight.level === "good" ? "bg-forest-50 text-forest-600" : result.insight.level === "fair" ? "bg-[#fdf3e2] text-[#8a5a12]" : "bg-[#fdecea] text-[#c0392b]")}><Store className="size-5" /></span>
                <div>
                  <h2 className="font-display text-lg font-semibold text-heading">Network for a business here: <span className="capitalize">{result.insight.level}</span></h2>
                  <p className="mt-1 text-sm text-body">{result.insight.text}</p>
                </div>
              </section>

              <PeoplePanel result={result} hour={hour} selected={selected} onSelect={setSelected} />

              <TraiPanel trai={result.trai} village={result.place.village} />

              <section className="card-surface">
                <h2 className="font-display text-lg font-semibold text-heading">Towers at {hourLabel(hour)}</h2>
                <div className="mt-3 max-h-96 overflow-auto">
                  <table className="w-full whitespace-nowrap text-left text-sm">
                    <thead className="sticky top-0 bg-white text-[13px] text-muted">
                      <tr>{["Tower", "Type", "Distance", "Range", "People served", "Using now", "Calls/hour", "Internet load", "Speed", "Status"].map((h) => <th key={h} className="px-2 py-2 font-semibold">{h}</th>)}</tr>
                    </thead>
                    <tbody>
                      {result.towers.map((t) => {
                        const now = t.hours[hour]
                        return (
                          <tr key={t.id} className={cn("border-t border-[#EAF1EC]", selected === t.id && "bg-forest-50")}>
                            <td className="px-2 py-2"><button type="button" aria-pressed={selected === t.id} onClick={() => setSelected(t.id)} className="font-bold text-forest-600 hover:underline">{t.id}</button></td>
                            <td className="px-2">{t.technologies.join(", ")}</td>
                            <td className="px-2">{t.distance_km} km</td>
                            <td className="px-2">{t.range_km} km</td>
                            <td className="px-2">{num(t.people)}</td>
                            <td className="px-2">{num(now.on_calls + now.online)}</td>
                            <td className="px-2">{num(now.calls_per_hour)}</td>
                            <td className="px-2">{Math.round(now.load_pct)}%</td>
                            <td className="px-2">{now.speed_mbps} Mbps</td>
                            <td className="px-2"><StatusLabel status={now.status} /></td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              </section>

              <section className="card-surface">
                <h2 className="font-display text-lg font-semibold text-heading">Where the numbers come from</h2>
                <ul className="mt-2 divide-y divide-[#EAF1EC]">
                  {result.sources.map((s) => (
                    <li key={s.name} className="flex flex-col gap-1 py-3 sm:flex-row sm:gap-4">
                      <div className="flex items-start justify-between gap-2 sm:w-64 sm:shrink-0"><p className="text-sm font-bold text-ink">{s.name}</p><Tag tag={s.tag} /></div>
                      <div className="min-w-0 text-[13px] text-body"><p className="font-semibold">{s.source}</p><p className="text-muted">{s.note}</p></div>
                    </li>
                  ))}
                </ul>
              </section>

              <NetworkHow result={result} />
            </>
          )}
        </div>
      </div>

      <VillageCellsPanel onUse={fillFrom} />
    </div>
  )
}

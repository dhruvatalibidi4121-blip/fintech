export type SourceTag = "live" | "real" | "estimated" | "demo"
export type Potential = "high" | "medium" | "low"
export type TowerStatus = "normal" | "busy" | "overloaded"

export interface TowerHour {
  calls_per_hour: number
  erlangs: number
  on_calls: number
  online: number
  data_mbps: number
  load_pct: number
  blocking_pct: number
  speed_mbps: number
  status: TowerStatus
}

export interface NetworkTower {
  id: string
  latitude: number
  longitude: number
  distance_km: number
  technologies: string[]
  cells: number
  range_km: number
  people: number
  capacity_mbps: number
  channels: number
  people_near: number
  shops_near: number
  potential: Potential
  hours: TowerHour[]
}

export interface WeakSpot {
  latitude: number
  longitude: number
  level: "weak" | "none"
}

export interface SignedTower {
  id: string
  status: TowerStatus
  people: number
  calls_per_hour: number
  data_mbps: number
  load_pct: number
  blocking_pct: number
}

interface Schedule {
  timeline: string[]
  avg_wait_call: number
  avg_wait_data: number
}

interface QualityValues {
  downtime_pct: number
  call_setup_pct: number
  call_drop_pct: number
  packet_drop_pct: number
  latency_ms: number
}

export interface CoverageResult {
  place: { village: string; district: string; state: string; latitude: number; longitude: number; radius_km: number; area_type: string; problem: string }
  is_demo: boolean
  population: number
  map_share_pct: number
  expected_towers: number
  coverage: { strong: number; weak: number; none: number }
  weak_spots: WeakSpot[]
  towers: NetworkTower[]
  people: { near_km: number; average_near: number; shaped: boolean; shops_known: boolean; problem: string; population_known: boolean }
  hourly: { hour: number; calls: number; data_mbps: number }[]
  busy_hour: number
  current_hour: number
  centre: { tower: string | null; signal_margin_db: number; slowest_speed_mbps: number | null }
  insight: { level: "good" | "fair" | "poor"; text: string }
  sources: { name: string; tag: SourceTag; source: string; note: string; updated?: string | null }[]
  trai: {
    area: string | null
    covers: boolean
    phones_per_100: number
    internet_per_100: number
    call_minutes: number
    data_gb: number
    national: string[]
    operators: { operator: string; subscribers: number; share_pct: number }[]
    quality: ({ operator: string } & QualityValues)[]
    quality_limits: QualityValues
    speeds: { period: string; rows: { operator: string; median_mbps: number; tests: number }[] } | null
    speed_note: string
    reports: Record<"usage" | "operators", { name: string; url: string }>
    anubhav_url: string
  }
  signature: { value: string; towers: SignedTower[] }
  how: {
    path_loss: { rows: { technology: string; freq_mhz: number; min_signal_dbm: number; loss_1km_db: number; range_km: number }[] }
    erlang: { tower: string; erlangs: number; channels: number; blocking_pct: number; channels_2g: number; blocking_2g_pct: number }
    bandwidth: { tower: string; demand_mbps: number; capacity_mbps: number; load_pct: number; speed_mbps: number }
    threads: { workers: number; rows: number; points: number; threads_seen: number; towers: number }
    mutex: { updates: number; people_counted: number }
    semaphore: { limit: number; threads: number; tiles: number; peak: number; from_cache: boolean }
    cache: { hits: number; misses: number; stored: number; capacity: number; used: boolean }
    scheduling: { tower: string; priority_rr: Schedule; fcfs: Schedule }
  }
}

export interface VillageCells {
  id: number
  village: string
  taluk: string
  latitude: number
  longitude: number
  people_1km: number
  cells_1km: number
  cells_3km: number
  cells_5km: number
  networks_5km: number
}

export interface VillageCellsResult {
  district: string
  state: string
  villages: VillageCells[]
  sources: { name: string; source: string; note: string }[]
}

export const STATUS_COLORS: Record<TowerStatus, string> = {
  normal: "#087653",
  busy: "#B7791F",
  overloaded: "#C0392B",
}

/** Reads "12.41, 76.82" as copied from a map. Returns null if it is not a place in India. */
export function parseCoordinates(text: string): { latitude: number; longitude: number } | null {
  const match = text.trim().match(/^\(?\s*(\d{1,2}(?:\.\d+)?)\s*,\s*(\d{1,3}(?:\.\d+)?)\s*\)?$/)
  if (!match) return null
  const latitude = Number(match[1])
  const longitude = Number(match[2])
  return latitude >= 6 && latitude <= 38 && longitude >= 67 && longitude <= 98 ? { latitude, longitude } : null
}

export function hourLabel(hour: number): string {
  const h = hour % 12 || 12
  return `${h} ${hour < 12 ? "AM" : "PM"}`
}

const SPEED_URL = "https://speed.cloudflare.com/__down"
const MAX_TEST_SECONDS = 12

async function timedDownload(bytes: number, signal: AbortSignal): Promise<number> {
  const start = performance.now()
  const res = await fetch(`${SPEED_URL}?bytes=${bytes}&t=${Date.now()}`, { cache: "no-store", signal })
  if (!res.ok) throw new Error("Speed test server refused the request")
  const body = await res.arrayBuffer()
  if (body.byteLength < bytes) throw new Error("Speed test download was cut short")
  return performance.now() - start
}

/** Measures this device's real connection. Downloads at most 11 MB. */
export async function runSpeedTest(): Promise<{ mbps: number; latencyMs: number }> {
  const abort = new AbortController()
  const timer = setTimeout(() => abort.abort(), MAX_TEST_SECONDS * 1000)
  let mbps: number | null = null
  let latencyMs = 0
  try {
    await timedDownload(0, abort.signal) // opens the connection; not counted
    const pings: number[] = []
    for (let i = 0; i < 5; i++) pings.push(await timedDownload(0, abort.signal))
    latencyMs = pings.sort((a, b) => a - b)[2]
    for (const bytes of [200_000, 1_000_000, 10_000_000]) {
      const ms = await timedDownload(bytes, abort.signal)
      mbps = (bytes * 8) / 1000 / Math.max(1, ms - latencyMs)
      if (ms > 2000) break // slow link: this reading is long enough, so save data
    }
  } catch (err) {
    if (mbps === null) throw err // a later, larger download may fail; keep the earlier reading
  } finally {
    clearTimeout(timer)
  }
  return { mbps: mbps ?? 0, latencyMs }
}

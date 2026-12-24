import { useState, type ReactNode } from "react"
import { ShieldAlert, ShieldCheck } from "lucide-react"
import { api, apiError } from "@/lib/api"
import type { CoverageResult } from "@/lib/network"
import { cn, num } from "@/lib/utils"

function Concept({ subject, title, children }: { subject: "CNS" | "OS"; title: string; children: ReactNode }) {
  return (
    <div className="min-w-0 rounded-xl border border-[#EAF1EC] p-4">
      <div className="mb-2 flex items-center gap-2">
        <span className={cn("rounded-md px-1.5 py-0.5 text-xs font-bold", subject === "CNS" ? "bg-sky-50 text-sky-700" : "bg-forest-50 text-forest-600")}>{subject}</span>
        <h3 className="text-sm font-bold text-ink">{title}</h3>
      </div>
      <div className="space-y-2 text-[13px] leading-relaxed text-body">{children}</div>
    </div>
  )
}

const DATA_SHADES = ["#a7d5c1", "#72b99e", "#3a9a78", "#087653", "#054c36"]

function Timeline({ label, slots }: { label: string; slots: string[] }) {
  return (
    <div>
      <p className="mb-1 font-semibold text-ink">{label}</p>
      <div className="flex gap-px">
        {slots.map((s, i) => {
          const isCall = s.startsWith("C")
          const shade = Number(s.slice(1)) - 1
          return (
            <span
              key={i}
              className="grid h-7 min-w-0 flex-1 place-items-center overflow-hidden rounded-sm text-[9px] font-bold sm:text-[11px]"
              style={{ background: s === "idle" ? "#e2e8f0" : isCall ? "#C0392B" : DATA_SHADES[shade % 5], color: isCall || shade >= 3 ? "#fff" : "#18352b" }}
            >
              {s === "idle" ? "" : s}
            </span>
          )
        })}
      </div>
    </div>
  )
}

function TamperCheck({ signature }: { signature: CoverageResult["signature"] }) {
  const [state, setState] = useState<{ valid: boolean; text: string } | null>(null)
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)

  async function check(tamper: boolean) {
    setBusy(true)
    setError("")
    const first = signature.towers[0]
    const towers = tamper ? [{ ...first, people: first.people + 100 }, ...signature.towers.slice(1)] : signature.towers
    try {
      const { data } = await api.post<{ valid: boolean }>("/network/verify", { towers, signature: signature.value })
      setState({
        valid: data.valid,
        text: data.valid ? "Signature matches. Nothing was changed." : tamper ? `Tampering found. Tower ${first.id}'s people count was changed by 100.` : "Signature does not match these results.",
      })
    } catch (err) {
      setState(null)
      setError(apiError(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <p>The server signs the tower results with a secret key. If anyone edits a number, the signature no longer matches.</p>
      <p className="truncate rounded-lg bg-canvas px-2 py-1 font-mono text-xs" title={signature.value}>{signature.value}</p>
      <div className="flex flex-wrap gap-2">
        <button type="button" disabled={busy} onClick={() => check(false)} className="btn-secondary">Check results</button>
        <button type="button" disabled={busy} onClick={() => check(true)} className="btn-secondary">Change a number, then check</button>
      </div>
      <div aria-live="polite">
        {state && (
          <p className={cn("flex items-center gap-1.5 font-semibold", state.valid ? "text-forest-600" : "text-[#C0392B]")}>
            {state.valid ? <ShieldCheck className="size-4 shrink-0" /> : <ShieldAlert className="size-4 shrink-0" />} {state.text}
          </p>
        )}
        {error && <p className="font-semibold text-[#C0392B]">{error}</p>}
      </div>
    </>
  )
}

export function NetworkHow({ result }: { result: CoverageResult }) {
  const { path_loss, erlang, bandwidth, threads, mutex, semaphore, cache, scheduling } = result.how
  return (
    <section className="card-surface">
      <h2 className="font-display text-lg font-semibold text-heading">How it works</h2>
      <p className="text-[13px] text-muted">The CNS and OS concepts behind this result, with the numbers from this run.</p>
      <div className="mt-4 grid gap-4 xl:grid-cols-2">
        <Concept subject="CNS" title="Signal path loss (Okumura-Hata)">
          <p>Signal weakens with distance. A tower's range ends where it drops to the minimum usable level.</p>
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead><tr className="text-muted"><th className="py-1 pr-2 font-semibold">Type</th><th className="pr-2 font-semibold">Band</th><th className="pr-2 font-semibold">Loss at 1 km</th><th className="pr-2 font-semibold">Minimum</th><th className="font-semibold">Range</th></tr></thead>
              <tbody>
                {path_loss.rows.map((r) => (
                  <tr key={r.technology} className="border-t border-[#EAF1EC]"><td className="py-1 pr-2 font-bold text-ink">{r.technology}</td><td className="pr-2">{r.freq_mhz} MHz</td><td className="pr-2">{r.loss_1km_db} dB</td><td className="pr-2">{r.min_signal_dbm} dBm</td><td>{r.range_km} km</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </Concept>

        <Concept subject="CNS" title="Call blocking (Erlang B)">
          <p>Finds the chance that a new call fails because every voice channel is in use.</p>
          <p>Tower {erlang.tower} at its busiest calling hour carries <strong>{erlang.erlangs} Erlangs</strong>, or about {Math.round(erlang.erlangs)} calls at once.</p>
          <p>With its {erlang.channels} channels, <strong>{erlang.blocking_pct}%</strong> of calls are blocked. If the same calls had only one 2G cell with {erlang.channels_2g} channels, it would be <strong>{erlang.blocking_2g_pct}%</strong>.</p>
        </Concept>

        <Concept subject="CNS" title="Bandwidth sharing and congestion">
          <p>People using the internet share the tower's capacity, so each person's speed falls as the load rises.</p>
          <p>Tower {bandwidth.tower} at the busiest hour: <strong>{bandwidth.demand_mbps} Mbps</strong> needed out of {bandwidth.capacity_mbps} Mbps. That is {bandwidth.load_pct}% load, leaving about <strong>{bandwidth.speed_mbps} Mbps</strong> per person.</p>
        </Concept>

        <Concept subject="CNS" title="Tamper detection (HMAC-SHA256)">
          <TamperCheck key={result.signature.value} signature={result.signature} />
        </Concept>

        <Concept subject="OS" title="Priority and round-robin scheduling">
          <p>A small example sized by tower {scheduling.tower}'s load. Calls (C) interrupt data. Data users (D) then take turns, one slot each.</p>
          <Timeline label="Calls first, then round robin" slots={scheduling.priority_rr.timeline} />
          <Timeline label="First come, first served" slots={scheduling.fcfs.timeline} />
          <p>Average call wait: <strong>{scheduling.priority_rr.avg_wait_call} slots</strong> instead of {scheduling.fcfs.avg_wait_call}. The cost is a longer data wait: {scheduling.priority_rr.avg_wait_data} instead of {scheduling.fcfs.avg_wait_data}.</p>
        </Concept>

        <Concept subject="OS" title="Threads and mutex">
          <p>A pool of {threads.workers} threads checked {num(threads.points)} points on the map and then worked out {threads.towers} towers. This run used {threads.threads_seen}.</p>
          <p>They all add to the same totals. A mutex lets one thread update at a time, so no update is lost: <strong>{num(mutex.updates)} updates, {num(mutex.people_counted)} people counted</strong>, which should equal the population of {num(result.population)}.</p>
        </Concept>

        <Concept subject="OS" title="Semaphore">
          <p>OpenCelliD allows searches of up to 4 sq km, so the area is split into tiles. {semaphore.threads} threads want to fetch them, but a semaphore lets only {semaphore.limit} connect at once.</p>
          <p className="font-semibold text-ink">
            {semaphore.tiles > 0
              ? `${semaphore.tiles} tiles, with at most ${semaphore.peak} requests at once${semaphore.from_cache ? " (from the earlier fetch, now cached)" : ""}.`
              : "Not needed this time, because OpenCelliD was not used for this result."}
          </p>
        </Concept>

        <Concept subject="OS" title="LRU cache">
          <p>Real tower results are kept for a day. When the cache is full, the least recently used village is removed, like LRU page replacement.</p>
          <p className="font-semibold text-ink">{cache.used ? "These towers came from the cache." : "These towers were not in the cache."}</p>
          <p>Since the server started: {cache.hits} hits, {cache.misses} misses, {cache.stored} of {cache.capacity} places used.</p>
        </Concept>
      </div>
    </section>
  )
}

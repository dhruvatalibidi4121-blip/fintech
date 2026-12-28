import { ExternalLink } from "lucide-react"
import type { CoverageResult } from "@/lib/network"
import { num } from "@/lib/utils"

const OPERATOR_COLORS: Record<string, string> = {
  Airtel: "#C0392B",
  Jio: "#1D4E89",
  Vi: "#B7791F",
  BSNL: "#087653",
  Others: "#64748b",
}

function Bar({ label, value, share, color, detail }: { label: string; value: string; share: number; color: string; detail: string }) {
  return (
    <li>
      <div className="flex items-baseline justify-between gap-2 text-sm">
        <span className="font-bold text-ink">{label}</span>
        <span className="font-semibold text-ink">{value}</span>
      </div>
      <div className="mt-1 h-2 overflow-hidden rounded-full bg-[#eaf1ec]">
        <div className="h-full rounded-full" style={{ width: `${share}%`, background: color }} />
      </div>
      <p className="mt-0.5 text-xs text-muted">{detail}</p>
    </li>
  )
}

function Source({ href, children }: { href: string; children: string }) {
  return (
    <a href={href} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs font-semibold text-forest-600 hover:underline">
      {children} <ExternalLink className="size-3 shrink-0" />
    </a>
  )
}

export function TraiPanel({ trai, village }: { trai: CoverageResult["trai"]; village: string }) {
  const [first, second] = trai.operators
  const limits = trai.quality_limits
  const fastest = trai.speeds ? Math.max(...trai.speeds.rows.map((r) => r.median_mbps), 0.1) : 1
  const facts = [
    { value: num(trai.phones_per_100), label: "mobile connections per 100 people", key: "connections" },
    { value: num(trai.internet_per_100), label: "internet users per 100 people", key: "internet users" },
    { value: `${num(trai.call_minutes)} min`, label: "calls per user a month", key: "call minutes" },
    { value: `${trai.data_gb} GB`, label: "data per user a month", key: "data" },
  ]
  return (
    <section className="card-surface space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="font-display text-lg font-semibold text-heading">TRAI data{trai.area ? ` for ${trai.area}` : ""}</h2>
          <p className="text-[13px] text-muted">
            Official figures for the whole telecom area, not only {village}.{trai.covers ? " TRAI groups some neighbouring states together." : ""}
          </p>
        </div>
        <a href={trai.anubhav_url} target="_blank" rel="noreferrer" className="btn-secondary">
          Tests near you on TRAI's map <ExternalLink className="size-4" />
        </a>
      </div>

      <div>
        <dl className="grid grid-cols-2 gap-3 xl:grid-cols-4">
          {facts.map((f) => (
            <div key={f.key} className="flex flex-col-reverse justify-end rounded-xl bg-canvas p-3">
              <dt className="text-xs text-muted">{f.label}{f.key === "data" || trai.national.includes(f.key) ? " (all India)" : ""}</dt>
              <dd className="font-display text-xl font-bold text-ink">{f.value}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-2 text-[13px] text-body">These set the calls and internet load for every tower on this page.</p>
        <Source href={trai.reports.usage.url}>{trai.reports.usage.name}</Source>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <div>
          <h3 className="text-sm font-bold text-ink">Share of SIMs by operator</h3>
          {first && second ? (
            <>
              <ul className="mt-2 space-y-3">
                {trai.operators.map((o) => (
                  <Bar key={o.operator} label={o.operator} value={`${o.share_pct}%`} share={o.share_pct} color={OPERATOR_COLORS[o.operator]} detail={`${num(o.subscribers)} SIMs`} />
                ))}
              </ul>
              <p className="my-2 text-[13px] text-body">Check {first.operator} and {second.operator} signal at your shop first. The counts include SIMs inside machines such as smart meters. Airtel has 61% of those across India, so its share among people is probably lower.</p>
              <Source href={trai.reports.operators.url}>{trai.reports.operators.name}</Source>
            </>
          ) : <p className="mt-2 text-[13px] text-muted">TRAI has no matching area for this state. Check its spelling.</p>}
        </div>
        <div>
          <h3 className="text-sm font-bold text-ink">Speeds measured by users (TRAI MySpeed)</h3>
          {trai.speeds ? (
            <>
              <ul className="mt-2 space-y-3">
                {trai.speeds.rows.map((r) => (
                  <Bar key={r.operator} label={r.operator} value={`${r.median_mbps} Mbps`} share={(100 * r.median_mbps) / fastest} color={OPERATOR_COLORS[r.operator]} detail={`Typical 4G download from ${num(r.tests)} tests`} />
                ))}
              </ul>
              <p className="mt-2 text-[13px] text-body">Tests from {trai.speeds.period}, the latest open data found. Current speeds may differ.</p>
            </>
          ) : <p className="mt-2 text-[13px] text-muted">{trai.speed_note}</p>}
        </div>
      </div>

      <div>
        <h3 className="text-sm font-bold text-ink">Service quality, Sep 2026</h3>
        {trai.quality.length > 0 ? (
          <div className="mt-2 overflow-x-auto">
            <table className="w-full whitespace-nowrap text-left text-sm">
              <thead className="text-[13px] text-muted">
                <tr>{["Operator", "Downtime", "Calls connected", "Calls dropped", "Data packets lost", "Delay"].map((h) => <th key={h} className="px-2 py-2 font-semibold">{h}</th>)}</tr>
              </thead>
              <tbody>
                {trai.quality.map((q) => (
                  <tr key={q.operator} className="border-t border-[#EAF1EC]">
                    <td className="px-2 py-2 font-bold text-ink">{q.operator}</td>
                    <td className="px-2">{q.downtime_pct}%</td>
                    <td className="px-2">{q.call_setup_pct}%</td>
                    <td className="px-2">{q.call_drop_pct}%</td>
                    <td className="px-2">{q.packet_drop_pct}%</td>
                    <td className="px-2">{q.latency_ms} ms</td>
                  </tr>
                ))}
                <tr className="border-t border-[#EAF1EC] bg-canvas text-muted">
                  <td className="px-2 py-2 font-semibold">TRAI limit</td>
                  <td className="px-2">{limits.downtime_pct}% or less</td>
                  <td className="px-2">{limits.call_setup_pct}% or more</td>
                  <td className="px-2">{limits.call_drop_pct}% or less</td>
                  <td className="px-2">{limits.packet_drop_pct}% or less</td>
                  <td className="px-2">{limits.latency_ms} ms or less</td>
                </tr>
              </tbody>
            </table>
          </div>
        ) : <p className="mt-2 text-[13px] text-muted">Added for Karnataka only so far.</p>}
      </div>
    </section>
  )
}

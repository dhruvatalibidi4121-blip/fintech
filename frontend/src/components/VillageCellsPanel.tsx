import { useEffect, useMemo, useState } from "react"
import { Loader2, Search } from "lucide-react"
import { CircleMarker, MapContainer, TileLayer, Tooltip, useMap } from "react-leaflet"
import { api, apiError } from "@/lib/api"
import type { VillageCells, VillageCellsResult } from "@/lib/network"
import { cn, num } from "@/lib/utils"

const NONE = "#C0392B"
const SOME = "#087653"
const LIST_SIZE = 50

function Focus({ rows, selected }: { rows: VillageCells[]; selected: VillageCells | null }) {
  const map = useMap()
  useEffect(() => {
    if (selected) map.setView([selected.latitude, selected.longitude], 13)
    else if (rows.length) map.fitBounds(rows.map((v): [number, number] => [v.latitude, v.longitude]), { padding: [20, 20], maxZoom: 13 })
  }, [rows, selected, map])
  return null
}

export function VillageCellsPanel({ onUse }: { onUse: (village: VillageCells, district: string, state: string) => void }) {
  const [data, setData] = useState<VillageCellsResult | null>(null)
  const [error, setError] = useState("")
  const [taluk, setTaluk] = useState("")
  const [search, setSearch] = useState("")
  const [gapsOnly, setGapsOnly] = useState(false)
  const [selectedId, setSelectedId] = useState<number | null>(null)

  useEffect(() => {
    api.get<VillageCellsResult>("/network/villages").then((r) => setData(r.data)).catch((err) => setError(apiError(err)))
  }, [])

  const taluks = useMemo(() => [...new Set(data?.villages.map((v) => v.taluk))].sort(), [data])
  const rows = useMemo(() => {
    const text = search.trim().toLowerCase()
    return (data?.villages ?? [])
      .filter((v) => (!taluk || v.taluk === taluk) && (!gapsOnly || v.cells_3km === 0) && v.village.toLowerCase().includes(text))
      .sort((a, b) => b.people_1km - a.people_1km)
  }, [data, taluk, search, gapsOnly])

  if (error) return <section className="card-surface text-sm text-body"><strong>Village data could not be loaded.</strong> {error}</section>
  if (!data) return <section className="card-surface flex items-center gap-2 text-sm text-muted"><Loader2 className="size-4 animate-spin" /> Loading villages…</section>

  const selected = rows.find((v) => v.id === selectedId) ?? null
  const gaps = rows.filter((v) => v.cells_3km === 0).length

  return (
    <section className="card-surface space-y-4">
      <div>
        <h2 className="font-display text-lg font-semibold text-heading">People and recorded cells in {data.district} district</h2>
        <p className="text-[13px] text-muted">Estimated people within 1 km of each village, and the mobile cells phone users recorded nearby up to 2023.</p>
      </div>

      <div className="flex flex-wrap items-end gap-3">
        <div>
          <label htmlFor="cells-taluk" className="field-label">Taluk</label>
          <select id="cells-taluk" value={taluk} onChange={(e) => setTaluk(e.target.value)} className="field-input">
            <option value="">All taluks</option>
            {taluks.map((t) => <option key={t}>{t}</option>)}
          </select>
        </div>
        <div className="min-w-48 flex-1">
          <label htmlFor="cells-search" className="field-label">Village</label>
          <div className="relative">
            <Search className="pointer-events-none absolute right-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
            <input id="cells-search" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search by name" className="field-input" />
          </div>
        </div>
        <label className="flex items-center gap-2 py-2.5 text-sm font-semibold text-body">
          <input type="checkbox" checked={gapsOnly} onChange={(e) => setGapsOnly(e.target.checked)} className="accent-[#087653]" /> Only villages with no recorded cell within 3 km
        </label>
      </div>

      <p aria-live="polite" className="text-sm text-body">
        <strong className="text-ink">{num(rows.length)}</strong> {rows.length === 1 ? "village" : "villages"}, <strong className="text-ink">{num(gaps)}</strong> with no recorded cell within 3 km.
      </p>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="min-w-0 space-y-2">
          <div className="isolate h-[440px] overflow-hidden rounded-2xl border border-[#DCE6DF] bg-[#e8efe9]">
            <MapContainer center={[12.6, 76.8]} zoom={10} preferCanvas scrollWheelZoom={false} className="h-full w-full">
              <TileLayer
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
                maxZoom={19}
              />
              <Focus rows={rows} selected={selected} />
              {rows.map((v) => (
                <CircleMarker
                  key={v.id}
                  center={[v.latitude, v.longitude]}
                  radius={Math.min(12, 3 + v.people_1km / 1000) + (v.id === selectedId ? 4 : 0)}
                  eventHandlers={{ click: () => setSelectedId(v.id) }}
                  pathOptions={{ color: v.id === selectedId ? "#18352b" : "#ffffff", weight: v.id === selectedId ? 3 : 1, fillColor: v.cells_3km === 0 ? NONE : SOME, fillOpacity: 0.85 }}
                >
                  <Tooltip>{v.village}, {v.taluk}: about {num(v.people_1km)} people, {num(v.cells_3km)} cells within 3 km</Tooltip>
                </CircleMarker>
              ))}
            </MapContainer>
          </div>
          <div className="flex flex-wrap gap-x-4 gap-y-1 text-[13px] text-body">
            <span className="flex items-center gap-1.5"><span className="size-2.5 rounded-full" style={{ background: SOME }} /> Recorded cell within 3 km</span>
            <span className="flex items-center gap-1.5"><span className="size-2.5 rounded-full" style={{ background: NONE }} /> None recorded</span>
            <span>Bigger dot: more people</span>
          </div>
        </div>

        <div className="min-w-0 space-y-3">
          {selected && (
            <div className="rounded-xl bg-forest-50 p-3 text-sm text-body">
              <p className="font-bold text-ink">{selected.village}, {selected.taluk}</p>
              <p>About {num(selected.people_1km)} people within 1 km. Recorded cells: {num(selected.cells_1km)} within 1 km, {num(selected.cells_3km)} within 3 km and {num(selected.cells_5km)} within 5 km, from {num(selected.networks_5km)} network {selected.networks_5km === 1 ? "code" : "codes"}.</p>
              <div className="mt-2 flex flex-wrap gap-2">
                <button type="button" onClick={() => onUse(selected, data.district, data.state)} className="btn-secondary">Use in the form above</button>
                <button type="button" onClick={() => setSelectedId(null)} className="btn-secondary">Clear</button>
              </div>
            </div>
          )}
          {rows.length === 0 ? (
            <p className="rounded-xl bg-canvas p-4 text-sm text-body">No village matches. Try a shorter name or choose All taluks.</p>
          ) : (
            <div className="max-h-[440px] overflow-auto">
              <table className="w-full text-left text-sm">
                <thead className="sticky top-0 bg-white text-[13px] text-muted">
                  <tr><th className="px-2 py-2 font-semibold">Village</th><th className="px-2 py-2 text-right font-semibold">People, 1 km</th><th className="px-2 py-2 text-right font-semibold">Cells, 3 km</th><th className="px-2 py-2 text-right font-semibold">Cells, 5 km</th></tr>
                </thead>
                <tbody>
                  {rows.slice(0, LIST_SIZE).map((v) => (
                    <tr key={v.id} className={cn("border-t border-[#EAF1EC]", v.id === selectedId && "bg-forest-50")}>
                      <td className="px-2 py-2"><button type="button" aria-pressed={v.id === selectedId} onClick={() => setSelectedId(v.id)} className="text-left font-bold text-forest-600 hover:underline">{v.village}</button><span className="block text-xs text-muted">{v.taluk}</span></td>
                      <td className="px-2 text-right tabular-nums">{num(v.people_1km)}</td>
                      <td className="px-2 text-right tabular-nums">{num(v.cells_3km)}</td>
                      <td className="px-2 text-right tabular-nums">{num(v.cells_5km)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {rows.length > LIST_SIZE && <p className="p-2 text-[13px] text-muted">Showing the {LIST_SIZE} with the most people. Search or pick a taluk to see others.</p>}
            </div>
          )}
        </div>
      </div>

      <p className="rounded-xl bg-[#fdf3e2] p-3 text-sm text-[#8a5a12]">
        <strong>No recorded cell does not mean no signal.</strong> It means nobody sent in a record, so check on the ground. Circles of nearby villages overlap, so do not add their people together.
      </p>
      <ul className="space-y-1 text-[13px] text-muted">
        {data.sources.map((s) => <li key={s.name}><strong className="text-body">{s.name}:</strong> {s.source}. {s.note}</li>)}
      </ul>
    </section>
  )
}

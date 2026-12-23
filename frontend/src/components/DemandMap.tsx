import { useEffect, useState } from "react"
import {
  Circle,
  CircleMarker,
  LayersControl,
  MapContainer,
  Popup,
  TileLayer,
  Tooltip,
  useMap,
  useMapEvents,
} from "react-leaflet"
import type { DemandAnalysis } from "@/lib/types"

const categoryColors: Record<string, string> = {
  grocery: "#C0392B",
  pharmacy: "#dc2626",
  restaurant: "#d97706",
  medical_clinic: "#b91c1c",
  fertilizer: "#087653",
  agri_equipment: "#4d7c0f",
  mobile_repair: "#0891b2",
  electronics: "#2563eb",
  clothing: "#7c3aed",
  bakery: "#b45309",
  education: "#2f6db5",
  banking: "#0f766e",
  hardware: "#64748b",
  dairy: "#0369a1",
}

function scoreColor(score: number): string {
  if (score >= 70) return "#087653"
  if (score >= 45) return "#d69e2e"
  return "#c0392b"
}

function FitBounds({ center, radiusKm }: { center: [number, number]; radiusKm: number }) {
  const map = useMap()
  useEffect(() => {
    const delta = radiusKm / 111
    map.fitBounds(
      [
        [center[0] - delta, center[1] - delta],
        [center[0] + delta, center[1] + delta],
      ],
      { padding: [24, 24] },
    )
  }, [center, radiusKm, map])
  return null
}

function InvalidateSize() {
  const map = useMap()
  useEffect(() => {
    const timer = setTimeout(() => map.invalidateSize(), 120)
    return () => clearTimeout(timer)
  }, [map])
  return null
}

function ClickHandler({ onPick }: { onPick?: (lat: number, lon: number) => void }) {
  useMapEvents({
    click(event) {
      onPick?.(Number(event.latlng.lat.toFixed(6)), Number(event.latlng.lng.toFixed(6)))
    },
  })
  return null
}

export function DemandMap({
  analysis,
  showHeatmap = true,
  onPick,
  className = "h-[460px]",
}: {
  analysis: DemandAnalysis | null
  showHeatmap?: boolean
  onPick?: (lat: number, lon: number) => void
  className?: string
}) {
  const [ready, setReady] = useState(false)
  useEffect(() => setReady(true), [])

  const center = analysis?.map.center
  const pos: [number, number] = [
    Number(center?.latitude) || 20.5937,
    Number(center?.longitude) || 78.9629,
  ]
  const radiusKm = analysis?.map.radius_km ?? 5
  const heatmap = analysis?.map.demand_heatmap
  const competitors = analysis?.map.competitors

  return (
    <div className={`relative overflow-hidden rounded-2xl border border-[#DCE6DF] bg-[#e8efe9] ${className}`}>
      {!ready ? (
        <div className="grid h-full place-items-center text-sm text-muted">Loading map…</div>
      ) : (
        <MapContainer center={pos} zoom={13} scrollWheelZoom className="h-full w-full">
          <LayersControl position="topright">
            <LayersControl.BaseLayer checked name="Street map">
              <TileLayer
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
                maxZoom={19}
              />
            </LayersControl.BaseLayer>
            <LayersControl.BaseLayer name="Terrain">
              <TileLayer
                url="https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png"
                attribution='Map data &copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>, style &copy; <a href="https://opentopomap.org">OpenTopoMap</a>'
                maxZoom={17}
              />
            </LayersControl.BaseLayer>
            <LayersControl.BaseLayer name="Satellite">
              <TileLayer
                url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
                attribution="Tiles &copy; Esri"
                maxZoom={19}
              />
            </LayersControl.BaseLayer>
          </LayersControl>
          <FitBounds center={pos} radiusKm={radiusKm} />
          <InvalidateSize />
          <ClickHandler onPick={onPick} />
          <Circle
            center={pos}
            radius={radiusKm * 1000}
            pathOptions={{
              color: "#087653",
              fillColor: "#16834A",
              fillOpacity: 0.05,
              weight: 2,
              dashArray: "6 6",
            }}
          />
          {showHeatmap &&
            heatmap?.features?.map((feature, index) => {
              const [lon, lat] = feature.geometry.coordinates
              const score = feature.properties.opportunity_score ?? 0
              return (
                <CircleMarker
                  key={`demand-heat-${index}`}
                  center={[lat, lon]}
                  radius={22}
                  pathOptions={{
                    color: scoreColor(score),
                    fillColor: scoreColor(score),
                    fillOpacity: 0.22,
                    weight: 1,
                  }}
                >
                  <Tooltip direction="top">
                    Modelled opportunity {score}/100
                    {feature.properties.nearby_competitors != null
                      ? ` · ${feature.properties.nearby_competitors} nearby competitors`
                      : " · competitor data unavailable"}
                  </Tooltip>
                </CircleMarker>
              )
            })}
          <CircleMarker
            center={pos}
            radius={9}
            pathOptions={{ color: "#ffffff", fillColor: "#087653", fillOpacity: 1, weight: 3 }}
          >
            <Popup>
              <strong>{analysis?.location.label ?? "Selected location"}</strong>
              <br />
              {pos[0].toFixed(4)}, {pos[1].toFixed(4)}
              <br />
              {radiusKm} km catchment
            </Popup>
          </CircleMarker>
          {competitors?.features?.map((feature, index) => {
            const [lon, lat] = feature.geometry.coordinates
            const properties = feature.properties
            return (
              <CircleMarker
                key={`demand-business-${index}-${properties.name ?? ""}`}
                center={[lat, lon]}
                radius={7}
                pathOptions={{
                  color: "#ffffff",
                  fillColor: categoryColors[properties.category ?? ""] ?? "#64748b",
                  fillOpacity: 0.95,
                  weight: 2,
                }}
              >
                <Popup>
                  <strong>{properties.name ?? "Business"}</strong>
                  <br />
                  {(properties.category ?? "other").replace(/_/g, " ")}
                  {properties.distance_km != null ? ` · ${properties.distance_km} km` : ""}
                  <br />
                  <span style={{ fontSize: 11, color: "#5a6b63" }}>{properties.source}</span>
                </Popup>
              </CircleMarker>
            )
          })}
        </MapContainer>
      )}
      <div className="pointer-events-none absolute bottom-2 left-2 z-[500] flex items-center gap-2 rounded-lg bg-white/90 px-2 py-1 text-[11px] font-medium text-[#34443d] shadow-sm">
        <span>OpenStreetMap contributors</span>
        <span className="flex items-center gap-1">
          <span className="size-2 rounded-full bg-[#c0392b]" /> low
          <span className="size-2 rounded-full bg-[#d69e2e]" /> medium
          <span className="size-2 rounded-full bg-[#087653]" /> high
        </span>
      </div>
    </div>
  )
}

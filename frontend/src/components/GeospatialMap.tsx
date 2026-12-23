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
import type { Competitor, GeoFacility, GeoFeatureCollection } from "@/lib/types"

const facilityColors: Record<string, string> = {
  education: "#2f6db5",
  healthcare: "#c0392b",
  transport: "#7c3aed",
  commerce: "#8a5a12",
  safety: "#475569",
  road: "#94a3b8",
}

const categoryColors: Record<string, string> = {
  grocery: "#C0392B",
  dairy: "#2f6db5",
  poultry: "#8A5A12",
  fisheries: "#0e7490",
  tailoring: "#7c3aed",
  automobile: "#475569",
  mobile_computer: "#0891b2",
  beauty: "#db2777",
  agriculture: "#087653",
  healthcare: "#dc2626",
  other: "#64748b",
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
    const t = setTimeout(() => map.invalidateSize(), 120)
    return () => clearTimeout(t)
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

export function GeospatialMap({
  center,
  radiusKm,
  competitors,
  facilities = [],
  heatmap,
  showHeatmap = true,
  showFacilities = true,
  onPick,
  className = "h-[460px]",
}: {
  center: [number, number]
  radiusKm: number
  competitors: Competitor[]
  facilities?: GeoFacility[]
  heatmap?: GeoFeatureCollection
  showHeatmap?: boolean
  showFacilities?: boolean
  onPick?: (lat: number, lon: number) => void
  className?: string
}) {
  const [ready, setReady] = useState(false)
  useEffect(() => {
    setReady(true)
  }, [])
  const pos: [number, number] = [Number(center[0]) || 20.5937, Number(center[1]) || 78.9629]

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
            heatmap?.features?.map((feature, i) => {
              const [lon, lat] = feature.geometry.coordinates
              const score = feature.properties.score ?? 0
              return (
                <CircleMarker
                  key={`heat-${i}`}
                  center={[lat, lon]}
                  radius={18}
                  pathOptions={{
                    color: scoreColor(score),
                    fillColor: scoreColor(score),
                    fillOpacity: 0.25,
                    weight: 1,
                  }}
                >
                  <Tooltip direction="top">
                    Opportunity {score}/100 · {feature.properties.nearby_competitors ?? 0} nearby
                  </Tooltip>
                </CircleMarker>
              )
            })}
          {showFacilities &&
            facilities.map((f, i) => (
              <CircleMarker
                key={`fac-${f.name}-${i}`}
                center={[f.latitude, f.longitude]}
                radius={5}
                pathOptions={{
                  color: "#ffffff",
                  fillColor: facilityColors[f.kind] ?? "#64748b",
                  fillOpacity: 0.95,
                  weight: 2,
                }}
              >
                <Popup>
                  <strong>{f.name}</strong>
                  <br />
                  {f.kind.replace(/_/g, " ")} · {f.distance_km} km
                </Popup>
              </CircleMarker>
            ))}
          <CircleMarker
            center={pos}
            radius={9}
            pathOptions={{ color: "#ffffff", fillColor: "#087653", fillOpacity: 1, weight: 3 }}
          >
            <Popup>
              <strong>Selected location</strong>
              <br />
              {pos[0].toFixed(4)}, {pos[1].toFixed(4)}
            </Popup>
          </CircleMarker>
          {competitors.map((c) => (
            <CircleMarker
              key={c.id ?? `${c.name}-${c.latitude}-${c.longitude}`}
              center={[c.latitude, c.longitude]}
              radius={7}
              pathOptions={{
                color: "#ffffff",
                fillColor: categoryColors[c.category] ?? "#64748b",
                fillOpacity: 0.95,
                weight: 2,
              }}
            >
              <Popup>
                <strong>{c.name}</strong>
                <br />
                {c.category.replace(/_/g, " ")} · {c.distance_km} km
                <br />
                <span style={{ fontSize: 11, color: "#5a6b63" }}>{c.source}</span>
              </Popup>
            </CircleMarker>
          ))}
        </MapContainer>
      )}
      <div className="pointer-events-none absolute bottom-2 left-2 z-[500] rounded-lg bg-white/90 px-2 py-1 text-[11px] font-medium text-[#34443d] shadow-sm">
        OpenStreetMap contributors · click the map to move the catchment
      </div>
    </div>
  )
}

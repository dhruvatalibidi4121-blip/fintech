import { useEffect } from "react"
import { Circle, CircleMarker, MapContainer, Popup, TileLayer, useMap } from "react-leaflet"
import { hourLabel, STATUS_COLORS, type NetworkTower, type WeakSpot } from "@/lib/network"
import { num } from "@/lib/utils"

function FitArea({ lat, lon, radiusKm }: { lat: number; lon: number; radiusKm: number }) {
  const map = useMap()
  useEffect(() => {
    const dLat = radiusKm / 111
    const dLon = dLat / Math.cos((lat * Math.PI) / 180)
    map.invalidateSize()
    map.fitBounds([[lat - dLat, lon - dLon], [lat + dLat, lon + dLon]], { padding: [16, 16] })
  }, [lat, lon, radiusKm, map])
  return null
}

export function NetworkMap({
  lat, lon, radiusKm, towers, weakSpots, hour, selected, showAllRanges, onSelect,
}: {
  lat: number
  lon: number
  radiusKm: number
  towers: NetworkTower[]
  weakSpots: WeakSpot[]
  hour: number
  selected: string | null
  showAllRanges: boolean
  onSelect: (id: string) => void
}) {
  return (
    <div className="h-[440px] overflow-hidden rounded-2xl border border-[#DCE6DF] bg-[#e8efe9]">
      <MapContainer center={[lat, lon]} zoom={13} scrollWheelZoom className="h-full w-full">
        <TileLayer
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          maxZoom={19}
        />
        <FitArea lat={lat} lon={lon} radiusKm={radiusKm} />
        <Circle center={[lat, lon]} radius={radiusKm * 1000} interactive={false} pathOptions={{ color: "#18352b", fill: false, weight: 2, dashArray: "6 6" }} />
        {weakSpots.map((p) => (
          <CircleMarker
            key={`${p.latitude},${p.longitude}`}
            center={[p.latitude, p.longitude]}
            radius={4}
            interactive={false}
            pathOptions={{ stroke: false, fillColor: p.level === "none" ? "#475569" : "#94a3b8", fillOpacity: 0.55 }}
          />
        ))}
        {towers.filter((t) => showAllRanges || t.id === selected).map((t) => (
          <Circle
            key={`range-${t.id}`}
            center={[t.latitude, t.longitude]}
            radius={t.range_km * 1000}
            interactive={false}
            pathOptions={{
              color: STATUS_COLORS[t.hours[hour].status],
              fillColor: STATUS_COLORS[t.hours[hour].status],
              fillOpacity: showAllRanges ? 0.02 : 0.08,
              weight: t.id === selected ? 2.5 : 1,
            }}
          />
        ))}
        {towers.map((t) => {
          const now = t.hours[hour]
          return (
            <CircleMarker
              key={t.id}
              center={[t.latitude, t.longitude]}
              radius={t.id === selected ? 11 : 8}
              eventHandlers={{ click: () => onSelect(t.id) }}
              pathOptions={{ color: t.id === selected ? "#18352b" : "#ffffff", fillColor: STATUS_COLORS[now.status], fillOpacity: 1, weight: 2.5 }}
            >
              <Popup>
                <strong>Tower {t.id}</strong> ({t.technologies.join(", ")})
                <br />
                {hourLabel(hour)}: {now.status}, {now.load_pct}% loaded
                <br />
                Serves about {num(t.people)} people, {num(now.on_calls + now.online)} using it at once
                <br />
                {num(now.calls_per_hour)} calls/hour, {now.data_mbps} Mbps used
                <br />
                Range about {t.range_km} km
              </Popup>
            </CircleMarker>
          )
        })}
        <CircleMarker center={[lat, lon]} radius={5} interactive={false} pathOptions={{ color: "#ffffff", fillColor: "#18352b", fillOpacity: 1, weight: 2 }} />
      </MapContainer>
    </div>
  )
}

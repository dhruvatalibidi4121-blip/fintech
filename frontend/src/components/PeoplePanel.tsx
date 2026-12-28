import { hourLabel, type CoverageResult, type Potential } from "@/lib/network"
import { cn, num } from "@/lib/utils"

const POTENTIAL: Record<Potential, { label: string; className: string; bar: string }> = {
  high: { label: "High", className: "bg-[#e8f5ee] text-[#0d6b3e] ring-[#bfe3cf]", bar: "#087653" },
  medium: { label: "Medium", className: "bg-[#fdf3e2] text-[#8a5a12] ring-[#e8c98f]", bar: "#B7791F" },
  low: { label: "Low", className: "bg-slate-100 text-slate-700 ring-slate-300", bar: "#64748b" },
}

function PotentialTag({ level }: { level: Potential }) {
  return <span className={cn("inline-flex rounded-full px-2 py-0.5 text-xs font-bold ring-1", POTENTIAL[level].className)}>{POTENTIAL[level].label}</span>
}

export function PeoplePanel({ result, hour, selected, onSelect }: { result: CoverageResult; hour: number; selected: string | null; onSelect: (id: string) => void }) {
  const { people } = result
  const canRank = people.shaped && people.population_known
  const ranked = [...result.towers].sort((a, b) => b.people_near - a.people_near)
  const best = ranked[0]
  const current = result.towers.find((t) => t.id === selected) ?? best
  const now = current.hours[hour]
  const most = Math.max(1, best.people_near)
  const facts = [
    { value: num(current.people), label: "people served by this tower" },
    { value: num(now.on_calls + now.online), label: `using it at once at ${hourLabel(hour)}: ${num(now.on_calls)} on calls, ${num(now.online)} online` },
    { value: num(current.people_near), label: `people living within ${people.near_km} km` },
    { value: people.shops_known ? num(current.shops_near) : "Not known", label: `shops mapped within ${people.near_km} km` },
  ]
  return (
    <section className="card-surface space-y-5">
      <div>
        <h2 className="font-display text-lg font-semibold text-heading">People and business potential</h2>
        <p className="text-[13px] text-muted">More people nearby means more possible customers. All people counts here are estimates.</p>
      </div>

      {canRank ? (
        <p className="rounded-xl bg-forest-50 p-3 text-sm text-ink">
          <strong>Most people nearby: around tower {best.id}.</strong> About {num(best.people_near)} people live within {people.near_km} km, compared with an average of {num(people.average_near)} around the towers here.
          {people.shops_known && best.shops_near > 0 ? ` The map lists ${num(best.shops_near)} ${best.shops_near === 1 ? "shop" : "shops"} there, or about ${num(best.people_near / best.shops_near)} people for each.` : ""}
          {people.shops_known && best.shops_near === 0 ? " The map lists no shops there, but some may be missing, so visit to check." : ""}
          {result.is_demo ? " Tower positions are made up for the demo, so do not use this for a real decision." : ""}
        </p>
      ) : !people.population_known ? (
        <p className="rounded-xl bg-[#fdf3e2] p-3 text-sm text-[#8a5a12]">
          <strong>Population not found in the Census.</strong> The people counts on this page are made-up demo numbers, so tower areas are not ranked. Check the spelling of the district and taluk, or try the district without a taluk.
        </p>
      ) : (
        <p className="rounded-xl bg-[#fdf3e2] p-3 text-sm text-[#8a5a12]">
          <strong>{people.problem || "Too few villages are mapped here"}.</strong> The page needs mapped villages to know where people live. For now everyone is spread evenly, so every tower area looks the same and cannot be ranked.{" "}
          {result.place.problem ? "Paste the village's map coordinates in the form, then check again." : people.problem ? "Wait a minute, then choose Check coverage again." : "Try a larger radius."}
        </p>
      )}

      <div>
        <h3 className="text-sm font-bold text-ink">Tower {current.id}</h3>
        <dl className="mt-2 grid grid-cols-2 gap-3 xl:grid-cols-4">
          {facts.map((f) => (
            <div key={f.label} className="flex flex-col-reverse justify-end rounded-xl bg-canvas p-3">
              <dt className="text-xs text-muted">{f.label}</dt>
              <dd className="font-display text-xl font-bold text-ink">{f.value}</dd>
            </div>
          ))}
        </dl>
      </div>

      <div>
        <h3 className="text-sm font-bold text-ink">Compare tower areas</h3>
        <ul className="mt-2 max-h-80 space-y-1 overflow-y-auto">
          {ranked.map((t) => (
            <li key={t.id}>
              <button type="button" aria-pressed={current.id === t.id} onClick={() => onSelect(t.id)} className={cn("grid w-full grid-cols-[2.5rem_minmax(0,1fr)_auto] items-center gap-3 rounded-lg px-2 py-2 text-left text-sm", current.id === t.id ? "bg-forest-50" : "hover:bg-canvas")}>
                <span className="font-bold text-forest-600">{t.id}</span>
                <span className="min-w-0">
                  <span className="block h-2 overflow-hidden rounded-full bg-[#eaf1ec]">
                    <span className="block h-full rounded-full" style={{ width: `${(100 * t.people_near) / most}%`, background: canRank ? POTENTIAL[t.potential].bar : "#94a3b8" }} />
                  </span>
                  <span className="mt-1 block text-xs text-muted">
                    {num(t.people_near)} within {people.near_km} km, {num(t.people)} served{people.shops_known ? `, ${num(t.shops_near)} shops` : ""}
                  </span>
                </span>
                {canRank && <PotentialTag level={t.potential} />}
              </button>
            </li>
          ))}
        </ul>
        {canRank && (
          <p className="mt-2 text-[13px] text-muted">
            High means at least 25% more people nearby than the average tower here. Low means at least 25% fewer. It counts people only, so also check rent, spending power and competing shops.
          </p>
        )}
      </div>
    </section>
  )
}

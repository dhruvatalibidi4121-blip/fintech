import { Link } from "react-router-dom"
import { Sprout } from "lucide-react"
import { cn } from "@/lib/utils"

export function Logo({ to = "/", compact = false, light = false }: { to?: string; compact?: boolean; light?: boolean }) {
  return (
    <Link to={to} className="flex items-center gap-2.5">
      <span
        className={cn(
          "grid size-9 place-items-center rounded-xl shadow-sm",
          light ? "bg-white/15 text-white backdrop-blur" : "bg-forest-500 text-white",
        )}
      >
        <Sprout className="size-5" strokeWidth={2.2} />
      </span>
      {!compact && (
        <span className="leading-tight">
          <span className={cn("block font-display text-[15px] font-extrabold tracking-tight", light ? "text-white" : "text-ink")}>
            GRAM-SETU <span className={light ? "text-emerald-200" : "text-forest-500"}>AI</span>
          </span>
          <span className={cn("block text-[12px] font-medium uppercase tracking-[0.12em]", light ? "text-white" : "text-muted")}>
            Rural Enterprise Intelligence
          </span>
        </span>
      )}
    </Link>
  )
}

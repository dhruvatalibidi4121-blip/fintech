import type { ReactNode } from "react"
import type { LucideIcon } from "lucide-react"
import { cn } from "@/lib/utils"

export function StatCard({
  label,
  value,
  icon: Icon,
  hint,
  accent = "forest",
  delay = 0,
}: {
  label: string
  value: ReactNode
  icon: LucideIcon
  hint?: ReactNode
  accent?: "forest" | "emerald" | "gold" | "slate"
  delay?: number
}) {
  const accents = {
    forest: "bg-forest-50 text-forest-600",
    emerald: "bg-emerald-brand/10 text-emerald-brand",
    gold: "bg-gold-soft/15 text-[#8a5a12]",
    slate: "bg-slate-100 text-slate-600",
  }
  return (
    <div className="stat-tile animate-fade-up" style={{ animationDelay: `${delay}ms` }}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate text-[13px] font-semibold uppercase tracking-wide text-muted">{label}</p>
          <p className="mt-2 font-display text-2xl font-extrabold text-ink">{value}</p>
          {hint && <p className="mt-1.5 text-[13px] text-muted">{hint}</p>}
        </div>
        <span className={cn("grid size-10 shrink-0 place-items-center rounded-xl", accents[accent])}>
          <Icon className="size-5" />
        </span>
      </div>
    </div>
  )
}

export function PageHeader({
  title,
  description,
  icon: Icon,
  actions,
  eyebrow,
}: {
  title: string
  description?: string
  icon?: LucideIcon
  actions?: ReactNode
  eyebrow?: string
}) {
  return (
    <div className="mb-6 flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
      <div className="flex items-start gap-3.5">
        {Icon && (
          <span className="mt-0.5 grid size-11 shrink-0 place-items-center rounded-2xl bg-forest-500 text-white shadow-sm">
            <Icon className="size-5.5" />
          </span>
        )}
        <div>
          {eyebrow && <p className="section-label mb-1">{eyebrow}</p>}
          <h1 className="font-display text-[26px] font-semibold text-heading">{title}</h1>
          {description && <p className="mt-1 max-w-2xl text-[15px] text-body">{description}</p>}
        </div>
      </div>
      {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
    </div>
  )
}

export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
}: {
  icon: LucideIcon
  title: string
  description: string
  action?: ReactNode
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-[#cfe0d6] bg-white px-6 py-12 text-center">
      <span className="grid size-12 place-items-center rounded-2xl bg-forest-50 text-forest-500">
        <Icon className="size-6" />
      </span>
      <h3 className="mt-4 font-display text-lg font-semibold text-heading">{title}</h3>
      <p className="mt-1 max-w-md text-sm text-body">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

const demoClasses = "bg-[#fdf3e2] text-[#8a5a12] ring-1 ring-[#e8c98f]"
const liveClasses = "bg-[#e8f5ee] text-[#0d6b3e] ring-1 ring-[#bfe3cf]"

export function ConfidenceBadge({ confidence, demo }: { confidence?: string; demo?: boolean }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[13px] font-bold uppercase tracking-wide",
        demo ? demoClasses : liveClasses,
      )}
    >
      <span className={cn("size-1.5 rounded-full", demo ? "bg-gold-soft" : "bg-emerald-brand")} />
      {demo ? "Demo data" : `Verified · ${confidence ?? "live"}`}
    </span>
  )
}

export function LevelBadge({ level }: { level: string }) {
  const map: Record<string, string> = {
    low: "bg-forest-50 text-forest-600",
    medium: "bg-[#fdf3e2] text-[#8a5a12]",
    high: "bg-[#fdecea] text-[#c0392b]",
    comfortable: "bg-forest-50 text-forest-600",
    manageable: "bg-sky-50 text-sky-700",
    tight: "bg-[#fdf3e2] text-[#8a5a12]",
    at_risk: "bg-[#fdecea] text-[#c0392b]",
  }
  return (
    <span className={cn("inline-flex rounded-full px-2 py-0.5 text-[13px] font-bold capitalize", map[level] ?? "bg-slate-100 text-slate-600")}>
      {level.replace(/_/g, " ")}
    </span>
  )
}

export function ScoreRing({ score, size = 64 }: { score: number; size?: number }) {
  const stroke = 6
  const radius = (size - stroke) / 2
  const circumference = 2 * Math.PI * radius
  const offset = circumference - (Math.min(100, Math.max(0, score)) / 100) * circumference
  const color = score >= 70 ? "#087653" : score >= 45 ? "#8A5A12" : "#C0392B"
  return (
    <div className="relative grid place-items-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={radius} stroke="#E5F3EC" strokeWidth={stroke} fill="none" />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          stroke={color}
          strokeWidth={stroke}
          fill="none"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          style={{ transition: "stroke-dashoffset 1s cubic-bezier(.16,1,.3,1)" }}
        />
      </svg>
      <span className="absolute font-display text-sm font-extrabold" style={{ color }}>
        {Math.round(score)}
      </span>
    </div>
  )
}

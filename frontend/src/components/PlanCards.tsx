import { Check, Crown, GraduationCap, HeartHandshake, Sparkles, Users } from "lucide-react"
import type { SubscriptionPlan } from "@/lib/types"
import { cn } from "@/lib/utils"

const PLAN_ICONS = {
  free: Sparkles,
  basic: Crown,
  growth: Sparkles,
  student: GraduationCap,
  women_entrepreneur: HeartHandshake,
  shg_group: Users,
}

const CORE_ORDER = ["free", "basic", "growth"]
const RURAL_ORDER = ["student", "women_entrepreneur", "shg_group"]

function PlanCard({
  plan,
  cycle,
  current,
  onChoose,
  busy,
}: {
  plan: SubscriptionPlan
  cycle: "monthly" | "yearly"
  current: boolean
  onChoose: (plan: SubscriptionPlan) => void
  busy: boolean
}) {
  const Icon = PLAN_ICONS[plan.code as keyof typeof PLAN_ICONS] ?? Sparkles
  const price = cycle === "yearly" ? plan.price_yearly : plan.price_monthly
  const yearlyUnavailable = cycle === "yearly" && plan.price_yearly <= 0
  const highlighted = plan.code === "basic"
  return (
    <div
      className={cn(
        "relative flex flex-col rounded-2xl border bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md",
        highlighted ? "border-forest-400 ring-2 ring-forest-100" : "border-[#DCE6DF]",
        current && "border-forest-500",
      )}
    >
      {highlighted && (
        <span className="absolute -top-3 left-4 rounded-full bg-forest-500 px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wide text-white">
          Most popular
        </span>
      )}
      {current && (
        <span className="absolute -top-3 right-4 rounded-full bg-[#fdf3e2] px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wide text-[#8a5a12]">
          Current plan
        </span>
      )}
      <div className="flex items-center gap-2">
        <span className="grid size-9 place-items-center rounded-xl bg-forest-50 text-forest-600">
          <Icon className="size-4.5" />
        </span>
        <h3 className="font-display text-lg font-semibold text-heading">{plan.name}</h3>
      </div>
      <p className="mt-2 min-h-[44px] text-[13px] text-muted">{plan.description}</p>
      <div className="mt-3 flex items-end gap-1">
        <span className="font-display text-3xl font-extrabold text-ink">
          {price <= 0 ? "Free" : `₹${price}`}
        </span>
        {price > 0 && <span className="pb-1 text-[13px] text-muted">/{cycle === "yearly" ? "year" : "month"}</span>}
      </div>
      {yearlyUnavailable && (
        <p className="mt-1 text-[12px] font-semibold text-[#8a5a12]">Monthly billing only</p>
      )}
      {plan.code === "shg_group" && (
        <p className="mt-1 text-[12px] text-muted">Shared by up to 5 members</p>
      )}
      <ul className="mt-4 flex-1 space-y-1.5">
        {plan.features.map((feature) => (
          <li key={feature} className="flex items-start gap-1.5 text-[13px] text-body">
            <Check className="mt-0.5 size-3.5 shrink-0 text-forest-500" />
            <span>{feature}</span>
          </li>
        ))}
      </ul>
      <button
        onClick={() => onChoose(plan)}
        disabled={busy || current || yearlyUnavailable}
        className={cn(
          "mt-4 w-full justify-center",
          highlighted ? "btn-primary" : "btn-secondary",
          (current || yearlyUnavailable) && "cursor-not-allowed opacity-60",
        )}
      >
        {current ? "Current plan" : yearlyUnavailable ? "Monthly only" : plan.price_monthly <= 0 ? "Use free plan" : "Choose plan"}
      </button>
    </div>
  )
}

export function PlanCards({
  plans,
  cycle,
  currentPlanCode,
  onChoose,
  busy = false,
}: {
  plans: SubscriptionPlan[]
  cycle: "monthly" | "yearly"
  currentPlanCode?: string
  onChoose: (plan: SubscriptionPlan) => void
  busy?: boolean
}) {
  const core = CORE_ORDER.map((code) => plans.find((p) => p.code === code)).filter(Boolean) as SubscriptionPlan[]
  const rural = RURAL_ORDER.map((code) => plans.find((p) => p.code === code)).filter(Boolean) as SubscriptionPlan[]
  return (
    <div className="space-y-8">
      <div className="grid gap-4 lg:grid-cols-3">
        {core.map((plan) => (
          <PlanCard
            key={plan.code}
            plan={plan}
            cycle={cycle}
            current={plan.code === currentPlanCode}
            onChoose={onChoose}
            busy={busy}
          />
        ))}
      </div>
      {rural.length > 0 && (
        <div>
          <div className="mb-3">
            <h3 className="font-display text-lg font-semibold text-heading">Rural & inclusive plans</h3>
            <p className="text-[13px] text-muted">Discounted monthly plans for students, women entrepreneurs and self-help groups.</p>
          </div>
          <div className="grid gap-4 lg:grid-cols-3">
            {rural.map((plan) => (
              <PlanCard
                key={plan.code}
                plan={plan}
                cycle="monthly"
                current={plan.code === currentPlanCode}
                onChoose={onChoose}
                busy={busy}
              />
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

import { useMemo, useState, type ReactNode } from "react"
import { Link, NavLink, useNavigate } from "react-router-dom"
import {
  Bell,
  Bot,
  Building2,
  Calculator,
  CalendarClock,
  ChevronDown,
  CreditCard,
  FileText,
  Gauge,
  Globe2,
  Landmark,
  LayoutDashboard,
  LogOut,
  Map as MapIcon,
  MapPinned,
  Menu,
  Signal,
  RadioTower,
  Settings,
  ShieldCheck,
  Sparkles,
  Store,
  TrendingUp,
  User as UserIcon,
  Wallet,
  X,
} from "lucide-react"
import { useAuth } from "@/contexts/AuthContext"
import { useI18n } from "@/lib/i18n"
import { LANGUAGES, type Lang } from "@/lib/i18n"
import { cn, initials } from "@/lib/utils"
import { Logo } from "@/components/Logo"

interface NavItem {
  to: string
  labelKey?: string
  label: string
  icon: typeof LayoutDashboard
  roles?: string[]
}

interface NavGroup {
  title: string
  items: NavItem[]
}

const GROUPS: NavGroup[] = [
  {
    title: "Workspace",
    items: [
      { to: "/dashboard", labelKey: "nav.overview", label: "Overview", icon: LayoutDashboard },
      { to: "/dashboard/advisor", labelKey: "nav.advisor", label: "AI Business Advisor", icon: Bot },
      { to: "/dashboard/market", labelKey: "nav.market", label: "Market Intelligence", icon: MapIcon },
      { to: "/dashboard/geospatial", labelKey: "nav.geospatial", label: "Geospatial Intelligence", icon: Globe2 },
      { to: "/dashboard/demand", labelKey: "nav.demand", label: "Local Demand Intelligence", icon: Signal },
      { to: "/dashboard/competitors", labelKey: "nav.competitors", label: "Competitor Mapping", icon: MapPinned },
      { to: "/dashboard/network", labelKey: "nav.network", label: "Network Coverage", icon: RadioTower },
      { to: "/dashboard/opportunities", labelKey: "nav.opportunities", label: "Opportunities", icon: TrendingUp },
      { to: "/dashboard/feasibility", labelKey: "nav.feasibility", label: "Feasibility Analysis", icon: Gauge },
    ],
  },
  {
    title: "Finance",
    items: [
      { to: "/dashboard/calculator", labelKey: "nav.calculator", label: "Smart Financial Calculator", icon: Calculator },
      { to: "/dashboard/schemes", labelKey: "nav.schemes", label: "Government Schemes", icon: Landmark },
      { to: "/dashboard/financial-assistance", labelKey: "nav.financial", label: "Financial Assistance", icon: Landmark },
      { to: "/dashboard/repayment", labelKey: "nav.repayment", label: "Loan Repayment Planner", icon: CalendarClock },
    ],
  },
  {
    title: "Advisory",
    items: [
      { to: "/dashboard/assistant", labelKey: "nav.assistant", label: "AI Chat Assistant", icon: Sparkles },
      { to: "/dashboard/reports", labelKey: "nav.reports", label: "Feasibility Reports", icon: FileText },
      { to: "/dashboard/saved", labelKey: "nav.saved", label: "Saved Business Plans", icon: Store },
    ],
  },
  {
    title: "Account",
    items: [
      { to: "/dashboard/subscription", labelKey: "nav.subscription", label: "Subscription & Payments", icon: CreditCard },
      { to: "/dashboard/profile", labelKey: "nav.profile", label: "Profile & Settings", icon: Settings },
      { to: "/institutional", labelKey: "nav.institutional", label: "Institutional Dashboard", icon: Building2, roles: ["institutional_officer", "administrator"] },
      { to: "/admin", labelKey: "nav.admin", label: "Admin Dashboard", icon: ShieldCheck, roles: ["administrator"] },
    ],
  },
]

function LanguagePicker({ compact = false }: { compact?: boolean }) {
  const { lang, setLang } = useI18n()
  const [open, setOpen] = useState(false)
  return (
    <div className="relative">
      <button
        onClick={() => setOpen((o) => !o)}
        className="flex items-center gap-1.5 rounded-lg border border-[#dce6df] bg-white px-2.5 py-1.5 text-[13px] font-semibold text-heading transition hover:border-forest-300 hover:bg-forest-50"
        aria-label="Change language"
      >
        <Globe2 className="size-3.5 text-forest-500" />
        {!compact && LANGUAGES.find((l) => l.code === lang)?.native}
        <ChevronDown className="size-3 text-muted" />
      </button>
      {open && (
        <>
          <div className="fixed inset-0 z-40" onClick={() => setOpen(false)} />
          <div className="absolute right-0 z-50 mt-1.5 w-40 overflow-hidden rounded-xl border border-[#dce6df] bg-white py-1 shadow-lg animate-in fade-in-0 zoom-in-95">
            {LANGUAGES.map((l) => (
              <button
                key={l.code}
                onClick={() => {
                  setLang(l.code as Lang)
                  setOpen(false)
                }}
                className={cn(
                  "flex w-full items-center justify-between px-3 py-2 text-left text-sm text-body hover:bg-forest-50 hover:text-forest-700",
                  lang === l.code && "font-bold text-forest-600",
                )}
              >
                <span>{l.native}</span>
                <span className="text-[12px] uppercase text-muted">{l.code}</span>
              </button>
            ))}
          </div>
        </>
      )}
    </div>
  )
}

function UserMenu() {
  const { user, logout } = useAuth()
  const [open, setOpen] = useState(false)
  const navigate = useNavigate()
  if (!user) return null
  const roleLabel =
    user.role === "administrator" ? "Administrator" : user.role === "institutional_officer" ? "Institutional Officer" : "Entrepreneur"
  return (
    <div className="relative">
      <button onClick={() => setOpen((o) => !o)} className="flex items-center gap-2 rounded-xl border border-[#dce6df] bg-white py-1 pl-1 pr-2 transition hover:border-forest-300 hover:bg-forest-50">
        <span className="grid size-8 place-items-center rounded-lg bg-forest-500 text-xs font-bold text-white">
          {initials(user.full_name)}
        </span>
        <span className="hidden text-left leading-tight sm:block">
          <span className="block text-xs font-bold text-ink">{user.full_name.split(" ")[0]}</span>
          <span className="block text-[12px] text-muted">{roleLabel}</span>
        </span>
        <ChevronDown className="size-3.5 text-muted" />
      </button>
      {open && (
        <>
          <div className="fixed inset-0 z-40" onClick={() => setOpen(false)} />
          <div className="absolute right-0 z-50 mt-2 w-52 overflow-hidden rounded-xl border border-[#dce6df] bg-white py-1 shadow-lg animate-in fade-in-0 zoom-in-95">
            <div className="border-b border-[#eaf1ec] px-3 py-2">
              <p className="truncate text-sm font-bold text-ink">{user.full_name}</p>
              <p className="truncate text-[13px] text-muted">{user.email}</p>
            </div>
            <button onClick={() => { setOpen(false); navigate("/dashboard/profile") }} className="flex w-full items-center gap-2 px-3 py-2 text-sm text-ink hover:bg-forest-50">
              <UserIcon className="size-4 text-muted" /> Profile & Settings
            </button>
            <button onClick={logout} className="flex w-full items-center gap-2 px-3 py-2 text-sm text-[#C0392B] hover:bg-red-50">
              <LogOut className="size-4" /> Log out
            </button>
          </div>
        </>
      )}
    </div>
  )
}

function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  const { user } = useAuth()
  const { t } = useI18n()
  const role = user?.role ?? "entrepreneur"
  const groups = useMemo(
    () =>
      GROUPS.map((g) => ({
        ...g,
        items: g.items.filter((i) => !i.roles || i.roles.includes(role)),
      })).filter((g) => g.items.length > 0),
    [role],
  )
  return (
    <div className="flex h-full flex-col">
      <div className="flex h-16 items-center border-b border-[#e0ebe4] px-5">
        <Logo to="/dashboard" />
      </div>
      <nav className="flex-1 space-y-6 overflow-y-auto px-3 py-4">
        {groups.map((group) => (
          <div key={group.title}>
            <p className="px-2.5 pb-1.5 text-[13px] font-bold uppercase tracking-[0.12em] text-[#5a6b63]">{group.title}</p>
            <div className="space-y-1">
              {group.items.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === "/dashboard"}
                  onClick={onNavigate}
                  className={({ isActive }) =>
                    cn(
                      "group flex items-center gap-2.5 rounded-xl px-3 py-2.5 text-[14px] font-medium transition-colors",
                      isActive
                        ? "bg-forest-500 text-white shadow-sm"
                        : "text-[#233e33] hover:bg-forest-50 hover:text-forest-700",
                    )
                  }
                >
                  {({ isActive }) => (
                    <>
                      <item.icon className={cn("size-4 shrink-0", isActive ? "text-white" : "text-[#4f645b] group-hover:text-forest-600")} />
                      <span className="truncate">{item.labelKey ? t(item.labelKey) : item.label}</span>
                    </>
                  )}
                </NavLink>
              ))}
            </div>
          </div>
        ))}
      </nav>
      <div className="border-t border-[#e0ebe4] p-3">
        <div className="rounded-xl bg-forest-500 p-3.5 text-white">
          <div className="flex items-center gap-2">
            <Wallet className="size-4" />
            <p className="text-[13px] font-bold">Scheme financing</p>
          </div>
          <p className="mt-1 text-[13px] leading-relaxed text-white">
            10% beneficiary contribution · 90% institutional loan. Estimates only.
          </p>
        </div>
      </div>
    </div>
  )
}

export function AppShell({ children }: { children: ReactNode }) {
  const [mobileOpen, setMobileOpen] = useState(false)
  const { user } = useAuth()

  return (
    <div className="min-h-screen bg-canvas">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-[264px] border-r border-[#dce6df] bg-sidebar lg:block">
        <SidebarContent />
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-[#18352b]/50 backdrop-blur-sm" onClick={() => setMobileOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-[280px] bg-sidebar shadow-2xl animate-in slide-in-from-left-2">
            <button onClick={() => setMobileOpen(false)} className="absolute right-3 top-4 z-10 rounded-lg p-1.5 text-muted hover:bg-forest-50">
              <X className="size-5" />
            </button>
            <SidebarContent onNavigate={() => setMobileOpen(false)} />
          </aside>
        </div>
      )}

      <div className="lg:pl-[264px]">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-3 border-b border-[#dce6df] bg-white/95 px-4 backdrop-blur-md sm:px-6">
          <div className="flex items-center gap-3">
            <button onClick={() => setMobileOpen(true)} className="rounded-lg p-2 text-heading hover:bg-forest-50 lg:hidden" aria-label="Open menu">
              <Menu className="size-5" />
            </button>
            <div className="hidden sm:block">
              <p className="text-[13px] font-medium text-muted">GRAM-SETU AI workspace</p>
              <p className="text-sm font-semibold text-heading">{user?.profile?.village || user?.profile?.district || "Your enterprise"}</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <LanguagePicker />
            <button className="relative rounded-lg border border-[#dce6df] bg-white p-2 text-[#4f645b] transition hover:border-forest-300 hover:text-forest-600" aria-label="Notifications">
              <Bell className="size-4" />
              <span className="absolute right-1.5 top-1.5 size-1.5 rounded-full bg-gold-soft" />
            </button>
            <UserMenu />
          </div>
        </header>
        <main className="mx-auto max-w-[1320px] px-4 py-6 sm:px-6 lg:py-8">{children}</main>
        <footer className="border-t border-[#dce6df] px-6 py-4 text-center text-[13px] text-muted">
          GRAM-SETU AI · Planning estimates only — not an official loan approval.{" "}
          <Link to="/disclaimer" className="font-semibold text-forest-500 hover:underline">Disclaimer</Link>
        </footer>
      </div>
    </div>
  )
}

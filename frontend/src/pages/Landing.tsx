import { useState } from "react"
import { Link, useNavigate } from "react-router-dom"
import {
  ArrowRight,
  BarChart3,
  Bot,
  Calculator,
  CheckCircle2,
  ChevronDown,
  Globe2,
  Landmark,
  Leaf,
  MapPin,
  Menu,
  Mic,
  ShieldCheck,
  Sparkles,
  Sprout,
  Store,
  TrendingUp,
  Users,
  Wallet,
  X,
} from "lucide-react"
import { Logo } from "@/components/Logo"
import { useI18n, LANGUAGES, type Lang } from "@/lib/i18n"
import { useAuth } from "@/contexts/AuthContext"
import { cn } from "@/lib/utils"

const FEATURES = [
  { icon: MapPin, title: "Hyperlocal Market Intelligence", desc: "Analyse the 5–10 km catchment for population, demand, purchasing power and gaps — with source, date and confidence labels." },
  { icon: Sparkles, title: "AI Business Recommendations", desc: "Five scored opportunities with investment, demand, competition, break-even and an explainable reasoning trail." },
  { icon: MapPin, title: "Competitor Mapping", desc: "Interactive OpenStreetMap clustering of nearby businesses with category filters and radius selection." },
  { icon: Calculator, title: "Smart Loan Calculator", desc: "10% beneficiary contribution and 90% institutional loan, with hard scheme caps and eligibility warnings." },
  { icon: ShieldCheck, title: "Business Risk Analysis", desc: "Location-specific SWOT, quantified risks and repayment affordability bands from projected cash flow." },
  { icon: Mic, title: "Multilingual AI Assistant", desc: "Ask in English, Kannada or Hindi with speech-to-text and text-to-speech, grounded in your own data." },
]

const STEPS = [
  { title: "Enter your village & capital", desc: "Add your location, available margin capital and business preferences." },
  { title: "Analyse your local market", desc: "We map the catchment, competitors, demand and purchasing power." },
  { title: "Discover suitable businesses", desc: "Ranked opportunities with transparent reasoning and confidence." },
  { title: "Calculate your loan eligibility", desc: "Scheme-aware calculations with beneficiary and loan split." },
  { title: "Generate your feasibility report", desc: "Download a professional, shareable PDF business plan." },
]

const IMPACT = [
  { icon: Sprout, title: "Rural entrepreneurship", value: "Local first", desc: "Business ideas grounded in the village economy." },
  { icon: Landmark, title: "Financial inclusion", value: "Scheme-aware", desc: "Clear eligibility for micro-finance and term loans." },
  { icon: Users, title: "Women's empowerment", value: "Inclusive", desc: "Designed for SHGs and first-time entrepreneurs." },
  { icon: TrendingUp, title: "Employment generation", value: "Sustainable", desc: "Plans built for durable local jobs." },
  { icon: Leaf, title: "Sustainable businesses", value: "Risk-aware", desc: "Cash-flow and risk checks before investing." },
]

function LanguageMenu() {
  const { lang, setLang } = useI18n()
  const [open, setOpen] = useState(false)
  return (
    <div className="relative">
      <button onClick={() => setOpen((o) => !o)} className="flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold text-ink hover:bg-forest-50">
        <Globe2 className="size-3.5 text-forest-500" />
        {LANGUAGES.find((l) => l.code === lang)?.native}
        <ChevronDown className="size-3 text-muted" />
      </button>
      {open && (
        <>
          <div className="fixed inset-0 z-40" onClick={() => setOpen(false)} />
          <div className="absolute right-0 z-50 mt-1.5 w-40 overflow-hidden rounded-xl border border-[#DCE6DF] bg-white py-1 shadow-lg">
            {LANGUAGES.map((l) => (
              <button key={l.code} onClick={() => { setLang(l.code as Lang); setOpen(false) }} className={cn("block w-full px-3 py-2 text-left text-sm hover:bg-forest-50", lang === l.code && "font-bold text-forest-600")}>
                {l.native}
              </button>
            ))}
          </div>
        </>
      )}
    </div>
  )
}

function DashboardPreview() {
  return (
    <div className="relative rounded-3xl border border-white/40 bg-white/80 p-3 shadow-[0_24px_70px_rgba(4,43,34,.16)] backdrop-blur">
      <div className="rounded-2xl bg-canvas p-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="grid size-8 place-items-center rounded-lg bg-forest-500 text-white"><Sprout className="size-4" /></span>
            <div>
              <p className="text-[13px] font-bold text-ink">Arakere, Mandya</p>
              <p className="text-[11px] text-muted">Dairy · 8 km catchment</p>
            </div>
          </div>
          <span className="rounded-full bg-forest-50 px-2 py-0.5 text-[11px] font-bold text-forest-600">Live analysis</span>
        </div>
        <div className="mt-3 grid grid-cols-2 gap-2">
          <div className="rounded-xl bg-white p-2.5 shadow-sm">
            <p className="text-[11px] font-semibold uppercase text-muted">Opportunity score</p>
            <div className="mt-1 flex items-end justify-between">
              <p className="font-display text-xl font-extrabold text-forest-600">78<span className="text-[13px] text-muted">/100</span></p>
              <div className="flex h-6 items-end gap-0.5">
                {[40, 55, 48, 70, 62, 78].map((h, i) => <span key={i} className="w-1.5 rounded-sm bg-forest-300" style={{ height: `${h}%` }} />)}
              </div>
            </div>
          </div>
          <div className="rounded-xl bg-white p-2.5 shadow-sm">
            <p className="text-[11px] font-semibold uppercase text-muted">Nearby competitors</p>
            <p className="mt-1 font-display text-xl font-extrabold text-ink">6</p>
            <p className="text-[11px] text-gold-soft">2 categories underserved</p>
          </div>
          <div className="rounded-xl bg-white p-2.5 shadow-sm">
            <p className="text-[11px] font-semibold uppercase text-muted">Market demand</p>
            <div className="mt-1.5 h-1.5 rounded-full bg-[#EAF1EC]"><div className="h-1.5 w-[72%] rounded-full bg-emerald-brand" /></div>
            <p className="mt-1 text-[11px] text-muted">Purchasing power index 64</p>
          </div>
          <div className="rounded-xl bg-white p-2.5 shadow-sm">
            <p className="text-[11px] font-semibold uppercase text-muted">Project cost</p>
            <p className="mt-1 font-display text-xl font-semibold text-heading">₹10.0L</p>
            <p className="text-[11px] text-muted">Loan ₹9.0L · 8% · 7 yrs</p>
          </div>
        </div>
        <div className="mt-2 rounded-xl bg-forest-500 p-3 text-white">
          <div className="flex items-center justify-between">
            <p className="text-[13px] font-semibold text-white">Potential profitability</p>
            <p className="text-[12px] font-bold">₹18.4K / month</p>
          </div>
          <div className="mt-2 flex items-end gap-1">
            {[30, 42, 38, 55, 60, 68, 72, 80, 76, 88, 92, 100].map((h, i) => (
              <span key={i} className="flex-1 rounded-sm bg-emerald-200/80" style={{ height: `${h * 0.28}px` }} />
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}

export default function Landing() {
  const navigate = useNavigate()
  const { user } = useAuth()
  const { t } = useI18n()
  const [menuOpen, setMenuOpen] = useState(false)
  const start = () => navigate(user ? "/dashboard" : "/register")

  return (
    <div className="min-h-screen bg-canvas">
      <header className="sticky top-0 z-40 border-b border-[#DCE6DF]/70 bg-canvas/85 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6">
          <Logo />
          <nav className="hidden items-center gap-7 text-sm font-semibold text-body md:flex">
            <a href="#how" className="hover:text-forest-600">How it works</a>
            <a href="#features" className="hover:text-forest-600">Features</a>
            <a href="#schemes" className="hover:text-forest-600">Schemes</a>
            <a href="#impact" className="hover:text-forest-600">Impact</a>
            <Link to="/pricing" className="hover:text-forest-600">Pricing</Link>
          </nav>
          <div className="flex items-center gap-2">
            <LanguageMenu />
            {user ? (
              <Link to="/dashboard" className="btn-primary hidden sm:inline-flex">Go to Dashboard</Link>
            ) : (
              <>
                <Link to="/login" className="hidden rounded-xl px-4 py-2 text-sm font-semibold text-forest-600 hover:bg-forest-50 sm:inline-flex">Log in</Link>
                <Link to="/register" className="btn-primary hidden sm:inline-flex">Get started</Link>
              </>
            )}
            <button onClick={() => setMenuOpen((o) => !o)} className="rounded-lg p-2 text-ink md:hidden" aria-label="Menu">
              {menuOpen ? <X className="size-5" /> : <Menu className="size-5" />}
            </button>
          </div>
        </div>
        {menuOpen && (
          <div className="border-t border-[#DCE6DF] bg-white px-4 py-3 md:hidden">
            <div className="flex flex-col gap-1 text-sm font-semibold">
              <a href="#how" onClick={() => setMenuOpen(false)} className="rounded-lg px-2 py-2 hover:bg-forest-50">How it works</a>
              <a href="#features" onClick={() => setMenuOpen(false)} className="rounded-lg px-2 py-2 hover:bg-forest-50">Features</a>
              <a href="#schemes" onClick={() => setMenuOpen(false)} className="rounded-lg px-2 py-2 hover:bg-forest-50">Schemes</a>
              <a href="#impact" onClick={() => setMenuOpen(false)} className="rounded-lg px-2 py-2 hover:bg-forest-50">Impact</a>
              <Link to="/pricing" onClick={() => setMenuOpen(false)} className="rounded-lg px-2 py-2 hover:bg-forest-50">Pricing</Link>
              <div className="mt-2 grid grid-cols-2 gap-2">
                <Link to="/login" className="btn-secondary justify-center">Log in</Link>
                <Link to="/register" className="btn-primary justify-center">Get started</Link>
              </div>
            </div>
          </div>
        )}
      </header>

      {/* Hero */}
      <section className="relative overflow-hidden">
        <div className="pointer-events-none absolute -right-40 -top-40 size-[560px] rounded-full bg-forest-100/50 blur-3xl" />
        <div className="pointer-events-none absolute -left-32 top-40 size-[360px] rounded-full bg-emerald-brand/10 blur-3xl" />
        <div className="relative mx-auto grid max-w-7xl items-center gap-12 px-4 py-14 sm:px-6 lg:grid-cols-[1.05fr_0.95fr] lg:py-20">
          <div className="animate-fade-up">
            <span className="inline-flex items-center gap-2 rounded-full border border-forest-200 bg-white px-3 py-1.5 text-xs font-bold text-forest-600">
              <Sparkles className="size-3.5" /> AI-powered rural enterprise intelligence
            </span>
            <h1 className="mt-5 font-display text-[34px] font-extrabold leading-[1.08] text-ink sm:text-[46px] lg:text-[52px]">
              {t("hero.title")}
            </h1>
            <p className="mt-5 max-w-xl text-[15px] leading-relaxed text-muted">
              {t("hero.subtitle")}
            </p>
            <div className="mt-7 flex flex-col gap-3 sm:flex-row">
              <button onClick={start} className="btn-primary h-12 px-6 text-[15px]">
                {t("hero.cta1")} <ArrowRight className="size-4" />
              </button>
              <Link to="/login" className="btn-secondary h-12 px-6 text-[15px]">
                <Landmark className="size-4" /> {t("hero.cta2")}
              </Link>
            </div>
            <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-2 text-xs font-medium text-muted">
              <span className="flex items-center gap-1.5"><CheckCircle2 className="size-4 text-emerald-brand" /> Transparent estimates</span>
              <span className="flex items-center gap-1.5"><CheckCircle2 className="size-4 text-emerald-brand" /> Scheme-aware</span>
              <span className="flex items-center gap-1.5"><CheckCircle2 className="size-4 text-emerald-brand" /> English · ಕನ್ನಡ · हिन्दी</span>
            </div>
          </div>
          <div className="animate-fade-up" style={{ animationDelay: "120ms" }}>
            <DashboardPreview />
          </div>
        </div>
      </section>

      {/* How it works */}
      <section id="how" className="mx-auto max-w-7xl px-4 py-16 sm:px-6">
        <div className="mx-auto max-w-2xl text-center">
          <p className="section-label">How it works</p>
          <h2 className="mt-2 font-display text-3xl font-extrabold text-ink">Five steps from assistance to a sustainable business</h2>
        </div>
        <div className="mt-10 grid gap-4 md:grid-cols-5">
          {STEPS.map((step, i) => (
            <div key={step.title} className="card-surface relative">
              <span className="grid size-9 place-items-center rounded-xl bg-forest-500 font-display text-sm font-extrabold text-white">{i + 1}</span>
              <h3 className="mt-3 text-sm font-bold text-ink">{step.title}</h3>
              <p className="mt-1 text-[13px] leading-relaxed text-muted">{step.desc}</p>
              {i < STEPS.length - 1 && <ArrowRight className="absolute -right-3 top-1/2 hidden size-4 -translate-y-1/2 text-forest-300 md:block" />}
            </div>
          ))}
        </div>
      </section>

      {/* Features */}
      <section id="features" className="bg-white py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6">
          <div className="mx-auto max-w-2xl text-center">
            <p className="section-label">Core features</p>
            <h2 className="mt-2 font-display text-3xl font-extrabold text-ink">Everything you need to plan with confidence</h2>
          </div>
          <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((f) => (
              <div key={f.title} className="group rounded-2xl border border-[#DCE6DF] bg-canvas p-5 transition-all hover:-translate-y-0.5 hover:border-forest-200 hover:shadow-[var(--shadow-card)]">
                <span className="grid size-11 place-items-center rounded-xl bg-white text-forest-500 shadow-sm transition group-hover:bg-forest-500 group-hover:text-white">
                  <f.icon className="size-5" />
                </span>
                <h3 className="mt-4 font-display text-lg font-semibold text-heading">{f.title}</h3>
                <p className="mt-1.5 text-sm leading-relaxed text-muted">{f.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Schemes */}
      <section id="schemes" className="mx-auto max-w-7xl px-4 py-16 sm:px-6">
        <div className="grid gap-8 lg:grid-cols-[0.9fr_1.1fr] lg:items-center">
          <div>
            <p className="section-label">Government financial assistance</p>
            <h2 className="mt-2 font-display text-3xl font-extrabold text-ink">Understand your financing before you apply</h2>
            <p className="mt-3 text-sm leading-relaxed text-muted">
              GRAM-SETU AI models the two core schemes with a 10% beneficiary contribution and 90% institutional loan. It never shows more than the scheme cap as approved eligibility.
            </p>
            <button onClick={start} className="btn-primary mt-6">Calculate my eligibility <ArrowRight className="size-4" /></button>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="card-surface">
              <span className="grid size-10 place-items-center rounded-xl bg-forest-50 text-forest-600"><Wallet className="size-5" /></span>
              <h3 className="mt-3 font-display text-lg font-semibold text-heading">Micro Finance Scheme</h3>
              <p className="mt-1 text-[13px] text-muted">Project cost up to ₹1.40 lakh</p>
              <ul className="mt-3 space-y-1.5 text-xs text-body">
                <li className="flex justify-between"><span>Max loan</span><strong>₹1,25,000</strong></li>
                <li className="flex justify-between"><span>Interest</span><strong>6.5% p.a.</strong></li>
                <li className="flex justify-between"><span>Tenure</span><strong>3 years</strong></li>
                <li className="flex justify-between"><span>Moratorium</span><strong>3 months</strong></li>
              </ul>
            </div>
            <div className="card-surface">
              <span className="grid size-10 place-items-center rounded-xl bg-emerald-brand/10 text-emerald-brand"><Landmark className="size-5" /></span>
              <h3 className="mt-3 font-display text-lg font-semibold text-heading">Term Loan Scheme</h3>
              <p className="mt-1 text-[13px] text-muted">Project cost above ₹1.40 lakh</p>
              <ul className="mt-3 space-y-1.5 text-xs text-body">
                <li className="flex justify-between"><span>Max project</span><strong>₹50 lakh</strong></li>
                <li className="flex justify-between"><span>Max loan</span><strong>₹45 lakh</strong></li>
                <li className="flex justify-between"><span>Interest</span><strong>8% p.a.</strong></li>
                <li className="flex justify-between"><span>Tenure</span><strong>7 years</strong></li>
              </ul>
            </div>
          </div>
        </div>
      </section>

      {/* Impact */}
      <section id="impact" className="bg-forest-600 py-16 text-white">
        <div className="mx-auto max-w-7xl px-4 sm:px-6">
          <div className="mx-auto max-w-2xl text-center">
            <p className="text-xs font-bold uppercase tracking-[0.16em] text-emerald-200">Impact</p>
            <h2 className="mt-2 font-display text-3xl font-extrabold">From financial assistance to financially sustainable entrepreneurship</h2>
          </div>
          <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            {IMPACT.map((item) => (
              <div key={item.title} className="rounded-2xl border border-white/10 bg-white/5 p-5 backdrop-blur">
                <span className="grid size-10 place-items-center rounded-xl bg-white/10 text-emerald-200"><item.icon className="size-5" /></span>
                <h3 className="mt-3 text-sm font-bold">{item.title}</h3>
                <p className="mt-1 text-[13px] leading-relaxed text-white">{item.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6">
        <div className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-forest-500 to-forest-700 px-6 py-12 text-center text-white sm:px-12">
          <div className="pointer-events-none absolute -right-10 -top-10 size-48 rounded-full bg-white/10 blur-2xl" />
          <h2 className="mx-auto max-w-2xl font-display text-3xl font-extrabold">Ready to find the right business for your village?</h2>
          <p className="mx-auto mt-3 max-w-xl text-sm text-white">Create a free account and get your first feasibility analysis in minutes.</p>
          <div className="mt-6 flex flex-col justify-center gap-3 sm:flex-row">
            <button onClick={start} className="inline-flex h-12 items-center justify-center gap-2 rounded-xl bg-white px-6 text-[15px] font-bold text-forest-700 transition hover:bg-emerald-50">
              Start Business Analysis <ArrowRight className="size-4" />
            </button>
            <Link to="/login" className="inline-flex h-12 items-center justify-center gap-2 rounded-xl border border-white/30 px-6 text-[15px] font-bold text-white transition hover:bg-white/10">
              <Bot className="size-4" /> Talk to the AI Advisor
            </Link>
          </div>
        </div>
      </section>

      <footer className="border-t border-[#DCE6DF] bg-white">
        <div className="mx-auto grid max-w-7xl gap-8 px-4 py-12 sm:px-6 md:grid-cols-[1.4fr_1fr_1fr_1fr]">
          <div>
            <Logo />
            <p className="mt-3 max-w-xs text-[13px] leading-relaxed text-muted">
              An AI-powered hyperlocal business intelligence and financial advisory platform for rural and semi-urban entrepreneurs.
            </p>
            <div className="mt-3 flex items-center gap-1.5 text-[13px] text-muted"><BarChart3 className="size-3.5" /> Estimates are labelled. AI advice is not loan approval.</div>
          </div>
          <div>
            <p className="text-xs font-bold uppercase tracking-wide text-ink">Platform</p>
            <ul className="mt-3 space-y-2 text-sm text-muted">
              <li><a href="#how" className="hover:text-forest-600">How it works</a></li>
              <li><a href="#features" className="hover:text-forest-600">Features</a></li>
              <li><a href="#schemes" className="hover:text-forest-600">Schemes</a></li>
              <li><Link to="/register" className="hover:text-forest-600">Get started</Link></li>
            </ul>
          </div>
          <div>
            <p className="text-xs font-bold uppercase tracking-wide text-ink">Company</p>
            <ul className="mt-3 space-y-2 text-sm text-muted">
              <li><Link to="/about" className="hover:text-forest-600">About us</Link></li>
              <li><Link to="/contact" className="hover:text-forest-600">Contact</Link></li>
              <li><Link to="/privacy" className="hover:text-forest-600">Privacy policy</Link></li>
              <li><Link to="/terms" className="hover:text-forest-600">Terms & conditions</Link></li>
            </ul>
          </div>
          <div>
            <p className="text-xs font-bold uppercase tracking-wide text-ink">Resources</p>
            <ul className="mt-3 space-y-2 text-sm text-muted">
              <li><a href="https://www.openstreetmap.org" target="_blank" rel="noreferrer" className="hover:text-forest-600">OpenStreetMap</a></li>
              <li><a href="https://www.censusindia.gov.in" target="_blank" rel="noreferrer" className="hover:text-forest-600">Census of India</a></li>
              <li><Link to="/disclaimer" className="hover:text-forest-600">Disclaimer</Link></li>
              <li><span className="flex items-center gap-1"><Store className="size-3.5" /> Built for Bharat</span></li>
            </ul>
          </div>
        </div>
        <div className="border-t border-[#DCE6DF] px-4 py-4 text-center text-[13px] text-muted">
          © {new Date().getFullYear()} GRAM-SETU AI · From Financial Assistance to Financially Sustainable Entrepreneurship.
        </div>
      </footer>
    </div>
  )
}

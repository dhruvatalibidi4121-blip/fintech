import { Link, useLocation } from "react-router-dom"
import { ArrowLeft, FileText } from "lucide-react"

const COPY: Record<string, { title: string; body: string[] }> = {
  about: {
    title: "About GRAM-SETU AI",
    body: [
      "GRAM-SETU AI is a hyperlocal business intelligence and financial advisory platform built for rural and semi-urban entrepreneurs. It brings market analysis, loan eligibility, repayment planning, government scheme guidance and AI-assisted advisory into one transparent workflow.",
      "The platform is designed to move entrepreneurs from financial assistance to financially sustainable entrepreneurship — with explainable data, honest confidence labels, and no fabricated numbers.",
      "Market signals combine live OpenStreetMap data (when available) with clearly labelled demonstration estimates. AI guidance is advisory and never an official loan approval.",
    ],
  },
  contact: {
    title: "Contact",
    body: [
      "For demo access, use the seeded accounts listed on the sign-in page. For implementation support, configure your institution details in the admin console.",
      "This is a local demonstration build. Production deployments should configure a managed database, secure secrets, and an approved LLM provider.",
      "Institutional partners can manage applications, review feasibility reports and monitor district demand from the institutional dashboard.",
    ],
  },
  privacy: {
    title: "Privacy Policy",
    body: [
      "We collect only the information needed to deliver advisory services: your account details, location, capital and enterprise preferences, and the analyses and reports you generate.",
      "Your data is used to produce market analysis, recommendations, loan calculations and feasibility reports. Consent can be updated from Profile & Settings.",
      "Secrets such as API keys are stored server-side only and are never exposed to the browser. In this demonstration build, data is stored locally in SQLite.",
    ],
  },
  terms: {
    title: "Terms of Use",
    body: [
      "GRAM-SETU AI provides planning and advisory tools. It does not lend money, sanction loans, or guarantee business outcomes.",
      "Scheme terms, interest rates and eligibility shown in the app are configurable and for planning. Always confirm current terms with the implementing institution.",
      "You are responsible for the accuracy of the information you enter and for verifying recommendations with local field checks and qualified advisors.",
    ],
  },
  disclaimer: {
    title: "Disclaimer",
    body: [
      "AI recommendations and feasibility reports are advisory. They may use demonstration estimates where official datasets are not connected.",
      "Nothing in this platform constitutes an official loan approval, a financial guarantee, or professional legal or investment advice.",
      "Always validate demand, costs, pricing and scheme eligibility with the relevant institution and local experts before making commitments.",
    ],
  },
}

export default function StaticPage({ page }: { page?: string }) {
  const { pathname } = useLocation()
  const key = page ?? pathname.replace(/^\//, "")
  const content = COPY[key] ?? { title: "GRAM-SETU AI", body: ["This page is part of the GRAM-SETU AI platform."] }
  return (
    <div className="mx-auto max-w-3xl px-6 py-16">
      <Link to="/" className="inline-flex items-center gap-1.5 text-sm font-semibold text-muted hover:text-forest-600"><ArrowLeft className="size-4" /> Home</Link>
      <div className="mt-6 card-surface">
        <span className="inline-flex items-center gap-2 rounded-full bg-forest-50 px-3 py-1 text-xs font-bold text-forest-600"><FileText className="size-3.5" /> Information</span>
        <h1 className="mt-4 font-display text-3xl font-extrabold tracking-tight text-ink">{content.title}</h1>
        <div className="mt-4 space-y-3">
          {content.body.map((p) => <p key={p} className="text-sm leading-relaxed text-muted">{p}</p>)}
        </div>
        <div className="mt-6 flex gap-3">
          <Link to="/register" className="btn-primary">Get started</Link>
          <Link to="/dashboard/schemes" className="btn-secondary">View schemes</Link>
        </div>
      </div>
    </div>
  )
}

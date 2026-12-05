import { useEffect, useMemo, useState } from "react"
import { AlertTriangle, CheckCircle2, ExternalLink, HandCoins, Landmark, Loader2, Send, ShieldCheck } from "lucide-react"
import toast from "react-hot-toast"
import { api, apiError } from "@/lib/api"
import { useAuth } from "@/contexts/AuthContext"
import { useI18n } from "@/lib/i18n"
import type { BankConnectStatus, BankProduct, LoanEnquiry, PartnerProductsResponse } from "@/lib/types"
import { formatDate, inr } from "@/lib/utils"
import { PageHeader } from "@/components/shared"
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog"

type OfficialScheme = {
  code: string; name: string; ministry: string; target_group: string; loan_details: string;
  benefits: string[]; documents: string[]; official_url: string; image_note: string;
}
type LocalRule = { code: string; name: string; description: string; max_project_cost: number; max_loan_amount: number; interest_rate: number; tenure_years: number; moratorium_months: number; beneficiary_contribution_pct: number; official_url: string }
type EligibilityMatch = { scheme_code: string; scheme_name: string; eligible: boolean; required_margin: number; max_loan_amount: number; interest_rate: number; reasons: string[] }
type EligibilityResult = {
  matches: EligibilityMatch[]
  recommended_scheme: EligibilityMatch | null
  disclaimer: string
}

const COPY = {
  en: {
    title: "Financial Assistance & Bank Connect",
    desc: "Explore official government schemes, check indicative eligibility, compare loan products, and submit a consent-based enquiry to a bank/institution.",
    official: "Official government scheme references",
    officialNote: "Details are reference links to official government portals. Verify latest eligibility/rates on the official site before applying.",
    local: "Platform scheme rules (used by calculator)",
    products: "Bank loan products / demo listings",
    productNote: "Listings are for planning and lead capture. Rates/approval depend on lender verification. No fake approval or guaranteed rates.",
    eligibility: "Eligibility checker",
    connect: "Connect with Bank",
    enquiries: "My loan enquiries",
    consent: "I consent to share my details with the selected bank/institution for this enquiry. I understand this platform does not guarantee loan approval.",
    submit: "Submit enquiry",
    pending: "No real-time bank API is connected. Enquiries are stored as Pending Bank Integration.",
    revenue: "Revenue model (transparent)",
  },
  kn: {
    title: "ಹಣಕಾಸು ಸಹಾಯ ಮತ್ತು ಬ್ಯಾಂಕ್ ಸಂಪರ್ಕ",
    desc: "ಅಧಿಕೃತ ಸರ್ಕಾರಿ ಯೋಜನೆಗಳನ್ನು ನೋಡಿ, ಸೂಚಕ ಅರ್ಹತೆ ಪರಿಶೀಲಿಸಿ, ಸಾಲ ಉತ್ಪನ್ನಗಳನ್ನು ಹೋಲಿಸಿ ಮತ್ತು ಒಪ್ಪಿಗೆಯೊಂದಿಗೆ ಬ್ಯಾಂಕ್/ಸಂಸ್ಥೆಗೆ ವಿನಂತಿ ಸಲ್ಲಿಸಿ.",
    official: "ಅಧಿಕೃತ ಸರ್ಕಾರಿ ಯೋಜನೆ ಉಲ್ಲೇಖಗಳು",
    officialNote: "ವಿವರಗಳು ಅಧಿಕೃತ ಸರ್ಕಾರಿ ಪೋರ್ಟಲ್‌ಗಳ ಉಲ್ಲೇಖಗಳು. ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ಮೊದಲು ಅಧಿಕೃತ ಸೈಟ್‌ನಲ್ಲಿ ಇತ್ತೀಚಿನ ನಿಯಮಗಳನ್ನು ಪರಿಶೀಲಿಸಿ.",
    local: "ಪ್ಲಾಟ್‌ಫಾರ್ಮ್ ಯೋಜನೆ ನಿಯಮಗಳು (ಕ್ಯಾಲ್ಕುಲೇಟರ್)",
    products: "ಬ್ಯಾಂಕ್ ಸಾಲ ಉತ್ಪನ್ನಗಳು / ಡೆಮೋ ಪಟ್ಟಿಗಳು",
    productNote: "ಪಟ್ಟಿಗಳು ಯೋಜನೆ ಮತ್ತು ಸಂಪರ್ಕಕ್ಕಾಗಿ ಮಾತ್ರ. ದರ/ಅನುಮೋದನೆ ಬ್ಯಾಂಕ್ ಪರಿಶೀಲನೆಗೆ ಒಳಪಟ್ಟಿರುತ್ತದೆ. ನಕಲಿ ಅನುಮೋದನೆ ಇಲ್ಲ.",
    eligibility: "ಅರ್ಹತೆ ಪರಿಶೀಲನೆ",
    connect: "ಬ್ಯಾಂಕ್‌ಗೆ ಸಂಪರ್ಕಿಸಿ",
    enquiries: "ನನ್ನ ಸಾಲ ವಿನಂತಿಗಳು",
    consent: "ಈ ವಿನಂತಿಗಾಗಿ ನನ್ನ ವಿವರಗಳನ್ನು ಆಯ್ಕೆ ಮಾಡಿದ ಬ್ಯಾಂಕ್/ಸಂಸ್ಥೆಯೊಂದಿಗೆ ಹಂಚಿಕೊಳ್ಳಲು ನಾನು ಒಪ್ಪುತ್ತೇನೆ. ಸಾಲ ಅನುಮೋದನೆ ಖಾತ್ರಿ ಇಲ್ಲ ಎಂದು ನನಗೆ ತಿಳಿದಿದೆ.",
    submit: "ವಿನಂತಿ ಸಲ್ಲಿಸಿ",
    pending: "ನೈಜ-ಸಮಯ ಬ್ಯಾಂಕ್ API ಸಂಪರ್ಕ ಇಲ್ಲ. ವಿನಂತಿಗಳನ್ನು Pending Bank Integration ಎಂದು ಸಂಗ್ರಹಿಸಲಾಗುತ್ತದೆ.",
    revenue: "ಆದಾಯ ಮಾದರಿ (ಪಾರದರ್ಶಕ)",
  },
  hi: {
    title: "वित्तीय सहायता और बैंक कनेक्ट",
    desc: "आधिकारिक सरकारी योजनाएं देखें, संकेतात्मक पात्रता जांचें, ऋण उत्पाद तुलना करें, और सहमति के साथ बैंक/संस्था को enquiry भेजें।",
    official: "आधिकारिक सरकारी योजना संदर्भ",
    officialNote: "विवरण आधिकारिक सरकारी पोर्टल के संदर्भ हैं। आवेदन से पहले आधिकारिक साइट पर नवीनतम नियम/दरें जांचें।",
    local: "प्लेटफ़ॉर्म योजना नियम (कैल्कुलेटर)",
    products: "बैंक ऋण उत्पाद / डेमो सूची",
    productNote: "सूचियाँ योजना और संपर्क के लिए हैं। दर/स्वीकृति बैंक सत्यापन पर निर्भर है। कोई फर्जी स्वीकृति नहीं।",
    eligibility: "पात्रता जांच",
    connect: "बैंक से जुड़ें",
    enquiries: "मेरी ऋण enquiries",
    consent: "मैं इस enquiry के लिए चयनित बैंक/संस्था के साथ अपना विवरण साझा करने की सहमति देता/देती हूँ। मैं समझता/समझती हूँ कि प्लेटफ़ॉर्म ऋण स्वीकृति की गारंटी नहीं देता।",
    submit: "Enquiry भेजें",
    pending: "कोई वास्तविक-समय बैंक API जुड़ा नहीं है। Enquiries को Pending Bank Integration के रूप में सहेजा जाता है।",
    revenue: "रेवेन्यू मॉडल (पारदर्शी)",
  },
} as const

export default function FinancialAssistance() {
  const { user } = useAuth()
  const { lang } = useI18n()
  const t = COPY[lang] ?? COPY.en
  const [loading, setLoading] = useState(true)
  const [official, setOfficial] = useState<OfficialScheme[]>([])
  const [localRules, setLocalRules] = useState<LocalRule[]>([])
  const [products, setProducts] = useState<BankProduct[]>([])
  const [enquiries, setEnquiries] = useState<LoanEnquiry[]>([])
  const [connectStatus, setConnectStatus] = useState<BankConnectStatus | null>(null)
  const [partnerProducts, setPartnerProducts] = useState<PartnerProductsResponse | null>(null)
  const [selected, setSelected] = useState<BankProduct | null>(null)
  const [eligibility, setEligibility] = useState<EligibilityResult | null>(null)
  const [checking, setChecking] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [form, setForm] = useState({
    project_cost: 500000, available_margin: user?.profile?.available_capital || 50000, requested_amount: 450000,
    business_type: user?.profile?.preferred_category || "agriculture", business_name: "", purpose: "",
    applicant_name: user?.full_name || "", applicant_mobile: user?.mobile || "", applicant_email: user?.email || "",
    location_label: [user?.profile?.village, user?.profile?.district, user?.profile?.state].filter(Boolean).join(", "),
    consent_to_share: false,
  })

  async function load() {
    setLoading(true)
    try {
      const [s, p, e, c] = await Promise.all([
        api.get("/financial/schemes"),
        api.get<BankProduct[]>("/financial/bank-products"),
        api.get<LoanEnquiry[]>("/financial/enquiries"),
        api.get<BankConnectStatus>("/financial/connect-status"),
      ])
      setOfficial(s.data.official_reference_schemes || [])
      setLocalRules(s.data.local_rules || [])
      setProducts(p.data)
      setEnquiries(e.data)
      setConnectStatus(c.data)
      try {
        const pp = await api.get<PartnerProductsResponse>("/financial/partner/loan-products")
        setPartnerProducts(pp.data)
      } catch {
        setPartnerProducts(null)
      }
    } catch (err) { toast.error(apiError(err)) } finally { setLoading(false) }
  }
  useEffect(() => { load() }, [])

  async function runEligibility() {
    setChecking(true)
    try {
      const { data } = await api.post<EligibilityResult>("/financial/eligibility-check", {
        project_cost: form.project_cost, available_margin: form.available_margin, requested_amount: form.requested_amount, business_type: form.business_type,
      })
      setEligibility(data)
    } catch (err) { toast.error(apiError(err)) } finally { setChecking(false) }
  }

  async function submitEnquiry() {
    if (!selected) return
    if (!form.consent_to_share) { toast.error("Consent is required before sharing details."); return }
    setSubmitting(true)
    // Bank-partner API products are not stored in our local catalog, so only
    // send a catalog id for locally-listed products and always send the
    // bank/product names for a traceable enquiry.
    const localProduct = products.find((p) => p.id === selected.id)
    try {
      const { data } = await api.post<LoanEnquiry>("/financial/enquiries", {
        bank_product_id: localProduct?.id,
        institution_id: localProduct?.institution_id ?? undefined,
        bank_name: selected.bank_name,
        product_name: selected.product_name,
        scheme_code: eligibility?.recommended_scheme?.scheme_code || "",
        business_name: form.business_name,
        business_type: form.business_type,
        requested_amount: form.requested_amount,
        purpose: form.purpose,
        applicant_name: form.applicant_name,
        applicant_mobile: form.applicant_mobile,
        applicant_email: form.applicant_email,
        location_label: form.location_label,
        consent_to_share: true,
        consent_text: "User explicitly consented to share enquiry details with selected bank/institution for contact and eligibility review.",
      })
      toast.success(
        data.status === "Submitted to Partner"
          ? "Enquiry submitted to the bank partner"
          : data.status === "Demo Enquiry"
            ? "Demo enquiry created (simulated — no real bank contacted)"
            : "Enquiry saved as Pending Bank Integration"
      )
      setSelected(null)
      setForm((f) => ({ ...f, consent_to_share: false, purpose: "" }))
      load()
    } catch (err) { toast.error(apiError(err)) } finally { setSubmitting(false) }
  }

  const revenue = useMemo(() => ([
    { name: "Feasibility report (paid PDF)", value: "Configurable / recorded only", note: "Charge only when real payment is integrated." },
    { name: "Subscription", value: "Configurable / recorded only", note: "For advanced planning features." },
    { name: "Bank lead/referral fee", value: "Configurable / recorded only", note: "Only with disclosed partner agreement." },
    { name: "Featured listing", value: "Configurable / recorded only", note: "Clearly labeled sponsored listing." },
  ]), [])

  const statusTone =
    connectStatus?.indicator === "green"
      ? { border: "border-forest-200", bg: "bg-forest-50", text: "text-forest-900", dot: "bg-emerald-500" }
      : connectStatus?.indicator === "yellow"
        ? { border: "border-amber-200", bg: "bg-amber-50", text: "text-amber-900", dot: "bg-amber-400" }
        : { border: "border-red-200", bg: "bg-red-50", text: "text-red-900", dot: "bg-red-500" }
  const indicatorEmoji =
    connectStatus?.indicator === "green" ? "🟢" : connectStatus?.indicator === "yellow" ? "🟡" : "🔴"
  const submitLabel =
    connectStatus?.state === "live" ? "Apply" : connectStatus?.state === "demo" ? "Submit demo enquiry" : "Express interest"
  const applicationProcess =
    connectStatus?.state === "live"
      ? "After explicit consent, the enquiry is submitted through the secured bank partner API and a partner reference is stored."
      : connectStatus?.state === "demo"
        ? "Demo only: a simulated reference is stored. No real bank is contacted and no approval is implied."
        : "Your enquiry is stored locally for follow-up. No bank application is submitted while integration is pending."

  return (
    <div className="space-y-6">
      <PageHeader icon={HandCoins} eyebrow="Finance & support" title={t.title} description={t.desc} />
      <div className={`rounded-xl border p-3 text-[13px] ${statusTone.border} ${statusTone.bg} ${statusTone.text}`}>
        <div className="flex items-start gap-2">
          <span className={`mt-1 size-2.5 shrink-0 rounded-full ${statusTone.dot}`} />
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <b>Bank Integration Status:</b>
              <span className="rounded-full bg-white/70 px-2 py-0.5 text-[12px] font-bold">
                {indicatorEmoji} {connectStatus?.label ?? "Checking…"}
              </span>
              {connectStatus?.provider && <span className="text-[12px]">Provider: {connectStatus.provider}</span>}
            </div>
            <p>{connectStatus?.message ?? t.pending}</p>
            {!!connectStatus?.requirements?.length && (
              <ul className="list-disc pl-5 text-[12px]">
                {connectStatus.requirements.map((r) => <li key={r}>{r}</li>)}
              </ul>
            )}
          </div>
        </div>
      </div>
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-[13px] text-amber-900">
        <div className="flex items-start gap-2"><AlertTriangle className="mt-0.5 size-4 shrink-0" /> <div><b>Important:</b> Loan eligibility and repayment outputs are indicative planning estimates, not lender approval. {connectStatus?.state === "demo" && "This platform is currently in demo mode; no real bank is contacted."}</div></div>
      </div>

      <div className="card-surface">
        <h2 className="font-display text-[17px] font-semibold text-heading">{t.official}</h2>
        <p className="mt-1 text-[13px] text-muted">{t.officialNote}</p>
        <div className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {official.map((s) => (
            <div key={s.code} className="rounded-xl border border-[#DCE6DF] bg-white p-4">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="text-[12px] font-bold uppercase tracking-wide text-forest-600">{s.ministry}</p>
                  <h3 className="mt-1 text-sm font-bold text-heading">{s.name}</h3>
                </div>
                <div className="grid size-11 place-items-center rounded-xl bg-forest-50 text-forest-700"><Landmark className="size-5" /></div>
              </div>
              <p className="mt-2 text-[13px] text-muted"><span className="font-semibold text-ink">Target:</span> {s.target_group}</p>
              <p className="mt-1 text-[13px] text-muted"><span className="font-semibold text-ink">Loan/support:</span> {s.loan_details}</p>
              <div className="mt-2">
                <p className="text-[12px] font-semibold text-ink">Benefits</p>
                <ul className="mt-1 list-disc pl-4 text-[13px] text-muted">{s.benefits.slice(0,3).map((b)=><li key={b}>{b}</li>)}</ul>
              </div>
              <div className="mt-2">
                <p className="text-[12px] font-semibold text-ink">Required documents</p>
                <p className="text-[13px] text-muted">{s.documents.slice(0,3).join(" • ")}</p>
              </div>
              <div className="mt-3 flex items-center justify-between gap-2">
                <a href={s.official_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-[13px] font-semibold text-forest-700 hover:underline">Official portal <ExternalLink className="size-3.5" /></a>
                <span className="text-[11px] text-muted">Verify on official site</span>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <div className="card-surface">
          <h2 className="font-display text-[17px] font-semibold text-heading">{t.local}</h2>
          <div className="mt-3 space-y-3">
            {localRules.map((s) => (
              <div key={s.code} className="rounded-xl border border-[#EAF1EC] p-3">
                <div className="flex items-center justify-between gap-2"><p className="font-semibold text-ink">{s.name}</p><span className="rounded-full bg-forest-50 px-2 py-0.5 text-[11px] font-bold text-forest-700">{s.code}</span></div>
                <p className="mt-1 text-[13px] text-muted">{s.description}</p>
                <div className="mt-2 grid grid-cols-2 gap-2 text-[13px] sm:grid-cols-4">
                  <div><span className="text-muted">Max project</span><p className="font-semibold text-ink">{inr(s.max_project_cost, true)}</p></div>
                  <div><span className="text-muted">Max loan</span><p className="font-semibold text-ink">{inr(s.max_loan_amount, true)}</p></div>
                  <div><span className="text-muted">Interest</span><p className="font-semibold text-ink">{s.interest_rate}%</p></div>
                  <div><span className="text-muted">Tenure</span><p className="font-semibold text-ink">{s.tenure_years}y / {s.moratorium_months}m mor.</p></div>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="card-surface">
          <h2 className="font-display text-[17px] font-semibold text-heading">{t.eligibility}</h2>
          <p className="text-[13px] text-muted">Indicative only. Final eligibility depends on lender/institution verification.</p>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            <label className="text-sm"><span className="field-label">Project cost (₹)</span><input className="field-input" type="number" value={form.project_cost} onChange={(e)=>setForm({...form, project_cost:Number(e.target.value)})} /></label>
            <label className="text-sm"><span className="field-label">Available margin (₹)</span><input className="field-input" type="number" value={form.available_margin} onChange={(e)=>setForm({...form, available_margin:Number(e.target.value)})} /></label>
            <label className="text-sm"><span className="field-label">Requested loan (₹)</span><input className="field-input" type="number" value={form.requested_amount} onChange={(e)=>setForm({...form, requested_amount:Number(e.target.value)})} /></label>
            <label className="text-sm"><span className="field-label">Business type</span><input className="field-input" value={form.business_type} onChange={(e)=>setForm({...form, business_type:e.target.value})} /></label>
          </div>
          <button onClick={runEligibility} disabled={checking} className="btn-primary mt-3">{checking ? <Loader2 className="size-4 animate-spin" /> : <CheckCircle2 className="size-4" />} Check eligibility</button>
          {eligibility && (
            <div className="mt-4 space-y-2">
              {eligibility.recommended_scheme && <div className="rounded-lg border border-forest-200 bg-forest-50 p-3 text-[13px] text-forest-900"><b>Recommended (indicative):</b> {eligibility.recommended_scheme.scheme_name}</div>}
              {eligibility.matches?.map((m) => (
                <div key={m.scheme_code} className={`rounded-lg border p-3 text-[13px] ${m.eligible ? "border-forest-100 bg-white" : "border-[#F1E3D3] bg-[#FFF9F2]"}`}>
                  <div className="flex items-center justify-between gap-2"><span className="font-semibold text-ink">{m.scheme_name}</span><span className={`rounded-full px-2 py-0.5 text-[11px] font-bold ${m.eligible ? "bg-forest-50 text-forest-700" : "bg-amber-100 text-amber-800"}`}>{m.eligible ? "Indicatively eligible" : "Needs review"}</span></div>
                  <p className="mt-1 text-muted">{m.reasons?.join(" ")}</p>
                </div>
              ))}
              <p className="text-[12px] text-muted">{eligibility.disclaimer}</p>
            </div>
          )}
        </div>
      </div>

      <div className="card-surface">
        <div className="flex items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-[17px] font-semibold text-heading">{t.products}</h2>
            <p className="text-[13px] text-muted">{t.productNote}</p>
          </div>
        </div>
        <div className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {loading ? <div className="text-sm text-muted">Loading…</div> : products.map((p) => (
            <div key={p.id} className="rounded-xl border border-[#DCE6DF] bg-white p-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="text-[12px] font-bold uppercase tracking-wide text-muted">{p.bank_name}</p>
                  <h3 className="mt-1 font-semibold text-heading">{p.product_name}</h3>
                </div>
                {p.is_demo && <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold text-amber-800">DEMO LISTING</span>}
              </div>
              <p className="mt-2 text-[13px] text-muted">{p.description}</p>
              <div className="mt-3 grid grid-cols-2 gap-2 text-[13px]">
                <div className="rounded-lg bg-canvas p-2"><span className="text-muted">Loan range</span><p className="font-semibold text-ink">{inr(p.min_loan_amount,true)} - {inr(p.max_loan_amount,true)}</p></div>
                <div className="rounded-lg bg-canvas p-2"><span className="text-muted">Tenure</span><p className="font-semibold text-ink">{p.tenure_months_min || "—"}-{p.tenure_months_max || "—"} months</p></div>
              </div>
              <p className="mt-2 text-[13px] text-muted"><span className="font-semibold text-ink">Interest:</span> {p.interest_rate_min || p.interest_rate_max ? `${p.interest_rate_min}% - ${p.interest_rate_max}%` : "As per bank / verify official site"}</p>
              <p className="mt-1 text-[13px] text-muted"><span className="font-semibold text-ink">Processing fee:</span> {p.processing_fee_note}</p>
              {!!p.eligibility?.length && (
                <div className="mt-2">
                  <p className="text-[12px] font-semibold text-ink">Eligibility</p>
                  <ul className="mt-0.5 list-disc pl-4 text-[13px] text-muted">{p.eligibility.slice(0,3).map((e)=><li key={e}>{e}</li>)}</ul>
                </div>
              )}
              {!!p.required_documents?.length && (
                <div className="mt-2">
                  <p className="text-[12px] font-semibold text-ink">Required documents</p>
                  <p className="text-[13px] text-muted">{p.required_documents.slice(0,4).join(" • ")}</p>
                </div>
              )}
              <p className="mt-2 text-[12px] text-muted"><span className="font-semibold text-ink">Application process:</span> {applicationProcess}</p>
              <div className="mt-3 flex items-center justify-between gap-2">
                {p.official_url ? <a href={p.official_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-[13px] font-semibold text-forest-700 hover:underline">Official site <ExternalLink className="size-3.5" /></a> : <span />}
                <button className="btn-secondary !py-1.5 !px-3 text-[13px]" onClick={() => setSelected(p)}><Send className="size-3.5" /> {submitLabel}</button>
              </div>
            </div>
          ))}
        </div>
      </div>

      {!!partnerProducts?.products?.length && (
        <div className="card-surface">
          <div className="flex items-center justify-between gap-3">
            <div>
              <h2 className="font-display text-[17px] font-semibold text-heading">Bank partner API products</h2>
              <p className="text-[13px] text-muted">
                {partnerProducts.simulated
                  ? "Simulated products returned in demo mode. No real bank is connected."
                  : "Products retrieved live from the configured bank partner."}
              </p>
            </div>
            <span className={`rounded-full px-2 py-0.5 text-[11px] font-bold ${partnerProducts.simulated ? "bg-amber-100 text-amber-800" : "bg-forest-50 text-forest-700"}`}>
              {partnerProducts.simulated ? "SIMULATED" : "LIVE"}
            </span>
          </div>
          <div className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {partnerProducts.products.map((p) => (
              <div key={p.id} className="rounded-xl border border-[#DCE6DF] bg-white p-4">
                <p className="text-[12px] font-bold uppercase tracking-wide text-muted">{p.bank_name}</p>
                <h3 className="mt-1 font-semibold text-heading">{p.product_name}</h3>
                <p className="mt-2 text-[13px] text-muted">{p.description}</p>
                <div className="mt-3 grid grid-cols-2 gap-2 text-[13px]">
                  <div className="rounded-lg bg-canvas p-2"><span className="text-muted">Loan range</span><p className="font-semibold text-ink">{inr(p.min_loan_amount,true)} - {inr(p.max_loan_amount,true)}</p></div>
                  <div className="rounded-lg bg-canvas p-2"><span className="text-muted">Tenure</span><p className="font-semibold text-ink">{p.tenure_months_min || "—"}-{p.tenure_months_max || "—"} months</p></div>
                </div>
                <p className="mt-2 text-[13px] text-muted"><span className="font-semibold text-ink">Interest:</span> {p.interest_rate_min || p.interest_rate_max ? `${p.interest_rate_min}% - ${p.interest_rate_max}%` : "As per partner"}</p>
                {!!p.eligibility?.length && <p className="mt-1 text-[13px] text-muted"><span className="font-semibold text-ink">Eligibility:</span> {p.eligibility.slice(0,3).join(" • ")}</p>}
                {!!p.required_documents?.length && <p className="mt-1 text-[13px] text-muted"><span className="font-semibold text-ink">Documents:</span> {p.required_documents.slice(0,3).join(" • ")}</p>}
                {p.official_url && <a href={p.official_url} target="_blank" rel="noreferrer" className="mt-2 inline-flex items-center gap-1 text-[13px] font-semibold text-forest-700 hover:underline">Partner site <ExternalLink className="size-3.5" /></a>}
                <div className="mt-3 flex items-center justify-end">
                  <button className="btn-secondary !py-1.5 !px-3 text-[13px]" onClick={() => setSelected(p)}><Send className="size-3.5" /> {submitLabel}</button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-2">
        <div className="card-surface">
          <h2 className="font-display text-[17px] font-semibold text-heading">{t.enquiries}</h2>
          <div className="mt-3 space-y-2">
            {enquiries.length === 0 && <p className="text-sm text-muted">No enquiries yet.</p>}
            {enquiries.map((e) => (
              <div key={e.id} className="rounded-xl border border-[#EAF1EC] p-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="font-semibold text-ink">{String(e.meta?.bank_name || "Bank/Institution")} {e.meta?.product_name ? `— ${String(e.meta.product_name)}` : ""}</p>
                    <p className="text-[13px] text-muted">{e.business_name || e.business_type || "Business"} • {inr(e.requested_amount)} • {formatDate(e.created_at)}</p>
                  </div>
                  <span className="rounded-full bg-canvas px-2 py-1 text-[11px] font-bold text-muted">{e.status}</span>
                </div>
                {e.bank_comment && <p className="mt-2 text-[13px] text-muted"><span className="font-semibold text-ink">Comment:</span> {e.bank_comment}</p>}
              </div>
            ))}
          </div>
        </div>
        <div className="card-surface">
          <h2 className="font-display text-[17px] font-semibold text-heading">{t.revenue}</h2>
          <p className="text-[13px] text-muted">No fake revenue numbers shown. Values below are model options; actual revenue should come from recorded transactions.</p>
          <div className="mt-3 space-y-2">
            {revenue.map((r) => (
              <div key={r.name} className="rounded-xl border border-[#EAF1EC] p-3">
                <div className="flex items-center justify-between gap-2"><p className="font-semibold text-ink">{r.name}</p><span className="text-[12px] font-bold text-forest-700">{r.value}</span></div>
                <p className="mt-1 text-[13px] text-muted">{r.note}</p>
              </div>
            ))}
          </div>
          <div className="mt-4 rounded-xl bg-canvas p-3 text-[13px] text-muted">
            <div className="flex items-center gap-2 font-semibold text-ink"><ShieldCheck className="size-4 text-forest-600" /> Security & compliance</div>
            <ul className="mt-2 list-disc pl-5 space-y-1">
              <li>Role-based access is enforced by backend roles.</li>
              <li>Bank lead sharing requires explicit consent.</li>
              <li>{connectStatus?.state === "live" ? `Consented enquiries are submitted to ${connectStatus.provider || "the bank partner"} over HTTPS.` : connectStatus?.state === "demo" ? "Demo mode: submissions are simulated and clearly labelled; no real bank is contacted." : "No real bank API connected: enquiries remain Pending Bank Integration."}</li>
              <li>Do not collect/store unnecessary sensitive data; use HTTPS and lender-side KYC/RBI-compliant flows for production.</li>
            </ul>
          </div>
        </div>
      </div>

      <Dialog open={!!selected} onOpenChange={(o) => !o && setSelected(null)}>
        <DialogContent className="max-w-2xl">
          <DialogHeader><DialogTitle>{submitLabel}{selected ? ` — ${selected.bank_name}` : ""}</DialogTitle></DialogHeader>
          {selected && (
            <div className="space-y-3">
              <div className={`rounded-lg p-3 text-[13px] ${statusTone.border} ${statusTone.bg} ${statusTone.text}`}>
                <b>{connectStatus?.label ?? "Pending Bank Integration"}:</b> {applicationProcess}
              </div>
              <div className="rounded-lg bg-canvas p-3 text-[13px] text-muted"><b className="text-ink">{selected.product_name}</b><div>{selected.description}</div></div>
              <div className="grid gap-3 sm:grid-cols-2">
                <label className="text-sm"><span className="field-label">Business name</span><input className="field-input" value={form.business_name} onChange={(e)=>setForm({...form,business_name:e.target.value})} /></label>
                <label className="text-sm"><span className="field-label">Requested amount (₹)</span><input className="field-input" type="number" value={form.requested_amount} onChange={(e)=>setForm({...form,requested_amount:Number(e.target.value)})} /></label>
                <label className="text-sm"><span className="field-label">Applicant name</span><input className="field-input" value={form.applicant_name} onChange={(e)=>setForm({...form,applicant_name:e.target.value})} /></label>
                <label className="text-sm"><span className="field-label">Mobile</span><input className="field-input" value={form.applicant_mobile} onChange={(e)=>setForm({...form,applicant_mobile:e.target.value})} /></label>
                <label className="text-sm"><span className="field-label">Email</span><input className="field-input" value={form.applicant_email} onChange={(e)=>setForm({...form,applicant_email:e.target.value})} /></label>
                <label className="text-sm"><span className="field-label">Location</span><input className="field-input" value={form.location_label} onChange={(e)=>setForm({...form,location_label:e.target.value})} /></label>
              </div>
              <label className="text-sm block"><span className="field-label">Purpose / notes</span><textarea className="field-input min-h-24" value={form.purpose} onChange={(e)=>setForm({...form,purpose:e.target.value})} /></label>
              <label className="flex items-start gap-2 rounded-lg border border-[#DCE6DF] p-3 text-[13px] text-muted">
                <input type="checkbox" className="mt-1" checked={form.consent_to_share} onChange={(e)=>setForm({...form,consent_to_share:e.target.checked})} />
                <span>
                  {connectStatus?.state === "live"
                    ? t.consent
                    : connectStatus?.state === "demo"
                      ? "I understand this is a simulated demo submission and that no real bank is contacted or application filed."
                      : "I understand this is stored as an enquiry for follow-up and is not submitted to a bank while integration is pending."}
                </span>
              </label>
              <div className="flex justify-end gap-2">
                <button className="btn-secondary" onClick={()=>setSelected(null)}>Cancel</button>
                <button className="btn-primary" onClick={submitEnquiry} disabled={submitting}>{submitting ? <Loader2 className="size-4 animate-spin" /> : <Send className="size-4" />} {submitLabel}</button>
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  )
}

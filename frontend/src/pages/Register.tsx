import { useState } from "react"
import { Link, useNavigate } from "react-router-dom"
import { ArrowLeft, ArrowRight, CheckCircle2, Loader2, ShieldCheck, Sparkles } from "lucide-react"
import toast from "react-hot-toast"
import { Logo } from "@/components/Logo"
import { useAuth } from "@/contexts/AuthContext"
import { api, apiError } from "@/lib/api"
import { LANGUAGES } from "@/lib/i18n"

const STATES = [
  "Karnataka", "Andhra Pradesh", "Telangana", "Tamil Nadu", "Kerala", "Maharashtra",
  "Madhya Pradesh", "Gujarat", "Rajasthan", "Uttar Pradesh", "Bihar", "Odisha",
  "West Bengal", "Punjab", "Haryana", "Assam", "Chhattisgarh", "Jharkhand", "Other",
]

export default function Register() {
  const { register, login } = useAuth()
  const navigate = useNavigate()
  const [step, setStep] = useState<"form" | "verify">("form")
  const [loading, setLoading] = useState(false)
  const [code, setCode] = useState("")
  const [emailForVerify, setEmailForVerify] = useState("")
  const [password, setPassword] = useState("")
  const [form, setForm] = useState({
    full_name: "",
    mobile: "",
    email: "",
    password: "",
    state: "Karnataka",
    district: "",
    block: "",
    gram_panchayat: "",
    village: "",
    language: "en",
    role: "entrepreneur",
  })

  const update = (k: keyof typeof form, v: string) => setForm((f) => ({ ...f, [k]: v }))

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault()
    setLoading(true)
    try {
      const data = await register(form)
      setEmailForVerify(form.email)
      setPassword(form.password)
      if (typeof data.verification_code === "string") setCode(data.verification_code)
      toast.success("Account created — verify to continue")
      setStep("verify")
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setLoading(false)
    }
  }

  async function verify(e: React.FormEvent) {
    e.preventDefault()
    setLoading(true)
    try {
      await api.post("/auth/verify", { email: emailForVerify, code })
      toast.success("Verified! Logging you in…")
      const user = await login(emailForVerify, password)
      navigate(user.role === "institutional_officer" ? "/institutional" : "/dashboard", { replace: true })
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-canvas">
      <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
        <div className="flex items-center justify-between">
          <Logo />
          <Link to="/login" className="text-sm font-semibold text-forest-600 hover:underline">Already have an account? Log in</Link>
        </div>

        <div className="mt-8 grid gap-8 lg:grid-cols-[0.85fr_1.15fr]">
          <div className="hidden lg:block">
            <span className="inline-flex items-center gap-2 rounded-full border border-forest-200 bg-white px-3 py-1.5 text-xs font-bold text-forest-600"><Sparkles className="size-3.5" /> Join GRAM-SETU AI</span>
            <h1 className="mt-4 font-display text-3xl font-extrabold leading-tight text-ink">Your village. Your business. Your plan.</h1>
            <p className="mt-3 text-sm leading-relaxed text-muted">
              Create a free profile to access market intelligence, AI recommendations, loan planning and downloadable feasibility reports.
            </p>
            <div className="mt-6 space-y-3">
              {["Save and revisit every analysis", "Download professional PDF reports", "Multilingual voice-enabled AI advisor"].map((t) => (
                <div key={t} className="flex items-center gap-2.5 text-sm text-body"><CheckCircle2 className="size-4 shrink-0 text-emerald-brand" /> {t}</div>
              ))}
            </div>
            <div className="mt-8 rounded-2xl border border-[#DCE6DF] bg-white p-4">
              <div className="flex items-center gap-2 text-xs font-bold text-forest-600"><ShieldCheck className="size-4" /> Your data stays private</div>
              <p className="mt-1.5 text-[13px] leading-relaxed text-muted">Personal financial information is visible only to you and, if you choose to apply, your selected institution.</p>
            </div>
          </div>

          <div className="card-surface">
            {step === "form" ? (
              <>
                <Link to="/" className="mb-4 inline-flex items-center gap-1.5 text-xs font-semibold text-muted hover:text-forest-600"><ArrowLeft className="size-3.5" /> Back</Link>
                <h2 className="font-display text-xl font-extrabold text-ink">Create your account</h2>
                <p className="mt-1 text-sm text-muted">Tell us a little about you and your enterprise.</p>
                <form onSubmit={onSubmit} className="mt-5 space-y-4">
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div>
                      <label className="field-label">Full name</label>
                      <input required value={form.full_name} onChange={(e) => update("full_name", e.target.value)} className="field-input" placeholder="Asha Kumar" />
                    </div>
                    <div>
                      <label className="field-label">Mobile number</label>
                      <input required value={form.mobile} onChange={(e) => update("mobile", e.target.value)} className="field-input" placeholder="98765 43210" inputMode="tel" />
                    </div>
                  </div>
                  <div>
                    <label className="field-label">Email address</label>
                    <input type="email" required value={form.email} onChange={(e) => update("email", e.target.value)} className="field-input" placeholder="you@example.com" />
                  </div>
                  <div>
                    <label className="field-label">Password</label>
                    <input type="password" required minLength={8} maxLength={72} value={form.password} onChange={(e) => update("password", e.target.value)} className="field-input" placeholder="At least 8 characters" />
                  </div>

                  <div className="rounded-xl border border-[#EAF1EC] bg-canvas p-3">
                    <p className="mb-2 text-xs font-bold uppercase tracking-wide text-muted">Location</p>
                    <div className="grid gap-3 sm:grid-cols-2">
                      <div>
                        <label className="field-label !text-xs">State</label>
                        <select value={form.state} onChange={(e) => update("state", e.target.value)} className="field-input">
                          {STATES.map((s) => <option key={s}>{s}</option>)}
                        </select>
                      </div>
                      <div>
                        <label className="field-label !text-xs">District</label>
                        <input required value={form.district} onChange={(e) => update("district", e.target.value)} className="field-input" placeholder="Mandya" />
                      </div>
                      <div>
                        <label className="field-label !text-xs">Block / Taluk</label>
                        <input value={form.block} onChange={(e) => update("block", e.target.value)} className="field-input" placeholder="Srirangapatna" />
                      </div>
                      <div>
                        <label className="field-label !text-xs">Gram Panchayat</label>
                        <input value={form.gram_panchayat} onChange={(e) => update("gram_panchayat", e.target.value)} className="field-input" placeholder="Arakere" />
                      </div>
                      <div className="sm:col-span-2">
                        <label className="field-label !text-xs">Village</label>
                        <input value={form.village} onChange={(e) => update("village", e.target.value)} className="field-input" placeholder="Arakere" />
                      </div>
                    </div>
                  </div>

                  <div className="grid gap-3 sm:grid-cols-2">
                    <div>
                      <label className="field-label">Preferred language</label>
                      <select value={form.language} onChange={(e) => update("language", e.target.value)} className="field-input">
                        {LANGUAGES.map((l) => <option key={l.code} value={l.code}>{l.native}</option>)}
                      </select>
                    </div>
                    <div>
                      <label className="field-label">I am a…</label>
                      <select value={form.role} onChange={(e) => update("role", e.target.value)} className="field-input">
                        <option value="entrepreneur">Entrepreneur</option>
                        <option value="institutional_officer">Institutional Officer</option>
                      </select>
                    </div>
                  </div>

                  <button type="submit" disabled={loading} className="btn-primary h-11 w-full">
                    {loading ? <Loader2 className="size-4 animate-spin" /> : <>Create account <ArrowRight className="size-4" /></>}
                  </button>
                </form>
              </>
            ) : (
              <div className="py-4 text-center">
                <span className="mx-auto grid size-14 place-items-center rounded-2xl bg-forest-50 text-forest-500"><ShieldCheck className="size-7" /></span>
                <h2 className="mt-4 font-display text-xl font-extrabold text-ink">Verify your email</h2>
                <p className="mx-auto mt-1 max-w-sm text-sm text-muted">We generated a demo verification code for <strong className="text-ink">{emailForVerify}</strong>. No email provider is configured in demo mode, so it is pre-filled.</p>
                <form onSubmit={verify} className="mx-auto mt-5 max-w-xs space-y-4">
                  <input value={code} onChange={(e) => setCode(e.target.value)} className="field-input text-center text-lg tracking-[0.4em]" placeholder="000000" />
                  <button type="submit" disabled={loading} className="btn-primary h-11 w-full">{loading && <Loader2 className="size-4 animate-spin" />} Verify & continue</button>
                  <button type="button" onClick={() => setStep("form")} className="text-xs font-semibold text-muted hover:text-forest-600">Edit my details</button>
                </form>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

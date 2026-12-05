import { useState } from "react"
import { Link, useLocation, useNavigate } from "react-router-dom"
import { ArrowLeft, Eye, EyeOff, KeyRound, Loader2, ShieldCheck, Sparkles } from "lucide-react"
import toast from "react-hot-toast"
import { Logo } from "@/components/Logo"
import { useAuth } from "@/contexts/AuthContext"
import { api, apiError } from "@/lib/api"

const DEMOS = [
  { label: "Entrepreneur", email: "entrepreneur@gramsetu.in" },
  { label: "Institution", email: "officer@gramsetu.in" },
  { label: "Admin", email: "admin@gramsetu.in" },
]

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [show, setShow] = useState(false)
  const [loading, setLoading] = useState(false)
  const [mode, setMode] = useState<"login" | "forgot" | "reset">("login")
  const [resetCode, setResetCode] = useState("")
  const [newPassword, setNewPassword] = useState("")
  const [resetting, setResetting] = useState(false)

  const from = (location.state as { from?: string } | null)?.from

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault()
    setLoading(true)
    try {
      const user = await login(email.trim(), password)
      toast.success(`Welcome back, ${user.full_name.split(" ")[0]}`)
      const dest = from || (user.role === "administrator" ? "/admin" : user.role === "institutional_officer" ? "/institutional" : "/dashboard")
      navigate(dest, { replace: true })
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setLoading(false)
    }
  }

  async function requestReset() {
    try {
      const { data } = await api.post("/auth/forgot-password", { email: email.trim() })
      if (data.reset_code) {
        setResetCode(data.reset_code)
        toast.success("Demo reset code generated and pre-filled")
      } else {
        toast.success("If the account exists, a reset code was sent")
      }
      setMode("reset")
    } catch (err) {
      toast.error(apiError(err))
    }
  }

  async function doReset(e: React.FormEvent) {
    e.preventDefault()
    setResetting(true)
    try {
      await api.post("/auth/reset-password", { email: email.trim(), code: resetCode, new_password: newPassword })
      toast.success("Password updated — please log in")
      setMode("login")
      setPassword("")
      setNewPassword("")
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setResetting(false)
    }
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="relative hidden flex-col justify-between overflow-hidden bg-forest-600 p-10 text-white lg:flex">
        <div className="pointer-events-none absolute -right-20 top-10 size-72 rounded-full bg-white/10 blur-3xl" />
        <div className="pointer-events-none absolute -left-16 bottom-0 size-72 rounded-full bg-emerald-300/10 blur-3xl" />
        <Logo light />
        <div className="relative">
          <span className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1.5 text-xs font-bold text-emerald-100"><Sparkles className="size-3.5" /> AI business intelligence</span>
          <h1 className="mt-5 max-w-md font-display text-4xl font-extrabold leading-tight">Plan the right business for your village.</h1>
          <p className="mt-4 max-w-md text-sm leading-relaxed text-white">
            Market intelligence, scheme-aware loan planning and a multilingual AI advisor — all in one trusted workspace.
          </p>
          <div className="mt-8 space-y-3">
            {["Hyperlocal competitor & demand mapping", "Micro Finance & Term Loan eligibility", "Downloadable feasibility reports"].map((t) => (
              <div key={t} className="flex items-center gap-2.5 text-sm text-white">
                <span className="grid size-6 place-items-center rounded-lg bg-white/10"><ShieldCheck className="size-3.5 text-emerald-200" /></span>
                {t}
              </div>
            ))}
          </div>
        </div>
        <p className="relative text-[13px] text-white">Estimates are labelled. AI recommendations are advisory, not loan approvals.</p>
      </div>

      <div className="flex flex-col justify-center bg-canvas px-5 py-10 sm:px-10">
        <div className="mx-auto w-full max-w-md">
          <div className="mb-8 lg:hidden"><Logo /></div>
          <Link to="/" className="mb-6 inline-flex items-center gap-1.5 text-xs font-semibold text-muted hover:text-forest-600"><ArrowLeft className="size-3.5" /> Back to home</Link>

          {mode === "login" && (
            <>
              <h2 className="font-display text-[26px] font-semibold text-heading">Log in to GRAM-SETU AI</h2>
              <p className="mt-1 text-sm text-muted">Continue to your rural enterprise workspace.</p>
              <form onSubmit={onSubmit} className="mt-6 space-y-4">
                <div>
                  <label className="field-label" htmlFor="email">Email address</label>
                  <input id="email" type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} className="field-input" placeholder="you@example.com" />
                </div>
                <div>
                  <div className="flex items-center justify-between">
                    <label className="field-label" htmlFor="password">Password</label>
                    <button type="button" onClick={() => setMode("forgot")} className="mb-1.5 text-xs font-semibold text-forest-600 hover:underline">Forgot password?</button>
                  </div>
                  <div className="relative">
                    <input id="password" type={show ? "text" : "password"} required autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} className="field-input pr-10" placeholder="••••••••" />
                    <button type="button" onClick={() => setShow((s) => !s)} className="absolute right-3 top-1/2 -translate-y-1/2 text-muted" aria-label="Toggle password visibility">
                      {show ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                    </button>
                  </div>
                </div>
                <button type="submit" disabled={loading} className="btn-primary h-11 w-full text-sm">
                  {loading && <Loader2 className="size-4 animate-spin" />} Log in
                </button>
              </form>

              <div className="mt-6 rounded-xl border border-dashed border-forest-200 bg-forest-50/60 p-3">
                <p className="text-[13px] font-bold uppercase tracking-wide text-forest-600">Demo accounts · password Demo@1234</p>
                <div className="mt-2 flex flex-wrap gap-2">
                  {DEMOS.map((d) => (
                    <button key={d.email} onClick={() => { setEmail(d.email); setPassword("Demo@1234") }} className="rounded-lg border border-forest-200 bg-white px-2.5 py-1 text-xs font-semibold text-forest-700 hover:bg-forest-50">
                      {d.label}
                    </button>
                  ))}
                </div>
              </div>

              <p className="mt-6 text-center text-sm text-muted">
                New to GRAM-SETU AI? <Link to="/register" className="font-bold text-forest-600 hover:underline">Create an account</Link>
              </p>
            </>
          )}

          {mode === "forgot" && (
            <>
              <h2 className="font-display text-[26px] font-semibold text-heading">Reset your password</h2>
              <p className="mt-1 text-sm text-muted">Enter your account email to receive a reset code.</p>
              <div className="mt-6 space-y-4">
                <div>
                  <label className="field-label" htmlFor="femail">Email address</label>
                  <input id="femail" type="email" value={email} onChange={(e) => setEmail(e.target.value)} className="field-input" placeholder="you@example.com" />
                </div>
                <button onClick={requestReset} disabled={!email} className="btn-primary h-11 w-full"><KeyRound className="size-4" /> Send reset code</button>
                <button onClick={() => setMode("login")} className="w-full text-center text-sm font-semibold text-muted hover:text-forest-600">Back to login</button>
              </div>
            </>
          )}

          {mode === "reset" && (
            <>
              <h2 className="font-display text-[26px] font-semibold text-heading">Choose a new password</h2>
              <p className="mt-1 text-sm text-muted">We pre-filled the demo reset code for convenience.</p>
              <form onSubmit={doReset} className="mt-6 space-y-4">
                <div>
                  <label className="field-label" htmlFor="code">Reset code</label>
                  <input id="code" value={resetCode} onChange={(e) => setResetCode(e.target.value)} className="field-input tracking-[0.3em]" />
                </div>
                <div>
                  <label className="field-label" htmlFor="np">New password</label>
                  <input id="np" type="password" minLength={8} required value={newPassword} onChange={(e) => setNewPassword(e.target.value)} className="field-input" placeholder="At least 8 characters" />
                </div>
                <button type="submit" disabled={resetting} className="btn-primary h-11 w-full">{resetting && <Loader2 className="size-4 animate-spin" />} Update password</button>
                <button type="button" onClick={() => setMode("login")} className="w-full text-center text-sm font-semibold text-muted hover:text-forest-600">Back to login</button>
              </form>
            </>
          )}
        </div>
      </div>
    </div>
  )
}

import { useEffect, useState } from "react"
import { useNavigate } from "react-router-dom"
import { BadgeCheck, Loader2, LogOut, MapPin, Save, Settings, Shield, UserRound } from "lucide-react"
import toast from "react-hot-toast"
import { api, apiError } from "@/lib/api"
import { useAuth } from "@/contexts/AuthContext"
import { useI18n, type Lang } from "@/lib/i18n"
import { LANGUAGES } from "@/lib/i18n"
import type { Category } from "@/lib/types"
import { formatDate, inr, initials } from "@/lib/utils"
import { PageHeader } from "@/components/shared"

const EXPERIENCE = [
  { value: "none", label: "No prior experience" },
  { value: "beginner", label: "Beginner (< 1 year)" },
  { value: "intermediate", label: "Intermediate (1–3 years)" },
  { value: "experienced", label: "Experienced (3+ years)" },
]

export default function Profile() {
  const { user, refresh, logout } = useAuth()
  const { lang, setLang } = useI18n()
  const navigate = useNavigate()
  const [saving, setSaving] = useState(false)
  const [categories, setCategories] = useState<Category[]>([])
  const [form, setForm] = useState({
    full_name: "",
    mobile: "",
    language: lang,
    state: "",
    district: "",
    block: "",
    gram_panchayat: "",
    village: "",
    available_capital: 0,
    business_experience: "none",
    preferred_category: "",
    available_resources: "",
    consent_data_use: true,
  })

  useEffect(() => {
    if (!user) return
    setForm({
      full_name: user.full_name,
      mobile: user.mobile,
      language: user.language as Lang,
      state: user.profile?.state ?? "",
      district: user.profile?.district ?? "",
      block: user.profile?.block ?? "",
      gram_panchayat: user.profile?.gram_panchayat ?? "",
      village: user.profile?.village ?? "",
      available_capital: user.profile?.available_capital ?? 0,
      business_experience: user.profile?.business_experience ?? "none",
      preferred_category: user.profile?.preferred_category ?? "",
      available_resources: user.profile?.available_resources ?? "",
      consent_data_use: user.consent_data_use,
    })
    setLang(user.language as Lang)
  }, [user, setLang])

  useEffect(() => {
    api.get<Category[]>("/catalog/categories").then((r) => setCategories(r.data)).catch(() => {})
  }, [])

  function set<K extends keyof typeof form>(key: K, value: (typeof form)[K]) {
    setForm((f) => ({ ...f, [key]: value }))
  }

  async function save(e: React.FormEvent) {
    e.preventDefault()
    if (!form.full_name.trim()) { toast.error("Name is required"); return }
    if (form.mobile && !/^\d{10}$/.test(form.mobile.replace(/\D/g, ""))) { toast.error("Mobile should be 10 digits"); return }
    setSaving(true)
    try {
      await api.patch("/users/me", { ...form, preferred_category: form.preferred_category || null })
      setLang(form.language as Lang)
      await refresh()
      toast.success("Profile updated")
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setSaving(false)
    }
  }

  if (!user) return null

  const roleLabel = user.role === "administrator" ? "Administrator" : user.role === "institutional_officer" ? "Institutional Officer" : "Entrepreneur"

  return (
    <div className="space-y-6">
      <PageHeader icon={Settings} eyebrow="Account" title="Profile & Settings" description="Keep your location, capital and preferences current so recommendations and scheme routing stay accurate." />

      <div className="grid gap-5 lg:grid-cols-[320px_1fr]">
        <div className="space-y-4">
          <div className="card-surface text-center">
            <span className="mx-auto grid size-16 place-items-center rounded-3xl bg-forest-500 font-display text-xl font-extrabold text-white">{initials(user.full_name)}</span>
            <h2 className="mt-3 font-display text-xl font-semibold text-heading">{user.full_name}</h2>
            <p className="text-[13px] text-muted">{user.email}</p>
            <div className="mt-3 flex flex-wrap justify-center gap-1.5">
              <span className="inline-flex items-center gap-1 rounded-full bg-forest-50 px-2 py-0.5 text-[12px] font-bold uppercase text-forest-600"><UserRound className="size-3" /> {roleLabel}</span>
              {user.is_verified && <span className="inline-flex items-center gap-1 rounded-full bg-forest-50 px-2 py-0.5 text-[12px] font-bold uppercase text-forest-600"><BadgeCheck className="size-3" /> Verified</span>}
            </div>
            <div className="mt-4 space-y-1.5 border-t border-[#EAF1EC] pt-3 text-left text-[13px]">
              <div className="flex items-center justify-between"><span className="text-muted">Mobile</span><span className="font-semibold text-ink">{user.mobile || "—"}</span></div>
              <div className="flex items-center justify-between"><span className="text-muted">Margin capital</span><span className="font-semibold text-ink">{inr(user.profile?.available_capital ?? 0)}</span></div>
              <div className="flex items-center justify-between"><span className="text-muted">Member since</span><span className="font-semibold text-ink">{formatDate(user.created_at)}</span></div>
            </div>
          </div>

          <div className="card-surface">
            <h3 className="flex items-center gap-1.5 font-display text-[17px] font-semibold text-heading"><MapPin className="size-4 text-forest-500" /> Location</h3>
            <p className="mt-1 text-[13px] text-muted">{[user.profile?.village, user.profile?.block, user.profile?.district, user.profile?.state].filter(Boolean).join(", ") || "Not set — add your location for better local analysis."}</p>
          </div>

          <div className="card-surface">
            <h3 className="flex items-center gap-1.5 font-display text-[17px] font-semibold text-heading"><Shield className="size-4 text-forest-500" /> Privacy</h3>
            <p className="mt-1 text-[13px] text-muted">Your data is used to generate recommendations and reports. You control consent below. AI guidance is advisory only.</p>
          </div>

          <button onClick={logout} className="btn-secondary w-full justify-center !text-[#C0392B]"><LogOut className="size-4" /> Log out</button>
        </div>

        <form onSubmit={save} className="card-surface space-y-5">
          <div>
            <h2 className="flex items-center gap-1.5 font-display text-lg font-semibold text-heading"><UserRound className="size-4 text-forest-500" /> Personal details</h2>
            <div className="mt-3 grid gap-3 sm:grid-cols-2">
              <div>
                <label className="field-label">Full name</label>
                <input value={form.full_name} onChange={(e) => set("full_name", e.target.value)} className="field-input" />
              </div>
              <div>
                <label className="field-label">Mobile</label>
                <input value={form.mobile} onChange={(e) => set("mobile", e.target.value)} className="field-input" placeholder="10-digit mobile" />
              </div>
              <div>
                <label className="field-label">Email</label>
                <input value={user.email} disabled className="field-input bg-[#f1f6f2] text-body disabled:cursor-not-allowed" />
              </div>
              <div>
                <label className="field-label">Preferred language</label>
                <select value={form.language} onChange={(e) => set("language", e.target.value as Lang)} className="field-input">
                  {LANGUAGES.map((l) => <option key={l.code} value={l.code}>{l.native} ({l.label})</option>)}
                </select>
              </div>
            </div>
          </div>

          <div>
            <h2 className="flex items-center gap-1.5 font-display text-lg font-semibold text-heading"><MapPin className="size-4 text-forest-500" /> Location & enterprise</h2>
            <div className="mt-3 grid gap-3 sm:grid-cols-2">
              <div><label className="field-label">State</label><input value={form.state} onChange={(e) => set("state", e.target.value)} className="field-input" /></div>
              <div><label className="field-label">District</label><input value={form.district} onChange={(e) => set("district", e.target.value)} className="field-input" /></div>
              <div><label className="field-label">Block</label><input value={form.block} onChange={(e) => set("block", e.target.value)} className="field-input" /></div>
              <div><label className="field-label">Gram panchayat</label><input value={form.gram_panchayat} onChange={(e) => set("gram_panchayat", e.target.value)} className="field-input" /></div>
              <div><label className="field-label">Village</label><input value={form.village} onChange={(e) => set("village", e.target.value)} className="field-input" /></div>
              <div><label className="field-label">Available margin capital (₹)</label><input type="number" min={0} value={form.available_capital} onChange={(e) => set("available_capital", Number(e.target.value))} className="field-input" /></div>
              <div>
                <label className="field-label">Business experience</label>
                <select value={form.business_experience} onChange={(e) => set("business_experience", e.target.value)} className="field-input">
                  {EXPERIENCE.map((x) => <option key={x.value} value={x.value}>{x.label}</option>)}
                </select>
              </div>
              <div>
                <label className="field-label">Preferred category</label>
                <select value={form.preferred_category} onChange={(e) => set("preferred_category", e.target.value)} className="field-input">
                  <option value="">No preference</option>
                  {categories.map((c) => <option key={c.id} value={c.slug}>{c.name}</option>)}
                </select>
              </div>
            </div>
            <div className="mt-3">
              <label className="field-label">Available resources</label>
              <textarea value={form.available_resources} onChange={(e) => set("available_resources", e.target.value)} rows={2} className="field-input resize-none" placeholder="Land, equipment, skills, family labour, access to market…" />
            </div>
          </div>

          <label className="flex items-start gap-2 rounded-xl bg-canvas p-3">
            <input type="checkbox" checked={form.consent_data_use} onChange={(e) => set("consent_data_use", e.target.checked)} className="mt-0.5 size-4 accent-forest-500" />
            <span className="text-[13px] text-muted"><strong className="text-ink">Consent to data use.</strong> Allow my profile, location and calculations to be used for market analysis, recommendations and feasibility reports. I can withdraw this anytime.</span>
          </label>

          <div className="flex items-center justify-end gap-2 border-t border-[#EAF1EC] pt-4">
            <button type="button" onClick={() => navigate("/dashboard")} className="btn-secondary">Cancel</button>
            <button type="submit" disabled={saving} className="btn-primary">{saving ? <Loader2 className="size-4 animate-spin" /> : <Save className="size-4" />} Save changes</button>
          </div>
        </form>
      </div>
    </div>
  )
}

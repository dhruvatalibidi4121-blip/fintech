import { useEffect, useMemo, useState } from "react"
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Building2,
  CreditCard,
  Database,
  IndianRupee,
  Landmark,
  Layers,
  Loader2,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  TrendingUp,
  Users,
} from "lucide-react"
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts"
import toast from "react-hot-toast"
import { api, apiError } from "@/lib/api"
import type { AdminMonetization, Category, Scheme, User } from "@/lib/types"
import { formatDate, inr } from "@/lib/utils"
import { PageHeader, StatCard } from "@/components/shared"
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog"

interface AdminDash {
  stats: { total_users: number; users_by_role: Record<string, number>; reports: number; market_analyses: number; loan_calculations: number; ai_conversations: number; applications: number; institutions: number; loan_enquiries?: number; pending_bank_integration?: number; recorded_revenue?: number }
  llm_mode: string
  data_mode: { osm: string; census: string; agmarknet: string; bank?: string }
  revenue?: { by_type: Record<string, number>; total_recorded: number; note: string }
  recent_actions: { id: string; action: string; entity: string; actor_role: string; detail: Record<string, unknown>; created_at: string }[]
}

interface Institution { id: string; name: string; type: string; state: string; district: string; contact_email?: string; is_active?: boolean }
interface AuditLog { id: string; actor_role: string; action: string; entity: string; entity_id: string; detail: Record<string, unknown>; created_at: string }
interface DataSource { name: string; status: string; url: string }

const TABS = [
  { key: "overview", label: "Overview", icon: Activity },
  { key: "revenue", label: "Revenue", icon: BarChart3 },
  { key: "users", label: "Users", icon: Users },
  { key: "schemes", label: "Schemes", icon: Landmark },
  { key: "catalog", label: "Categories", icon: Layers },
  { key: "institutions", label: "Institutions", icon: Building2 },
  { key: "audit", label: "Audit log", icon: ShieldCheck },
] as const

type TabKey = (typeof TABS)[number]["key"]

const ROLES = ["entrepreneur", "institutional_officer", "administrator"]

export default function Admin() {
  const [tab, setTab] = useState<TabKey>("overview")
  const [dash, setDash] = useState<AdminDash | null>(null)
  const [monetization, setMonetization] = useState<AdminMonetization | null>(null)
  const [users, setUsers] = useState<User[]>([])
  const [schemes, setSchemes] = useState<Scheme[]>([])
  const [categories, setCategories] = useState<Category[]>([])
  const [institutions, setInstitutions] = useState<Institution[]>([])
  const [logs, setLogs] = useState<AuditLog[]>([])
  const [sources, setSources] = useState<DataSource[]>([])
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [query, setQuery] = useState("")
  const [saving, setSaving] = useState("")
  const [schemeEdit, setSchemeEdit] = useState<Scheme | null>(null)
  const [instOpen, setInstOpen] = useState(false)
  const [instForm, setInstForm] = useState({ name: "", type: "bank", state: "", district: "", contact_email: "" })
  const [catForm, setCatForm] = useState({ slug: "", name: "", name_kn: "", name_hi: "", description: "" })

  async function load(initial = false) {
    if (initial) setLoading(true)
    else setRefreshing(true)
    try {
      const [d, m, u, s, c, i, l, src] = await Promise.all([
        api.get<AdminDash>("/admin/dashboard"),
        api.get<AdminMonetization>("/admin/monetization"),
        api.get<User[]>("/admin/users"),
        api.get<Scheme[]>("/admin/schemes"),
        api.get<Category[]>("/admin/categories"),
        api.get<Institution[]>("/admin/institutions"),
        api.get<AuditLog[]>("/admin/audit-logs?limit=100"),
        api.get<DataSource[]>("/admin/data-sources"),
      ])
      setDash(d.data); setMonetization(m.data); setUsers(u.data); setSchemes(s.data); setCategories(c.data)
      setInstitutions(i.data); setLogs(l.data); setSources(src.data)
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }

  useEffect(() => { load(true) }, [])

  async function searchUsers(e: React.FormEvent) {
    e.preventDefault()
    try {
      const { data } = await api.get<User[]>("/admin/users", { params: query ? { q: query } : {} })
      setUsers(data)
    } catch (err) {
      toast.error(apiError(err))
    }
  }

  async function setRole(u: User, role: string) {
    setSaving(u.id)
    try {
      const { data } = await api.patch<User>(`/admin/users/${u.id}/role`, { role })
      setUsers((prev) => prev.map((x) => (x.id === u.id ? data : x)))
      toast.success("Role updated")
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setSaving("")
    }
  }

  async function toggleActive(u: User) {
    setSaving(u.id)
    try {
      const { data } = await api.patch<User>(`/admin/users/${u.id}/active`)
      setUsers((prev) => prev.map((x) => (x.id === u.id ? data : x)))
      toast.success(data.is_active ? "User activated" : "User deactivated")
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setSaving("")
    }
  }

  async function saveScheme() {
    if (!schemeEdit) return
    setSaving(schemeEdit.id)
    try {
      await api.patch(`/admin/schemes/${schemeEdit.id}`, {
        name: schemeEdit.name,
        description: schemeEdit.description,
        max_project_cost: schemeEdit.max_project_cost,
        max_loan_amount: schemeEdit.max_loan_amount,
        interest_rate: schemeEdit.interest_rate,
        tenure_years: schemeEdit.tenure_years,
        moratorium_months: schemeEdit.moratorium_months,
        beneficiary_contribution_pct: schemeEdit.beneficiary_contribution_pct,
        is_active: schemeEdit.is_active,
      })
      setSchemes((prev) => prev.map((s) => (s.id === schemeEdit.id ? schemeEdit : s)))
      setSchemeEdit(null)
      toast.success("Scheme updated")
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setSaving("")
    }
  }

  async function createInstitution(e: React.FormEvent) {
    e.preventDefault()
    if (!instForm.name.trim()) { toast.error("Name is required"); return }
    setSaving("inst")
    try {
      const { data } = await api.post<{ id: string; name: string }>("/admin/institutions", instForm)
      setInstitutions((prev) => [...prev, { ...instForm, id: data.id }])
      setInstOpen(false)
      setInstForm({ name: "", type: "bank", state: "", district: "", contact_email: "" })
      toast.success("Institution created")
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setSaving("")
    }
  }

  async function createCategory(e: React.FormEvent) {
    e.preventDefault()
    if (!catForm.slug.trim() || !catForm.name.trim()) { toast.error("Slug and name are required"); return }
    setSaving("cat")
    try {
      await api.post("/admin/categories", { ...catForm, icon: "briefcase", is_active: true })
      const { data } = await api.get<Category[]>("/admin/categories")
      setCategories(data)
      setCatForm({ slug: "", name: "", name_kn: "", name_hi: "", description: "" })
      toast.success("Category saved")
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setSaving("")
    }
  }

  const roleCounts = useMemo(() => dash?.stats.users_by_role ?? {}, [dash])

  if (loading) return <div className="space-y-4">{[0, 1, 2].map((i) => <div key={i} className="card-surface h-36 animate-pulse" />)}</div>

  return (
    <div className="space-y-6">
      <PageHeader
        icon={ShieldCheck}
        eyebrow="Platform administration"
        title="Admin Dashboard"
        description="Manage users, scheme configuration, catalog, institutions and audit history."
        actions={<button onClick={() => load()} disabled={refreshing} className="btn-secondary">{refreshing ? <Loader2 className="size-4 animate-spin" /> : <RefreshCw className="size-4" />} Refresh</button>}
      />

      <div className="flex flex-wrap gap-1 rounded-xl border border-[#DCE6DF] bg-white p-1">
        {TABS.map((t) => (
          <button key={t.key} onClick={() => setTab(t.key)} className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-bold transition ${tab === t.key ? "bg-forest-500 text-white" : "text-muted hover:text-forest-600"}`}>
            <t.icon className="size-3.5" /> {t.label}
          </button>
        ))}
      </div>

      {tab === "overview" && dash && (
        <div className="space-y-5">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard label="Total users" value={dash.stats.total_users} icon={Users} accent="forest" />
            <StatCard label="Reports" value={dash.stats.reports} icon={Database} accent="emerald" delay={60} />
            <StatCard label="AI conversations" value={dash.stats.ai_conversations} icon={Activity} accent="gold" delay={120} />
            <StatCard label="Institutions" value={dash.stats.institutions} icon={Building2} accent="slate" delay={180} />
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard label="Loan enquiries" value={dash.stats.loan_enquiries ?? 0} icon={Landmark} accent="forest" />
            <StatCard label="Pending bank integration" value={dash.stats.pending_bank_integration ?? 0} icon={Activity} accent="gold" delay={60} />
            <StatCard label="Recorded revenue (₹)" value={Math.round(dash.stats.recorded_revenue ?? 0)} icon={Database} accent="emerald" delay={120} />
            <StatCard label="Applications" value={dash.stats.applications} icon={ShieldCheck} accent="slate" delay={180} />
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <div className="card-surface">
              <h2 className="font-display text-[17px] font-semibold text-heading">Users by role</h2>
              <div className="mt-3 space-y-2">
                {ROLES.map((r) => {
                  const count = roleCounts[r] ?? 0
                  const pct = Math.round((count / Math.max(1, dash.stats.total_users)) * 100)
                  return (
                    <div key={r}>
                      <div className="flex justify-between text-[13px]"><span className="font-semibold capitalize text-ink">{r.replace(/_/g, " ")}</span><span className="text-muted">{count} · {pct}%</span></div>
                      <div className="mt-1 h-2 overflow-hidden rounded-full bg-canvas"><div className="h-full rounded-full bg-forest-500" style={{ width: `${pct}%` }} /></div>
                    </div>
                  )
                })}
              </div>
              <div className="mt-4 grid grid-cols-3 gap-2 border-t border-[#EAF1EC] pt-3 text-center">
                <div><p className="text-[12px] text-muted">Analyses</p><p className="text-sm font-bold text-ink">{dash.stats.market_analyses}</p></div>
                <div><p className="text-[12px] text-muted">Loans</p><p className="text-sm font-bold text-ink">{dash.stats.loan_calculations}</p></div>
                <div><p className="text-[12px] text-muted">Applications</p><p className="text-sm font-bold text-ink">{dash.stats.applications}</p></div>
              </div>
            </div>

            <div className="card-surface">
              <h2 className="flex items-center gap-1.5 font-display text-[17px] font-semibold text-heading"><Database className="size-4 text-forest-500" /> Configuration & data</h2>
              <div className="mt-3 space-y-1.5 text-[13px]">
                <div className="flex justify-between"><span className="text-muted">AI engine</span><span className="font-semibold text-ink">{dash.llm_mode}</span></div>
                <div className="flex justify-between"><span className="text-muted">OSM</span><span className="font-semibold text-ink">{dash.data_mode.osm}</span></div>
                <div className="flex justify-between"><span className="text-muted">Census / MoSPI</span><span className="font-semibold text-ink">{dash.data_mode.census}</span></div>
                <div className="flex justify-between"><span className="text-muted">AGMARKNET</span><span className="font-semibold text-ink">{dash.data_mode.agmarknet}</span></div>
                <div className="flex justify-between"><span className="text-muted">Bank partner</span><span className="font-semibold text-ink">{dash.data_mode.bank ?? "unknown"}</span></div>
              </div>
              <div className="mt-3 border-t border-[#EAF1EC] pt-3">
                <p className="mb-2 text-[13px] font-bold text-ink">Registered data sources</p>
                <div className="space-y-1">
                  {sources.map((s) => (
                    <div key={s.name} className="flex items-center justify-between gap-2 text-[13px]">
                      <span className="truncate text-muted">{s.name}</span>
                      <span className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] font-bold uppercase ${s.status.includes("configured") ? "bg-forest-50 text-forest-600" : "bg-gold-soft/15 text-[#8A5A12]"}`}>{s.status}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>

          <div className="card-surface">
            <h2 className="font-display text-[17px] font-semibold text-heading">Recent activity</h2>
            <div className="mt-2 space-y-1.5">
              {dash.recent_actions.length === 0 && <p className="text-[13px] text-muted">No activity recorded yet.</p>}
              {dash.recent_actions.slice(0, 8).map((a) => (
                <div key={a.id} className="flex items-center justify-between gap-2 border-b border-[#F1F6F2] py-1.5 text-[13px] last:border-0">
                  <span className="text-ink"><strong className="capitalize">{a.action.replace(/_/g, " ")}</strong> <span className="text-muted">· {a.entity}</span></span>
                  <span className="shrink-0 text-muted">{formatDate(a.created_at)}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {tab === "revenue" && monetization && (
        <div className="space-y-5">
          {!monetization.payment_gateway.configured && (
            <div className="flex items-start gap-2 rounded-2xl border border-gold-soft/40 bg-[#fdf3e2] p-4 text-[13px] text-[#8a5a12]">
              <AlertTriangle className="mt-0.5 size-4 shrink-0" />
              <div>
                <p className="font-bold">{monetization.payment_gateway.message}</p>
                <p>Invoices and subscriptions activate only after server-verified Razorpay payments. No payment success is simulated.</p>
              </div>
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard label="Total revenue" value={inr(monetization.stats.total_revenue)} icon={IndianRupee} accent="forest" />
            <StatCard label="MRR" value={inr(monetization.stats.mrr)} icon={TrendingUp} accent="emerald" delay={60} />
            <StatCard label="ARR" value={inr(monetization.stats.arr)} icon={BarChart3} accent="gold" delay={120} />
            <StatCard label="Premium report revenue" value={inr(monetization.stats.premium_report_revenue)} icon={CreditCard} accent="slate" delay={180} />
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard label="Free users" value={monetization.stats.free_users} icon={Users} accent="slate" />
            <StatCard label="Paid users" value={monetization.stats.paid_users} icon={Users} accent="forest" delay={60} />
            <StatCard label="Conversion rate" value={`${monetization.stats.conversion_rate}%`} icon={TrendingUp} accent="emerald" delay={120} />
            <StatCard label="Failed payments" value={monetization.stats.failed_payments} icon={AlertTriangle} accent="gold" delay={180} />
          </div>

          <div className="grid gap-5 lg:grid-cols-[1.4fr_1fr]">
            <div className="card-surface">
              <h2 className="font-display text-[17px] font-semibold text-heading">Monthly revenue</h2>
              <p className="text-[12px] text-muted">Paid subscription and report transactions from the database.</p>
              <div className="mt-3 h-[230px]">
                {monetization.monthly_revenue.length === 0 ? (
                  <p className="py-10 text-center text-[13px] text-muted">No paid transactions yet.</p>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={monetization.monthly_revenue}>
                      <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#EAF1EC" />
                      <XAxis dataKey="month" tick={{ fontSize: 11 }} stroke="#7A8B80" />
                      <YAxis tick={{ fontSize: 11 }} stroke="#7A8B80" width={48} />
                      <Tooltip formatter={(value) => inr(Number(value))} />
                      <Bar dataKey="revenue" fill="#2E7D5B" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </div>
            </div>

            <div className="card-surface">
              <h2 className="font-display text-[17px] font-semibold text-heading">Plan subscribers</h2>
              <div className="mt-3 space-y-2">
                {monetization.plan_subscribers.map((plan) => (
                  <div key={plan.plan} className="flex items-center justify-between gap-2 rounded-lg bg-canvas px-2.5 py-2 text-[13px]">
                    <span className="font-semibold text-ink">{plan.name}</span>
                    <span className="text-muted">{plan.subscribers} active</span>
                  </div>
                ))}
              </div>
              <div className="mt-4 grid grid-cols-2 gap-2 border-t border-[#EAF1EC] pt-3 text-center">
                <div><p className="text-[12px] text-muted">Active paid</p><p className="text-sm font-bold text-ink">{monetization.stats.active_paid_subscriptions}</p></div>
                <div><p className="text-[12px] text-muted">Cancellation</p><p className="text-sm font-bold text-ink">{monetization.stats.cancellation_rate}%</p></div>
                <div><p className="text-[12px] text-muted">Reports sold</p><p className="text-sm font-bold text-ink">{monetization.stats.premium_reports_sold}</p></div>
                <div><p className="text-[12px] text-muted">Total users</p><p className="text-sm font-bold text-ink">{monetization.stats.total_users}</p></div>
              </div>
            </div>
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <div className="card-surface">
              <h2 className="font-display text-[17px] font-semibold text-heading">Revenue by plan</h2>
              <div className="mt-3 space-y-2">
                {monetization.revenue_by_plan.length === 0 && <p className="text-[13px] text-muted">No plan revenue yet.</p>}
                {monetization.revenue_by_plan.map((row) => {
                  const max = Math.max(...monetization.revenue_by_plan.map((r) => r.revenue), 1)
                  return (
                    <div key={row.plan}>
                      <div className="flex justify-between text-[13px]"><span className="font-semibold text-ink">{row.name}</span><span className="text-muted">{inr(row.revenue)}</span></div>
                      <div className="mt-1 h-2 overflow-hidden rounded-full bg-canvas"><div className="h-full rounded-full bg-forest-500" style={{ width: `${Math.round((row.revenue / max) * 100)}%` }} /></div>
                    </div>
                  )
                })}
              </div>
            </div>
            <div className="card-surface">
              <h2 className="font-display text-[17px] font-semibold text-heading">Premium report revenue</h2>
              <div className="mt-3 space-y-2">
                {monetization.revenue_by_report.length === 0 && <p className="text-[13px] text-muted">No report purchases yet.</p>}
                {monetization.revenue_by_report.map((row) => (
                  <div key={row.type} className="flex items-center justify-between gap-2 rounded-lg bg-canvas px-2.5 py-2 text-[13px]">
                    <span className="min-w-0 truncate font-semibold text-ink">{row.name}</span>
                    <span className="shrink-0 text-muted">{row.purchases} sold · {inr(row.revenue)}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="card-surface overflow-hidden">
            <h2 className="font-display text-[17px] font-semibold text-heading">Recent transactions</h2>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full min-w-[640px] text-left text-xs">
                <thead className="bg-canvas text-[12px] uppercase text-muted">
                  <tr><th className="px-3 py-2 font-semibold">Description</th><th className="px-3 py-2 font-semibold">Purpose</th><th className="px-3 py-2 font-semibold">Amount</th><th className="px-3 py-2 font-semibold">Status</th><th className="px-3 py-2 font-semibold">When</th></tr>
                </thead>
                <tbody>
                  {monetization.recent_transactions.map((txn) => (
                    <tr key={txn.id} className="border-t border-[#F1F6F2]">
                      <td className="px-3 py-2 font-semibold text-ink">{txn.description}</td>
                      <td className="px-3 py-2 capitalize text-muted">{txn.purpose.replace(/_/g, " ")}</td>
                      <td className="px-3 py-2 font-semibold text-ink">{inr(txn.amount)}</td>
                      <td className="px-3 py-2"><span className={`rounded-full px-2 py-0.5 text-[11px] font-bold uppercase ${txn.status === "paid" ? "bg-forest-50 text-forest-600" : txn.status === "failed" ? "bg-red-50 text-[#C0392B]" : "bg-canvas text-muted"}`}>{txn.status}</span></td>
                      <td className="px-3 py-2 text-muted">{formatDate(txn.created_at)}</td>
                    </tr>
                  ))}
                  {monetization.recent_transactions.length === 0 && <tr><td colSpan={5} className="px-3 py-6 text-center text-muted">No transactions recorded yet.</td></tr>}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {tab === "users" && (
        <div className="card-surface">
          <form onSubmit={searchUsers} className="flex gap-2">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
              <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search by name, email or mobile…" className="field-input pl-9" />
            </div>
            <button type="submit" className="btn-secondary">Search</button>
          </form>
          <div className="mt-3 overflow-x-auto">
            <table className="w-full min-w-[680px] text-left text-xs">
              <thead className="bg-canvas text-[12px] uppercase text-muted">
                <tr><th className="px-3 py-2 font-semibold">User</th><th className="px-3 py-2 font-semibold">Mobile</th><th className="px-3 py-2 font-semibold">Role</th><th className="px-3 py-2 font-semibold">Status</th><th className="px-3 py-2 font-semibold">Joined</th></tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id} className="border-t border-[#F1F6F2]">
                    <td className="px-3 py-2"><p className="font-semibold text-ink">{u.full_name}</p><p className="text-[12px] text-muted">{u.email}</p></td>
                    <td className="px-3 py-2 text-muted">{u.mobile || "—"}</td>
                    <td className="px-3 py-2">
                      <select value={u.role} disabled={saving === u.id} onChange={(e) => setRole(u, e.target.value)} className="field-input h-7 w-auto px-2 text-[13px] capitalize">
                        {ROLES.map((r) => <option key={r} value={r}>{r.replace(/_/g, " ")}</option>)}
                      </select>
                    </td>
                    <td className="px-3 py-2">
                      <button onClick={() => toggleActive(u)} disabled={saving === u.id} className={`rounded-full px-2 py-0.5 text-[12px] font-bold uppercase ${u.is_active ? "bg-forest-50 text-forest-600" : "bg-red-50 text-[#C0392B]"}`}>{u.is_active ? "Active" : "Disabled"}</button>
                    </td>
                    <td className="px-3 py-2 text-muted">{formatDate(u.created_at)}</td>
                  </tr>
                ))}
                {users.length === 0 && <tr><td colSpan={5} className="px-3 py-6 text-center text-muted">No users found.</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "schemes" && (
        <div className="grid gap-4 sm:grid-cols-2">
          {schemes.map((s) => (
            <div key={s.id} className="card-surface">
              <div className="flex items-start justify-between">
                <div><p className="text-[12px] font-bold uppercase text-muted">{s.code}</p><h3 className="font-display text-lg font-semibold text-heading">{s.name}</h3></div>
                <span className={`rounded-full px-2 py-0.5 text-[12px] font-bold ${s.is_active ? "bg-forest-50 text-forest-600" : "bg-red-50 text-[#C0392B]"}`}>{s.is_active ? "Active" : "Inactive"}</span>
              </div>
              <div className="mt-2 grid grid-cols-2 gap-2 text-[13px]">
                <div className="rounded-lg bg-canvas p-2"><p className="text-muted">Max project</p><p className="font-bold text-ink">{inr(s.max_project_cost, true)}</p></div>
                <div className="rounded-lg bg-canvas p-2"><p className="text-muted">Max loan</p><p className="font-bold text-ink">{inr(s.max_loan_amount, true)}</p></div>
                <div className="rounded-lg bg-canvas p-2"><p className="text-muted">Interest</p><p className="font-bold text-ink">{s.interest_rate}%</p></div>
                <div className="rounded-lg bg-canvas p-2"><p className="text-muted">Tenure</p><p className="font-bold text-ink">{s.tenure_years} yr</p></div>
              </div>
              <button onClick={() => setSchemeEdit({ ...s })} className="btn-secondary mt-3 w-full justify-center">Edit configuration</button>
            </div>
          ))}
        </div>
      )}

      {tab === "catalog" && (
        <div className="grid gap-5 lg:grid-cols-[1fr_340px]">
          <div className="card-surface">
            <h2 className="font-display text-[17px] font-semibold text-heading">Business categories</h2>
            <div className="mt-2 divide-y divide-[#F1F6F2]">
              {categories.map((c) => (
                <div key={c.id} className="flex items-center justify-between py-2 text-[13px]">
                  <div><p className="font-semibold text-ink">{c.name}</p><p className="text-[12px] text-muted">{c.slug} · {c.name_kn} · {c.name_hi}</p></div>
                  <span className={`rounded-full px-2 py-0.5 text-[11px] font-bold uppercase ${c.is_active ? "bg-forest-50 text-forest-600" : "bg-canvas text-muted"}`}>{c.is_active ? "Active" : "Off"}</span>
                </div>
              ))}
            </div>
          </div>
          <form onSubmit={createCategory} className="card-surface h-fit space-y-2">
            <h2 className="font-display text-[17px] font-semibold text-heading">Add / update category</h2>
            <div><label className="field-label">Slug</label><input value={catForm.slug} onChange={(e) => setCatForm((f) => ({ ...f, slug: e.target.value }))} className="field-input" placeholder="dairy" /></div>
            <div><label className="field-label">Name (English)</label><input value={catForm.name} onChange={(e) => setCatForm((f) => ({ ...f, name: e.target.value }))} className="field-input" /></div>
            <div className="grid grid-cols-2 gap-2">
              <div><label className="field-label">Kannada</label><input value={catForm.name_kn} onChange={(e) => setCatForm((f) => ({ ...f, name_kn: e.target.value }))} className="field-input" /></div>
              <div><label className="field-label">Hindi</label><input value={catForm.name_hi} onChange={(e) => setCatForm((f) => ({ ...f, name_hi: e.target.value }))} className="field-input" /></div>
            </div>
            <div><label className="field-label">Description</label><textarea value={catForm.description} onChange={(e) => setCatForm((f) => ({ ...f, description: e.target.value }))} rows={2} className="field-input resize-none" /></div>
            <button type="submit" disabled={saving === "cat"} className="btn-primary w-full">{saving === "cat" ? <Loader2 className="size-4 animate-spin" /> : <Plus className="size-4" />} Save category</button>
          </form>
        </div>
      )}

      {tab === "institutions" && (
        <div className="card-surface">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-[17px] font-semibold text-heading">Institutions</h2>
            <button onClick={() => setInstOpen(true)} className="btn-primary !py-1.5 text-xs"><Plus className="size-3.5" /> Add institution</button>
          </div>
          <div className="mt-3 overflow-x-auto">
            <table className="w-full min-w-[560px] text-left text-xs">
              <thead className="bg-canvas text-[12px] uppercase text-muted">
                <tr><th className="px-3 py-2 font-semibold">Name</th><th className="px-3 py-2 font-semibold">Type</th><th className="px-3 py-2 font-semibold">State</th><th className="px-3 py-2 font-semibold">District</th><th className="px-3 py-2 font-semibold">Email</th></tr>
              </thead>
              <tbody>
                {institutions.map((i) => (
                  <tr key={i.id} className="border-t border-[#F1F6F2]">
                    <td className="px-3 py-2 font-semibold text-ink">{i.name}</td>
                    <td className="px-3 py-2 capitalize text-muted">{i.type}</td>
                    <td className="px-3 py-2 text-muted">{i.state || "—"}</td>
                    <td className="px-3 py-2 text-muted">{i.district || "—"}</td>
                    <td className="px-3 py-2 text-muted">{i.contact_email || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "audit" && (
        <div className="card-surface overflow-hidden">
          <h2 className="font-display text-[17px] font-semibold text-heading">Audit log</h2>
          <div className="mt-3 max-h-[560px] overflow-auto">
            <table className="w-full min-w-[640px] text-left text-xs">
              <thead className="sticky top-0 bg-canvas text-[12px] uppercase text-muted">
                <tr><th className="px-3 py-2 font-semibold">Action</th><th className="px-3 py-2 font-semibold">Entity</th><th className="px-3 py-2 font-semibold">Actor</th><th className="px-3 py-2 font-semibold">Detail</th><th className="px-3 py-2 font-semibold">When</th></tr>
              </thead>
              <tbody>
                {logs.map((l) => (
                  <tr key={l.id} className="border-t border-[#F1F6F2]">
                    <td className="px-3 py-2 font-semibold capitalize text-ink">{l.action.replace(/_/g, " ")}</td>
                    <td className="px-3 py-2 text-muted">{l.entity}</td>
                    <td className="px-3 py-2 capitalize text-muted">{l.actor_role.replace(/_/g, " ")}</td>
                    <td className="max-w-[220px] truncate px-3 py-2 text-muted">{JSON.stringify(l.detail)}</td>
                    <td className="px-3 py-2 text-muted">{formatDate(l.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <Dialog open={!!schemeEdit} onOpenChange={(o) => !o && setSchemeEdit(null)}>
        <DialogContent className="max-w-md">
          <DialogHeader><DialogTitle>Edit scheme configuration</DialogTitle></DialogHeader>
          {schemeEdit && (
            <div className="space-y-2">
              <div><label className="field-label">Name</label><input value={schemeEdit.name} onChange={(e) => setSchemeEdit({ ...schemeEdit, name: e.target.value })} className="field-input" /></div>
              <div><label className="field-label">Description</label><textarea value={schemeEdit.description} onChange={(e) => setSchemeEdit({ ...schemeEdit, description: e.target.value })} rows={2} className="field-input resize-none" /></div>
              <div className="grid grid-cols-2 gap-2">
                <div><label className="field-label">Max project cost</label><input type="number" value={schemeEdit.max_project_cost} onChange={(e) => setSchemeEdit({ ...schemeEdit, max_project_cost: Number(e.target.value) })} className="field-input" /></div>
                <div><label className="field-label">Max loan</label><input type="number" value={schemeEdit.max_loan_amount} onChange={(e) => setSchemeEdit({ ...schemeEdit, max_loan_amount: Number(e.target.value) })} className="field-input" /></div>
                <div><label className="field-label">Interest %</label><input type="number" step={0.1} value={schemeEdit.interest_rate} onChange={(e) => setSchemeEdit({ ...schemeEdit, interest_rate: Number(e.target.value) })} className="field-input" /></div>
                <div><label className="field-label">Tenure (yr)</label><input type="number" value={schemeEdit.tenure_years} onChange={(e) => setSchemeEdit({ ...schemeEdit, tenure_years: Number(e.target.value) })} className="field-input" /></div>
                <div><label className="field-label">Moratorium (mo)</label><input type="number" value={schemeEdit.moratorium_months} onChange={(e) => setSchemeEdit({ ...schemeEdit, moratorium_months: Number(e.target.value) })} className="field-input" /></div>
                <div><label className="field-label">Beneficiary %</label><input type="number" step={0.01} value={schemeEdit.beneficiary_contribution_pct} onChange={(e) => setSchemeEdit({ ...schemeEdit, beneficiary_contribution_pct: Number(e.target.value) })} className="field-input" /></div>
              </div>
              <label className="flex items-center justify-between rounded-xl bg-canvas p-3"><span className="text-xs font-semibold text-ink">Active</span><input type="checkbox" checked={schemeEdit.is_active} onChange={(e) => setSchemeEdit({ ...schemeEdit, is_active: e.target.checked })} className="size-4 accent-forest-500" /></label>
              <button onClick={saveScheme} disabled={saving === schemeEdit.id} className="btn-primary w-full">{saving === schemeEdit.id ? <Loader2 className="size-4 animate-spin" /> : null} Save scheme</button>
            </div>
          )}
        </DialogContent>
      </Dialog>

      <Dialog open={instOpen} onOpenChange={setInstOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader><DialogTitle>Add institution</DialogTitle></DialogHeader>
          <form onSubmit={createInstitution} className="space-y-2">
            <div><label className="field-label">Name</label><input value={instForm.name} onChange={(e) => setInstForm((f) => ({ ...f, name: e.target.value }))} className="field-input" /></div>
            <div><label className="field-label">Type</label><select value={instForm.type} onChange={(e) => setInstForm((f) => ({ ...f, type: e.target.value }))} className="field-input"><option value="bank">Bank</option><option value="nbfc">NBFC</option><option value="government">Government</option><option value="cooperative">Cooperative</option></select></div>
            <div className="grid grid-cols-2 gap-2">
              <div><label className="field-label">State</label><input value={instForm.state} onChange={(e) => setInstForm((f) => ({ ...f, state: e.target.value }))} className="field-input" /></div>
              <div><label className="field-label">District</label><input value={instForm.district} onChange={(e) => setInstForm((f) => ({ ...f, district: e.target.value }))} className="field-input" /></div>
            </div>
            <div><label className="field-label">Contact email</label><input type="email" value={instForm.contact_email} onChange={(e) => setInstForm((f) => ({ ...f, contact_email: e.target.value }))} className="field-input" /></div>
            <button type="submit" disabled={saving === "inst"} className="btn-primary w-full">{saving === "inst" ? <Loader2 className="size-4 animate-spin" /> : <Plus className="size-4" />} Create institution</button>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  )
}

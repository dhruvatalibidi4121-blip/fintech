import { useEffect, useState } from "react"
import {
  Building2,
  CheckCircle2,
  FileText,
  Landmark,
  Loader2,
  MapPin,
  PieChart as PieIcon,
  RefreshCw,
  Users,
} from "lucide-react"
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts"
import toast from "react-hot-toast"
import { api, apiError } from "@/lib/api"
import { formatDate, inr } from "@/lib/utils"
import { PageHeader, StatCard } from "@/components/shared"

interface Dash {
  stats: { total_entrepreneurs: number; reports_generated: number; market_analyses: number; loan_calculations: number; applications: number }
  scheme_split: { scheme: string; count: number }[]
  district_demand: { district: string; analyses: number; avg_demand: number }[]
  category_split: { category: string; count: number }[]
  risk_summary: { level: string; count: number }[]
  recent_applications: { id: string; scheme_code: string; requested_amount: number; status: string; created_at: string }[]
  disclaimer: string
}

interface AppRow {
  id: string
  user_id: string
  scheme_code: string
  requested_amount: number
  status: string
  officer_comments: string
  created_at: string
}

interface ReportRow {
  id: string
  title: string
  business_name: string
  location_label: string
  status: string
  beneficiary: string
  is_demo: boolean
  created_at: string
}

interface EnquiryRow {
  id: string
  applicant_name: string
  business_name: string
  requested_amount: number
  status: string
  bank_comment: string
  created_at: string
  meta?: { bank_name?: string; product_name?: string }
}

const COLORS = ["#087653", "#16834A", "#B7791F", "#C0392B", "#6b8f80", "#6B7C74"]
const APP_STATUSES = ["submitted", "under_review", "need_more_info", "approved", "rejected"]
const REPORT_STATUSES = ["draft", "generated", "under_review", "reviewed", "flagged"]

export default function Institutional() {
  const [dash, setDash] = useState<Dash | null>(null)
  const [apps, setApps] = useState<AppRow[]>([])
  const [reports, setReports] = useState<ReportRow[]>([])
  const [enquiries, setEnquiries] = useState<EnquiryRow[]>([])
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [saving, setSaving] = useState("")

  async function load(initial = false) {
    if (initial) setLoading(true)
    else setRefreshing(true)
    try {
      const [d, a, r, e] = await Promise.all([
        api.get<Dash>("/institutional/dashboard"),
        api.get<AppRow[]>("/applications/"),
        api.get<ReportRow[]>("/institutional/reports"),
        api.get<EnquiryRow[]>("/financial/partner/enquiries").catch(() => ({ data: [] as EnquiryRow[] })),
      ])
      setDash(d.data)
      setApps(a.data)
      setReports(r.data)
      setEnquiries(e.data)
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }

  useEffect(() => { load(true) }, [])

  async function reviewApp(app: AppRow, status: string, comments: string) {
    setSaving(app.id)
    try {
      const { data } = await api.patch<AppRow>(`/applications/${app.id}/review`, { status, officer_comments: comments })
      setApps((prev) => prev.map((x) => (x.id === app.id ? data : x)))
      toast.success("Application updated")
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setSaving("")
    }
  }

  async function updateReport(report: ReportRow, status: string) {
    setSaving(report.id)
    try {
      await api.patch(`/institutional/reports/${report.id}/status`, { status })
      setReports((prev) => prev.map((x) => (x.id === report.id ? { ...x, status } : x)))
      toast.success("Report status updated")
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setSaving("")
    }
  }

  async function updateEnquiry(row: EnquiryRow, status: string) {
    setSaving(row.id)
    try {
      await api.patch(`/financial/enquiries/${row.id}`, { status })
      setEnquiries((prev) => prev.map((x) => x.id === row.id ? { ...x, status } : x))
      toast.success("Enquiry updated")
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setSaving("")
    }
  }

  if (loading) return <div className="space-y-4">{[0, 1, 2].map((i) => <div key={i} className="card-surface h-40 animate-pulse" />)}</div>

  return (
    <div className="space-y-6">
      <PageHeader
        icon={Building2}
        eyebrow="Institutional partner"
        title="Institutional Dashboard"
        description="Monitor entrepreneur activity, review feasibility reports and process loan applications across your region."
        actions={<button onClick={() => load()} disabled={refreshing} className="btn-secondary">{refreshing ? <Loader2 className="size-4 animate-spin" /> : <RefreshCw className="size-4" />} Refresh</button>}
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <StatCard label="Entrepreneurs" value={dash?.stats.total_entrepreneurs ?? 0} icon={Users} accent="forest" />
        <StatCard label="Reports" value={dash?.stats.reports_generated ?? 0} icon={FileText} accent="emerald" delay={60} />
        <StatCard label="Market analyses" value={dash?.stats.market_analyses ?? 0} icon={MapPin} accent="gold" delay={120} />
        <StatCard label="Loan calculations" value={dash?.stats.loan_calculations ?? 0} icon={Landmark} accent="slate" delay={180} />
        <StatCard label="Applications" value={dash?.stats.applications ?? 0} icon={CheckCircle2} accent="forest" delay={240} />
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <div className="card-surface">
          <h2 className="flex items-center gap-1.5 font-display text-[17px] font-semibold text-heading"><PieIcon className="size-4 text-forest-500" /> Scheme distribution</h2>
          <div className="mt-2 h-56">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={dash?.scheme_split ?? []} dataKey="count" nameKey="scheme" innerRadius={45} outerRadius={75} paddingAngle={2} stroke="none">
                  {(dash?.scheme_split ?? []).map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="flex flex-wrap justify-center gap-2">
            {(dash?.scheme_split ?? []).map((s, i) => (
              <span key={s.scheme} className="flex items-center gap-1 text-[13px] text-muted"><span className="size-2 rounded-full" style={{ background: COLORS[i % COLORS.length] }} /> {s.scheme} · {s.count}</span>
            ))}
          </div>
        </div>

        <div className="card-surface">
          <h2 className="font-display text-[17px] font-semibold text-heading">District demand</h2>
          <div className="mt-2 h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={dash?.district_demand ?? []}>
                <CartesianGrid vertical={false} stroke="#EAF1EC" />
                <XAxis dataKey="district" tickLine={false} axisLine={false} fontSize={12} stroke="#6B7C74" />
                <YAxis tickLine={false} axisLine={false} fontSize={12} stroke="#6B7C74" width={30} />
                <Tooltip />
                <Bar dataKey="avg_demand" name="Avg demand" fill="#087653" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card-surface">
          <h2 className="font-display text-[17px] font-semibold text-heading">Category interest</h2>
          <div className="mt-2 h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={dash?.category_split ?? []} layout="vertical" margin={{ left: 8 }}>
                <CartesianGrid horizontal={false} stroke="#EAF1EC" />
                <XAxis type="number" tickLine={false} axisLine={false} fontSize={12} stroke="#6B7C74" />
                <YAxis type="category" dataKey="category" tickLine={false} axisLine={false} fontSize={12} stroke="#6B7C74" width={80} />
                <Tooltip />
                <Bar dataKey="count" name="Recommendations" fill="#16834A" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card-surface">
          <h2 className="font-display text-[17px] font-semibold text-heading">Risk profile</h2>
          <div className="mt-4 space-y-3">
            {(dash?.risk_summary ?? []).map((r) => {
              const total = (dash?.risk_summary ?? []).reduce((a, b) => a + b.count, 0) || 1
              const pct = Math.round((r.count / total) * 100)
              return (
                <div key={r.level}>
                  <div className="flex justify-between text-[13px]"><span className="font-semibold capitalize text-ink">{r.level} risk</span><span className="text-muted">{r.count} · {pct}%</span></div>
                  <div className="mt-1 h-2 overflow-hidden rounded-full bg-canvas"><div className={`h-full rounded-full ${r.level === "high" ? "bg-[#C0392B]" : r.level === "low" ? "bg-forest-500" : "bg-gold-soft"}`} style={{ width: `${pct}%` }} /></div>
                </div>
              )
            })}
          </div>
          <p className="mt-4 rounded-lg bg-canvas p-2 text-[13px] text-muted">{dash?.disclaimer}</p>
        </div>
      </div>

      <div className="card-surface overflow-hidden">
        <h2 className="font-display text-[17px] font-semibold text-heading">Recent applications</h2>
        <p className="text-[13px] text-muted">Review and update application status. Comments are visible to the applicant.</p>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full min-w-[720px] text-left text-xs">
            <thead className="bg-canvas text-[12px] uppercase text-muted">
              <tr><th className="px-3 py-2 font-semibold">Applicant</th><th className="px-3 py-2 font-semibold">Scheme</th><th className="px-3 py-2 font-semibold">Requested</th><th className="px-3 py-2 font-semibold">Date</th><th className="px-3 py-2 font-semibold">Status</th><th className="px-3 py-2 font-semibold">Action</th></tr>
            </thead>
            <tbody>
              {apps.length === 0 && <tr><td colSpan={6} className="px-3 py-6 text-center text-muted">No applications yet.</td></tr>}
              {apps.map((a) => (
                <tr key={a.id} className="border-t border-[#F1F6F2]">
                  <td className="px-3 py-2 font-semibold text-ink">{a.user_id.slice(0, 8)}…</td>
                  <td className="px-3 py-2 capitalize text-muted">{a.scheme_code.replace(/_/g, " ")}</td>
                  <td className="px-3 py-2 font-semibold text-ink">{inr(a.requested_amount, true)}</td>
                  <td className="px-3 py-2 text-muted">{formatDate(a.created_at)}</td>
                  <td className="px-3 py-2"><span className="rounded-full bg-canvas px-2 py-0.5 text-[12px] font-bold capitalize text-muted">{a.status.replace(/_/g, " ")}</span></td>
                  <td className="px-3 py-2">
                    <select
                      disabled={saving === a.id}
                      value={a.status}
                      onChange={(e) => reviewApp(a, e.target.value, a.officer_comments)}
                      className="field-input h-7 w-auto px-2 text-[13px]"
                    >
                      {APP_STATUSES.map((s) => <option key={s} value={s}>{s.replace(/_/g, " ")}</option>)}
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card-surface overflow-hidden">
        <h2 className="font-display text-[17px] font-semibold text-heading">Bank connect enquiries</h2>
        <p className="text-[13px] text-muted">Consent-based leads shared by entrepreneurs. Status starts at Pending Bank Integration; Demo Mode enquiries are simulated, and only a verified bank partner API submits a real enquiry.</p>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full min-w-[720px] text-left text-xs">
            <thead className="bg-canvas text-[12px] uppercase text-muted">
              <tr><th className="px-3 py-2 font-semibold">Applicant</th><th className="px-3 py-2 font-semibold">Business / Product</th><th className="px-3 py-2 font-semibold">Requested</th><th className="px-3 py-2 font-semibold">Date</th><th className="px-3 py-2 font-semibold">Status</th></tr>
            </thead>
            <tbody>
              {enquiries.length === 0 && <tr><td colSpan={5} className="px-3 py-6 text-center text-muted">No enquiries yet.</td></tr>}
              {enquiries.map((e) => (
                <tr key={e.id} className="border-t border-[#F1F6F2]">
                  <td className="px-3 py-2 font-semibold text-ink">{e.applicant_name || "—"}</td>
                  <td className="px-3 py-2 text-muted">{e.business_name || "—"}{e.meta?.product_name ? ` · ${e.meta.product_name}` : ""}</td>
                  <td className="px-3 py-2 font-semibold text-ink">{inr(e.requested_amount, true)}</td>
                  <td className="px-3 py-2 text-muted">{formatDate(e.created_at)}</td>
                  <td className="px-3 py-2">
                    <select disabled={saving===e.id} value={e.status} onChange={(ev)=>updateEnquiry(e, ev.target.value)} className="field-input h-7 w-auto px-2 text-[13px]">
                      {["Pending Bank Integration","Demo Enquiry","Submitted to Partner","Contacted","Approved","Rejected","Cancelled"].map(s=> <option key={s} value={s}>{s}</option>)}
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card-surface overflow-hidden">
        <h2 className="font-display text-[17px] font-semibold text-heading">Submitted feasibility reports</h2>
        <p className="text-[13px] text-muted">Update the review workflow status for reports shared with your institution.</p>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full min-w-[720px] text-left text-xs">
            <thead className="bg-canvas text-[12px] uppercase text-muted">
              <tr><th className="px-3 py-2 font-semibold">Report</th><th className="px-3 py-2 font-semibold">Beneficiary</th><th className="px-3 py-2 font-semibold">Location</th><th className="px-3 py-2 font-semibold">Date</th><th className="px-3 py-2 font-semibold">Status</th></tr>
            </thead>
            <tbody>
              {reports.length === 0 && <tr><td colSpan={5} className="px-3 py-6 text-center text-muted">No reports submitted yet.</td></tr>}
              {reports.map((r) => (
                <tr key={r.id} className="border-t border-[#F1F6F2]">
                  <td className="px-3 py-2"><p className="font-semibold text-ink">{r.title}</p><p className="text-[12px] text-muted">{r.business_name}</p></td>
                  <td className="px-3 py-2 text-muted">{r.beneficiary}</td>
                  <td className="px-3 py-2 text-muted">{r.location_label || "—"}</td>
                  <td className="px-3 py-2 text-muted">{formatDate(r.created_at)}</td>
                  <td className="px-3 py-2">
                    <select
                      disabled={saving === r.id}
                      value={r.status}
                      onChange={(e) => updateReport(r, e.target.value)}
                      className="field-input h-7 w-auto px-2 text-[13px] capitalize"
                    >
                      {REPORT_STATUSES.map((s) => <option key={s} value={s}>{s.replace(/_/g, " ")}</option>)}
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}

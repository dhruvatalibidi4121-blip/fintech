import { useCallback, useEffect, useMemo, useState } from "react"
import { Link } from "react-router-dom"
import { AlertTriangle, CalendarClock, CheckCircle2, Loader2, Plus, ReceiptText, Wallet } from "lucide-react"
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts"
import toast from "react-hot-toast"
import { api, apiError } from "@/lib/api"
import type { RepaymentResult } from "@/lib/types"
import { inr } from "@/lib/utils"
import { EmptyState, LevelBadge, PageHeader } from "@/components/shared"
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog"

interface LoanOption {
  id: string
  scheme_code: string
  scheme: string
  project_cost: number
  eligible_loan: number
  interest_rate: number
  tenure_years: number
  moratorium_months: number
}

const EXPENSE_FIELDS = [
  { key: "raw_material", label: "Raw material" },
  { key: "labour", label: "Labour" },
  { key: "transportation", label: "Transportation" },
  { key: "electricity", label: "Electricity" },
  { key: "maintenance", label: "Maintenance" },
  { key: "working_capital", label: "Working capital" },
] as const

export default function Repayment() {
  const [loans, setLoans] = useState<LoanOption[]>([])
  const [loanId, setLoanId] = useState("")
  const [margin, setMargin] = useState(100000)
  const [creating, setCreating] = useState(false)
  const [loading, setLoading] = useState(true)
  const [running, setRunning] = useState(false)
  const [result, setResult] = useState<RepaymentResult | null>(null)
  const [showAll, setShowAll] = useState(false)

  const [params, setParams] = useState({
    principal: 0,
    annual_rate: 8,
    tenure_years: 7,
    moratorium_months: 6,
    start_date: new Date().toISOString().slice(0, 10),
    capitalize_interest: true,
    monthly_revenue: 100000,
  })
  const [expenses, setExpenses] = useState<Record<string, number>>({
    raw_material: 38000, labour: 18000, transportation: 7000, electricity: 5000, maintenance: 5000, working_capital: 4000,
  })

  const applyLoan = useCallback((loan: LoanOption) => {
    setParams((p) => ({
      ...p,
      principal: loan.eligible_loan,
      annual_rate: loan.interest_rate,
      tenure_years: loan.tenure_years,
      moratorium_months: loan.moratorium_months,
    }))
  }, [])

  const loadLoans = useCallback(async (selectId?: string) => {
    const { data } = await api.get<LoanOption[]>("/loans/")
    setLoans(data)
    const id = selectId ?? data[0]?.id ?? ""
    setLoanId(id)
    const loan = data.find((l) => l.id === id)
    if (loan) applyLoan(loan)
    return data
  }, [applyLoan])

  useEffect(() => {
    loadLoans().catch((err) => toast.error(apiError(err))).finally(() => setLoading(false))
  }, [loadLoans])

  async function createFromMargin() {
    setCreating(true)
    try {
      const { data } = await api.post("/loans/quick", { available_margin: margin })
      await loadLoans(data.id)
      toast.success(data.eligible_loan > 0 ? "Loan calculation created" : "Created — but no eligible loan under scheme limits")
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setCreating(false)
    }
  }

  async function generate(e?: React.FormEvent) {
    e?.preventDefault()
    if (!params.principal || params.principal <= 0) {
      toast.error("Select a loan or create one from your margin capital")
      return
    }
    setRunning(true)
    try {
      const expenseTotal = Object.values(expenses).reduce((a, b) => a + b, 0)
      const { data } = await api.post<RepaymentResult>("/loans/repayment", {
        loan_id: loanId || undefined,
        principal: params.principal,
        annual_rate: params.annual_rate,
        tenure_years: params.tenure_years,
        moratorium_months: params.moratorium_months,
        start_date: params.start_date,
        capitalize_interest: params.capitalize_interest,
        monthly_revenue: params.monthly_revenue,
        monthly_expenses: expenseTotal,
        expenses,
      })
      setResult(data)
      toast.success("Repayment schedule generated")
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setRunning(false)
    }
  }

  const chartData = useMemo(() => {
    if (!result) return []
    return result.schedule.rows.map((r) => ({
      label: r.label,
      Principal: r.principal,
      Interest: r.interest,
      Balance: r.closing_balance,
    }))
  }, [result])

  const totalExpenses = Object.values(expenses).reduce((a, b) => a + b, 0)
  const expenseItems = EXPENSE_FIELDS.map((f) => ({ label: f.label, amount: expenses[f.key] ?? 0 }))

  return (
    <div className="space-y-6">
      <PageHeader
        icon={CalendarClock}
        eyebrow="Amortisation & cash flow"
        title="Loan Repayment Planner"
        description="Build a quarterly repayment schedule with a moratorium, then check affordability against your projected business cash flow."
      />

      {loading ? (
        <div className="card-surface h-48 animate-pulse" />
      ) : (
        <div className="grid gap-5 lg:grid-cols-[380px_1fr]">
          <div className="space-y-4">
            <form onSubmit={generate} className="card-surface space-y-4">
              <div>
                <div className="mb-1.5 flex items-center justify-between">
                  <label className="field-label !mb-0">Loan</label>
                  <button type="button" onClick={() => setShowAll(true)} className="text-[13px] font-bold text-forest-600 hover:underline"><Plus className="inline size-3" /> New from margin</button>
                </div>
                <select value={loanId} onChange={(e) => { setLoanId(e.target.value); const l = loans.find((x) => x.id === e.target.value); if (l) applyLoan(l) }} className="field-input">
                  <option value="">Manual entry</option>
                  {loans.map((l) => <option key={l.id} value={l.id}>{inr(l.project_cost, true)} project · {inr(l.eligible_loan, true)} loan · {l.scheme}</option>)}
                </select>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="field-label">Principal (₹)</label>
                  <input type="number" min={0} value={params.principal} onChange={(e) => setParams((p) => ({ ...p, principal: Number(e.target.value) }))} className="field-input" />
                </div>
                <div>
                  <label className="field-label">Interest % p.a.</label>
                  <input type="number" min={0} step={0.1} value={params.annual_rate} onChange={(e) => setParams((p) => ({ ...p, annual_rate: Number(e.target.value) }))} className="field-input" />
                </div>
                <div>
                  <label className="field-label">Tenure (years)</label>
                  <input type="number" min={1} max={15} value={params.tenure_years} onChange={(e) => setParams((p) => ({ ...p, tenure_years: Number(e.target.value) }))} className="field-input" />
                </div>
                <div>
                  <label className="field-label">Moratorium (months)</label>
                  <input type="number" min={0} max={24} value={params.moratorium_months} onChange={(e) => setParams((p) => ({ ...p, moratorium_months: Number(e.target.value) }))} className="field-input" />
                </div>
                <div className="col-span-2">
                  <label className="field-label">Repayment start date</label>
                  <input type="date" value={params.start_date} onChange={(e) => setParams((p) => ({ ...p, start_date: e.target.value }))} className="field-input" />
                </div>
              </div>

              <label className="flex items-center justify-between rounded-xl bg-canvas p-3">
                <span className="text-xs font-semibold text-ink">Capitalise interest during moratorium</span>
                <input type="checkbox" checked={params.capitalize_interest} onChange={(e) => setParams((p) => ({ ...p, capitalize_interest: e.target.checked }))} className="size-4 accent-forest-500" />
              </label>
              <p className="-mt-2 text-[13px] text-muted">When off, accrued interest is added to the first repayment instalment — it is never waived.</p>

              <div className="rounded-xl border border-[#EAF1EC] p-3">
                <p className="mb-2 flex items-center gap-1.5 text-xs font-bold text-ink"><ReceiptText className="size-3.5 text-forest-500" /> Monthly operating expenses</p>
                <div className="grid grid-cols-2 gap-2">
                  {EXPENSE_FIELDS.map((f) => (
                    <div key={f.key}>
                      <label className="mb-0.5 block text-[12px] font-semibold text-muted">{f.label}</label>
                      <input type="number" min={0} value={expenses[f.key]} onChange={(e) => setExpenses((x) => ({ ...x, [f.key]: Number(e.target.value) }))} className="field-input h-8 px-2 text-xs" />
                    </div>
                  ))}
                </div>
                <div className="mt-2 flex items-center justify-between text-[13px]"><span className="text-muted">Total monthly</span><strong className="text-ink">{inr(totalExpenses)}</strong></div>
              </div>

              <div>
                <label className="field-label">Estimated monthly revenue (₹)</label>
                <input type="number" min={0} value={params.monthly_revenue} onChange={(e) => setParams((p) => ({ ...p, monthly_revenue: Number(e.target.value) }))} className="field-input" />
              </div>

              <button type="submit" disabled={running} className="btn-primary h-11 w-full">
                {running ? <Loader2 className="size-4 animate-spin" /> : <CalendarClock className="size-4" />} Generate schedule
              </button>
            </form>
          </div>

          <div className="space-y-5">
            {!result ? (
              <EmptyState
                icon={CalendarClock}
                title="No repayment schedule yet"
                description="Select a loan (or create one from your margin capital), set your terms and generate a quarterly amortisation schedule."
                action={loans.length === 0 ? <button onClick={() => setShowAll(true)} className="btn-primary">Create from margin</button> : undefined}
              />
            ) : (
              <>
                <div className="grid gap-3 sm:grid-cols-4">
                  <div className="card-surface">
                    <p className="text-[13px] font-semibold uppercase text-muted">Quarterly instalment</p>
                    <p className="mt-1 font-display text-xl font-extrabold text-forest-600">{inr(result.schedule.quarterly_instalment)}</p>
                  </div>
                  <div className="card-surface">
                    <p className="text-[13px] font-semibold uppercase text-muted">Total interest</p>
                    <p className="mt-1 font-display text-xl font-extrabold text-ink">{inr(result.schedule.total_interest, true)}</p>
                  </div>
                  <div className="card-surface">
                    <p className="text-[13px] font-semibold uppercase text-muted">Total repayment</p>
                    <p className="mt-1 font-display text-xl font-extrabold text-ink">{inr(result.schedule.total_repayment, true)}</p>
                  </div>
                  <div className="card-surface">
                    <p className="text-[13px] font-semibold uppercase text-muted">Starts</p>
                    <p className="mt-1 font-display text-xl font-semibold text-heading">{new Date(result.schedule.start_date).toLocaleDateString("en-IN", { month: "short", year: "numeric" })}</p>
                  </div>
                </div>

                <div className="grid gap-5 lg:grid-cols-2">
                  <div className="card-surface">
                    <h3 className="font-display text-[17px] font-semibold text-heading">Amortisation schedule</h3>
                    <p className="text-[13px] text-muted">{result.schedule.moratorium_periods} moratorium period(s) · quarterly repayments</p>
                    <div className="mt-2 h-52">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={chartData} barCategoryGap={2}>
                          <CartesianGrid vertical={false} stroke="#EAF1EC" />
                          <XAxis dataKey="label" tickLine={false} axisLine={false} fontSize={12} stroke="#6B7C74" interval={Math.ceil(chartData.length / 10)} />
                          <YAxis tickFormatter={(v) => inr(v, true)} tickLine={false} axisLine={false} fontSize={12} stroke="#6B7C74" width={48} />
                          <Tooltip formatter={(v: number) => inr(v)} />
                          <Legend iconType="circle" wrapperStyle={{ fontSize: 10 }} />
                          <Bar dataKey="Principal" stackId="a" fill="#087653" radius={[3, 3, 0, 0]} />
                          <Bar dataKey="Interest" stackId="a" fill="#B7791F" radius={[3, 3, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                  <div className="card-surface">
                    <h3 className="font-display text-[17px] font-semibold text-heading">Outstanding balance</h3>
                    <p className="text-[13px] text-muted">Closing balance over the repayment period</p>
                    <div className="mt-2 h-52">
                      <ResponsiveContainer width="100%" height="100%">
                        <AreaChart data={chartData}>
                          <defs>
                            <linearGradient id="bal" x1="0" y1="0" x2="0" y2="1">
                              <stop offset="0%" stopColor="#16834A" stopOpacity={0.4} />
                              <stop offset="100%" stopColor="#16834A" stopOpacity={0.02} />
                            </linearGradient>
                          </defs>
                          <CartesianGrid vertical={false} stroke="#EAF1EC" />
                          <XAxis dataKey="label" tickLine={false} axisLine={false} fontSize={12} stroke="#6B7C74" interval={Math.ceil(chartData.length / 10)} />
                          <YAxis tickFormatter={(v) => inr(v, true)} tickLine={false} axisLine={false} fontSize={12} stroke="#6B7C74" width={48} />
                          <Tooltip formatter={(v: number) => inr(v)} />
                          <Area type="monotone" dataKey="Balance" stroke="#087653" strokeWidth={2} fill="url(#bal)" />
                        </AreaChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                </div>

                <div className="card-surface">
                  <div className="flex items-center justify-between">
                    <h3 className="font-display text-[17px] font-semibold text-heading">Repayment affordability</h3>
                    <LevelBadge level={result.affordability.band} />
                  </div>
                  <div className="mt-3 grid gap-3 sm:grid-cols-4">
                    <div><p className="text-[13px] text-muted">Monthly cash flow</p><p className="text-sm font-bold text-ink">{inr(result.affordability.monthly_cash_flow)}</p></div>
                    <div><p className="text-[13px] text-muted">Monthly instalment</p><p className="text-sm font-bold text-ink">{inr(result.affordability.monthly_instalment)}</p></div>
                    <div><p className="text-[13px] text-muted">Coverage ratio</p><p className="text-sm font-bold text-ink">{result.affordability.coverage_ratio ? `${result.affordability.coverage_ratio}x` : "—"}</p></div>
                    <div><p className="text-[13px] text-muted">Monthly revenue</p><p className="text-sm font-bold text-ink">{inr(result.monthly_revenue)}</p></div>
                  </div>
                  <p className="mt-2 text-[13px] text-muted">{result.affordability.note}</p>
                  {result.affordability.band === "at_risk" && (
                    <p className="mt-2 flex items-center gap-1.5 rounded-lg bg-red-50 p-2 text-[13px] text-[#C0392B]"><AlertTriangle className="size-3.5" /> Projected cash flow may not comfortably cover instalments. Consider a smaller loan or higher revenue.</p>
                  )}
                  {(result.affordability.band === "comfortable" || result.affordability.band === "manageable") && (
                    <p className="mt-2 flex items-center gap-1.5 rounded-lg bg-forest-50 p-2 text-[13px] text-forest-700"><CheckCircle2 className="size-3.5" /> Projected cash flow covers instalments with a healthy buffer.</p>
                  )}
                </div>

                <div className="card-surface overflow-hidden">
                  <div className="flex items-center justify-between">
                    <h3 className="font-display text-[17px] font-semibold text-heading">Quarterly repayment schedule</h3>
                    <span className="text-[13px] text-muted">{result.schedule.rows.length} periods</span>
                  </div>
                  <div className="mt-3 max-h-[420px] overflow-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="sticky top-0 bg-canvas text-[12px] uppercase text-muted">
                        <tr>
                          <th className="px-2 py-2 font-semibold">Quarter</th>
                          <th className="px-2 py-2 font-semibold">Opening</th>
                          <th className="px-2 py-2 font-semibold">Principal</th>
                          <th className="px-2 py-2 font-semibold">Interest</th>
                          <th className="px-2 py-2 font-semibold">Instalment</th>
                          <th className="px-2 py-2 font-semibold">Closing</th>
                        </tr>
                      </thead>
                      <tbody>
                        {result.schedule.rows.map((r) => (
                          <tr key={r.period} className={`border-t border-[#F1F6F2] ${r.label.startsWith("M") ? "bg-forest-50/40" : ""}`}>
                            <td className="px-2 py-1.5 font-bold text-ink">{r.label}</td>
                            <td className="px-2 py-1.5 text-muted">{inr(r.opening_balance)}</td>
                            <td className="px-2 py-1.5 text-ink">{inr(r.principal)}</td>
                            <td className="px-2 py-1.5 text-[#8A5A12]">{inr(r.interest)}</td>
                            <td className="px-2 py-1.5 font-semibold text-ink">{inr(r.instalment)}</td>
                            <td className="px-2 py-1.5 text-muted">{inr(r.closing_balance)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="card-surface">
                    <h3 className="font-display text-[17px] font-semibold text-heading">Operating expenses</h3>
                    <div className="mt-2 space-y-1">
                      {expenseItems.map((e) => (
                        <div key={e.label} className="flex justify-between text-[13px]"><span className="text-muted">{e.label}</span><span className="font-semibold text-ink">{inr(e.amount)}</span></div>
                      ))}
                      <div className="flex justify-between border-t border-[#EAF1EC] pt-1 text-xs"><span className="font-bold text-ink">Total monthly</span><span className="font-bold text-forest-600">{inr(totalExpenses)}</span></div>
                    </div>
                  </div>
                  <div className="card-surface">
                    <h3 className="font-display text-[17px] font-semibold text-heading">Monthly cash flow</h3>
                    <div className="mt-2 space-y-1">
                      <div className="flex justify-between text-[13px]"><span className="text-muted">Revenue</span><span className="font-semibold text-ink">{inr(result.monthly_revenue)}</span></div>
                      <div className="flex justify-between text-[13px]"><span className="text-muted">Operating expenses</span><span className="font-semibold text-ink">− {inr(result.monthly_expenses)}</span></div>
                      <div className="flex justify-between border-t border-[#EAF1EC] pt-1 text-xs"><span className="font-bold text-ink">Operating cash flow</span><span className="font-bold text-forest-600">{inr(result.monthly_cash_flow)}</span></div>
                    </div>
                  </div>
                </div>

                <Link to="/dashboard/feasibility" className="btn-secondary w-full justify-center">Include this schedule in a feasibility report</Link>
              </>
            )}
          </div>
        </div>
      )}

      <Dialog open={showAll} onOpenChange={setShowAll}>
        <DialogContent className="max-w-md">
          <DialogHeader><DialogTitle>Create a loan from margin capital</DialogTitle></DialogHeader>
          <p className="text-[13px] text-muted">We apply the 10% beneficiary / 90% institutional split and route to the correct scheme.</p>
          <div>
            <label className="field-label mt-3">Available margin capital (₹)</label>
            <input type="number" min={0} value={margin} onChange={(e) => setMargin(Number(e.target.value))} className="field-input" />
          </div>
          <button onClick={createFromMargin} disabled={creating} className="btn-primary mt-4 w-full">
            {creating ? <Loader2 className="size-4 animate-spin" /> : <Wallet className="size-4" />} Create calculation
          </button>
        </DialogContent>
      </Dialog>
    </div>
  )
}

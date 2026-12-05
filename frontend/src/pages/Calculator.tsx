import { useEffect, useMemo, useState } from "react"
import { Link } from "react-router-dom"
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Coins,
  Info,
  Landmark,
  Loader2,
  PieChart as PieIcon,
  Wallet,
} from "lucide-react"
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts"
import toast from "react-hot-toast"
import { api, apiError } from "@/lib/api"
import type { Scheme } from "@/lib/types"
import { inr } from "@/lib/utils"
import { PageHeader } from "@/components/shared"

interface CalcResult {
  id?: string
  scheme: string | null
  scheme_code: string | null
  available_margin: number
  project_cost: number
  beneficiary_contribution: number
  loan_required: number
  eligible_loan: number
  additional_funding_required: number
  is_within_scheme: boolean
  interest_rate: number
  tenure_years: number
  moratorium_months: number
  warnings: string[]
}

const PRESETS = [50000, 100000, 250000, 500000, 1000000]

export default function Calculator() {
  const [margin, setMargin] = useState(100000)
  const [contribution, setContribution] = useState(0.1)
  const [result, setResult] = useState<CalcResult | null>(null)
  const [schemes, setSchemes] = useState<Scheme[]>([])
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    api.get<Scheme[]>("/catalog/schemes").then((r) => setSchemes(r.data)).catch(() => {})
  }, [])

  useEffect(() => {
    const t = setTimeout(async () => {
      if (margin < 0) return
      setLoading(true)
      try {
        const { data } = await api.post<CalcResult>("/loans/calculate", { available_margin: margin, contribution_pct: contribution })
        setResult(data)
      } catch (err) {
        toast.error(apiError(err))
      } finally {
        setLoading(false)
      }
    }, 350)
    return () => clearTimeout(t)
  }, [margin, contribution])

  const pieData = useMemo(() => {
    if (!result) return []
    return [
      { name: "Eligible loan", value: result.eligible_loan, color: "#087653" },
      { name: "Beneficiary contribution", value: result.beneficiary_contribution, color: "#B7791F" },
      { name: "Additional funding", value: result.additional_funding_required, color: "#C0392B" },
    ].filter((d) => d.value > 0)
  }, [result])

  return (
    <div className="space-y-6">
      <PageHeader
        icon={Wallet}
        eyebrow="Financial modelling"
        title="Smart Financial Calculator"
        description="10% beneficiary contribution and 90% institutional loan, routed to the correct scheme with hard caps and eligibility warnings."
      />

      <div className="grid gap-5 lg:grid-cols-[400px_1fr]">
        <div className="card-surface h-fit space-y-5">
          <div>
            <label className="field-label">Available margin capital (₹)</label>
            <div className="relative">
              <span className="absolute left-3.5 top-1/2 -translate-y-1/2 text-sm font-bold text-muted">₹</span>
              <input type="number" min={0} value={margin} onChange={(e) => setMargin(Number(e.target.value))} className="field-input pl-7 text-lg font-bold" />
            </div>
            <input type="range" min={10000} max={5000000} step={10000} value={margin} onChange={(e) => setMargin(Number(e.target.value))} className="mt-3 w-full accent-forest-500" />
            <div className="mt-2 flex flex-wrap gap-1.5">
              {PRESETS.map((p) => (
                <button key={p} onClick={() => setMargin(p)} className="rounded-lg border border-[#DCE6DF] px-2 py-1 text-[13px] font-semibold text-muted hover:border-forest-300 hover:text-forest-600">{inr(p, true)}</button>
              ))}
            </div>
          </div>

          <div>
            <div className="flex items-center justify-between">
              <label className="field-label !mb-0">Beneficiary contribution</label>
              <span className="text-sm font-bold text-forest-600">{Math.round(contribution * 100)}%</span>
            </div>
            <input type="range" min={5} max={50} step={1} value={contribution * 100} onChange={(e) => setContribution(Number(e.target.value) / 100)} className="mt-2 w-full accent-forest-500" />
            <p className="mt-1 text-[13px] text-muted">Default is 10% as per scheme guidelines. Explore alternatives below.</p>
          </div>

          <div className="rounded-xl bg-canvas p-3">
            <p className="flex items-center gap-1.5 text-xs font-bold text-ink"><Coins className="size-3.5 text-forest-500" /> Formula</p>
            <p className="mt-1 font-mono text-[13px] text-muted">Project cost = Margin ÷ {Math.round(contribution * 100)}%</p>
            <p className="mt-0.5 font-mono text-[13px] text-muted">Loan = Project cost × {Math.round((1 - contribution) * 100)}%</p>
          </div>

          <div className="space-y-2">
            {schemes.map((s) => {
              const active = result?.scheme_code === s.code
              return (
                <div key={s.code} className={`rounded-xl border p-3 transition ${active ? "border-forest-400 bg-forest-50/60" : "border-[#EAF1EC]"}`}>
                  <div className="flex items-center justify-between">
                    <p className="text-xs font-bold text-ink">{s.name}</p>
                    {active && <span className="rounded-full bg-forest-500 px-2 py-0.5 text-[12px] font-bold text-white">Applicable</span>}
                  </div>
                  <p className="mt-1 text-[13px] text-muted">Project ≤ {inr(s.max_project_cost, true)} · loan ≤ {inr(s.max_loan_amount, true)} · {s.interest_rate}%</p>
                </div>
              )
            })}
          </div>
        </div>

        <div className="space-y-5">
          <div className="card-surface">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="font-display text-lg font-semibold text-heading">Financial breakdown</h2>
                <p className="text-[13px] text-muted">Calculated instantly as you adjust inputs</p>
              </div>
              {loading && <Loader2 className="size-4 animate-spin text-forest-500" />}
            </div>

            {result ? (
              <>
                <div className="mt-4 grid gap-3 sm:grid-cols-3">
                  <div className="rounded-2xl bg-forest-500 p-4 text-white">
                    <p className="text-[13px] font-semibold uppercase text-white">Total project cost</p>
                    <p className="mt-1 font-display text-2xl font-extrabold">{inr(result.project_cost, true)}</p>
                    <p className="mt-0.5 text-[13px] text-white">{inr(result.project_cost)}</p>
                  </div>
                  <div className="rounded-2xl border border-[#EAF1EC] bg-canvas p-4">
                    <p className="text-[13px] font-semibold uppercase text-muted">Beneficiary contribution</p>
                    <p className="mt-1 font-display text-2xl font-extrabold text-gold-soft">{inr(result.beneficiary_contribution, true)}</p>
                    <p className="mt-0.5 text-[13px] text-muted">{Math.round(contribution * 100)}% of project</p>
                  </div>
                  <div className="rounded-2xl border border-[#EAF1EC] bg-canvas p-4">
                    <p className="text-[13px] font-semibold uppercase text-muted">Eligible loan (capped)</p>
                    <p className="mt-1 font-display text-2xl font-extrabold text-forest-600">{inr(result.eligible_loan, true)}</p>
                    <p className="mt-0.5 text-[13px] text-muted">{inr(result.loan_required)} required</p>
                  </div>
                </div>

                {result.additional_funding_required > 0 && (
                  <div className="mt-3 rounded-xl border border-red-100 bg-red-50 p-3 text-xs text-[#C0392B]">
                    <AlertTriangle className="mr-1 inline size-3.5" />
                    Additional funding required: <strong>{inr(result.additional_funding_required)}</strong> because the scheme loan is capped.
                  </div>
                )}

                <div className="mt-5 grid gap-5 sm:grid-cols-2">
                  <div>
                    <div className="mb-2 flex items-center gap-1.5 text-xs font-bold text-ink"><PieIcon className="size-3.5 text-forest-500" /> Funding mix</div>
                    <div className="h-44">
                      <ResponsiveContainer width="100%" height="100%">
                        <PieChart>
                          <Pie data={pieData} dataKey="value" nameKey="name" innerRadius={44} outerRadius={68} paddingAngle={2} stroke="none">
                            {pieData.map((d) => <Cell key={d.name} fill={d.color} />)}
                          </Pie>
                          <Tooltip formatter={(v: number) => inr(v)} />
                        </PieChart>
                      </ResponsiveContainer>
                    </div>
                    <div className="mt-1 space-y-1">
                      {pieData.map((d) => (
                        <div key={d.name} className="flex items-center justify-between text-[13px]">
                          <span className="flex items-center gap-1.5 text-muted"><span className="size-2 rounded-full" style={{ background: d.color }} /> {d.name}</span>
                          <span className="font-bold text-ink">{inr(d.value)}</span>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="space-y-2">
                    <div className="mb-2 flex items-center gap-1.5 text-xs font-bold text-ink"><Landmark className="size-3.5 text-forest-500" /> Scheme routing</div>
                    <div className="rounded-xl border border-[#EAF1EC] p-3">
                      {result.scheme ? (
                        <>
                          <div className="flex items-center gap-1.5 text-sm font-bold text-forest-600"><CheckCircle2 className="size-4" /> {result.scheme}</div>
                          <div className="mt-2 grid grid-cols-2 gap-1.5 text-[13px]">
                            <div className="flex justify-between"><span className="text-muted">Interest</span><strong className="text-ink">{result.interest_rate}%</strong></div>
                            <div className="flex justify-between"><span className="text-muted">Tenure</span><strong className="text-ink">{result.tenure_years} yr</strong></div>
                            <div className="flex justify-between"><span className="text-muted">Moratorium</span><strong className="text-ink">{result.moratorium_months} mo</strong></div>
                            <div className="flex justify-between"><span className="text-muted">Margin</span><strong className="text-ink">{Math.round(contribution * 100)}%</strong></div>
                          </div>
                        </>
                      ) : (
                        <div className="flex items-center gap-1.5 text-sm font-bold text-[#C0392B]"><AlertTriangle className="size-4" /> Outside supported scheme limits</div>
                      )}
                    </div>
                    {result.warnings.length > 0 ? (
                      <div className="space-y-1.5">
                        {result.warnings.map((w) => (
                          <p key={w} className="flex items-start gap-1.5 rounded-lg bg-gold-soft/10 p-2 text-[13px] text-[#8A5A12]"><AlertTriangle className="mt-0.5 size-3.5 shrink-0" /> {w}</p>
                        ))}
                      </div>
                    ) : (
                      <p className="flex items-start gap-1.5 rounded-lg bg-forest-50 p-2 text-[13px] text-forest-700"><CheckCircle2 className="mt-0.5 size-3.5 shrink-0" /> Fully within the applicable scheme limits.</p>
                    )}
                  </div>
                </div>

                <div className="mt-5 flex flex-col gap-2 sm:flex-row">
                  <Link to="/dashboard/repayment" className="btn-primary flex-1 justify-center">Build repayment schedule <ArrowRight className="size-4" /></Link>
                  <Link to="/dashboard/feasibility" className="btn-secondary flex-1 justify-center">Add to feasibility report</Link>
                </div>
              </>
            ) : (
              <p className="mt-6 text-sm text-muted">Enter a margin amount to see the breakdown.</p>
            )}
          </div>

          <div className="flex items-start gap-2 rounded-xl border border-[#DCE6DF] bg-white p-3 text-[13px] text-muted">
            <Info className="mt-0.5 size-4 shrink-0 text-forest-500" />
            <span>Eligibility is a planning estimate capped by scheme maximums. It is not a loan sanction. Interest during the moratorium is not waived — see the repayment planner.</span>
          </div>
        </div>
      </div>
    </div>
  )
}

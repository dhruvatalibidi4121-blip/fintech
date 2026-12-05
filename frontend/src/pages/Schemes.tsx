import { useEffect, useMemo, useState } from "react"
import { Link } from "react-router-dom"
import { AlertTriangle, ArrowRight, CheckCircle2, Landmark, Percent, Wallet } from "lucide-react"
import { api } from "@/lib/api"
import type { Scheme } from "@/lib/types"
import { inr } from "@/lib/utils"
import { PageHeader } from "@/components/shared"

export default function Schemes() {
  const [schemes, setSchemes] = useState<Scheme[]>([])
  const [projectCost, setProjectCost] = useState(1000000)

  useEffect(() => {
    api.get<Scheme[]>("/catalog/schemes").then((r) => setSchemes(r.data)).catch(() => {})
  }, [])

  const routing = useMemo(() => {
    const micro = schemes.find((s) => s.code === "micro_finance")
    const term = schemes.find((s) => s.code === "term_loan")
    if (projectCost <= (micro?.max_project_cost ?? 140000)) return { scheme: micro, ok: true }
    if (projectCost <= (term?.max_project_cost ?? 5000000)) return { scheme: term, ok: true }
    return { scheme: null, ok: false }
  }, [schemes, projectCost])

  return (
    <div className="space-y-6">
      <PageHeader
        icon={Landmark}
        eyebrow="Government scheme intelligence"
        title="Government Scheme Explorer"
        description="Understand the Micro Finance and Term Loan schemes, their caps, interest rates and repayment terms before you apply."
        actions={<Link to="/dashboard/calculator" className="btn-primary"><Wallet className="size-4" /> Calculate eligibility</Link>}
      />

      <div className="grid gap-5 md:grid-cols-2">
        {schemes.map((s) => (
          <div key={s.id} className="card-surface relative overflow-hidden">
            <div className={`absolute inset-x-0 top-0 h-1 ${s.code === "micro_finance" ? "bg-emerald-brand" : "bg-forest-500"}`} />
            <div className="flex items-start justify-between">
              <div>
                <span className={`inline-flex rounded-full px-2 py-0.5 text-[13px] font-bold uppercase ${s.code === "micro_finance" ? "bg-forest-50 text-forest-600" : "bg-forest-50 text-forest-600"}`}>
                  {s.code === "micro_finance" ? "Micro enterprise" : "Growth enterprise"}
                </span>
                <h2 className="mt-2 font-display text-xl font-semibold text-heading">{s.name}</h2>
                <p className="mt-1 max-w-sm text-[13px] leading-relaxed text-muted">{s.description}</p>
              </div>
              <span className="grid size-11 place-items-center rounded-2xl bg-canvas text-forest-500">{s.code === "micro_finance" ? <Wallet className="size-5" /> : <Landmark className="size-5" />}</span>
            </div>
            <div className="mt-4 grid grid-cols-2 gap-2">
              {[
                { k: "Max project cost", v: inr(s.max_project_cost || 140000, true) },
                { k: "Max loan amount", v: inr(s.max_loan_amount, true) },
                { k: "Interest rate", v: `${s.interest_rate}% p.a.` },
                { k: "Tenure", v: `${s.tenure_years} years` },
                { k: "Moratorium", v: `${s.moratorium_months} months` },
                { k: "Beneficiary share", v: `${Math.round(s.beneficiary_contribution_pct * 100)}%` },
              ].map((x) => (
                <div key={x.k} className="rounded-xl bg-canvas p-2.5">
                  <p className="text-[12px] font-semibold uppercase text-muted">{x.k}</p>
                  <p className="mt-0.5 text-sm font-extrabold text-ink">{x.v}</p>
                </div>
              ))}
            </div>
            <div className="mt-3 flex items-center gap-1.5 text-[13px] text-muted"><Percent className="size-3.5 text-forest-500" /> Interest is not waived during the moratorium.</div>
          </div>
        ))}
      </div>

      <div className="grid gap-5 lg:grid-cols-[1fr_360px]">
        <div className="card-surface">
          <h2 className="font-display text-lg font-semibold text-heading">Which scheme applies to me?</h2>
          <p className="text-[13px] text-muted">Project cost up to ₹1.40 lakh routes to Micro Finance; above that, up to ₹50 lakh, routes to Term Loan.</p>
          <div className="mt-4">
            <label className="field-label">Total project cost (₹)</label>
            <input type="number" min={0} value={projectCost} onChange={(e) => setProjectCost(Number(e.target.value))} className="field-input text-lg font-bold" />
            <input type="range" min={20000} max={6000000} step={20000} value={projectCost} onChange={(e) => setProjectCost(Number(e.target.value))} className="mt-3 w-full accent-forest-500" />
          </div>
          <div className={`mt-4 rounded-xl border p-4 ${routing.ok ? "border-forest-200 bg-forest-50/60" : "border-red-100 bg-red-50"}`}>
            {routing.scheme ? (
              <>
                <div className="flex items-center gap-1.5 text-sm font-bold text-forest-700"><CheckCircle2 className="size-4" /> Eligible under {routing.scheme.name}</div>
                <div className="mt-2 grid grid-cols-2 gap-2 text-[13px] sm:grid-cols-4">
                  <div><span className="text-muted">Loan (90%)</span><p className="font-bold text-ink">{inr(Math.min(projectCost * 0.9, routing.scheme.max_loan_amount))}</p></div>
                  <div><span className="text-muted">Beneficiary (10%)</span><p className="font-bold text-ink">{inr(projectCost * 0.1)}</p></div>
                  <div><span className="text-muted">Interest</span><p className="font-bold text-ink">{routing.scheme.interest_rate}%</p></div>
                  <div><span className="text-muted">Tenure</span><p className="font-bold text-ink">{routing.scheme.tenure_years} yr</p></div>
                </div>
                {projectCost * 0.9 > routing.scheme.max_loan_amount && (
                  <p className="mt-2 flex items-start gap-1.5 text-[13px] text-[#8A5A12]"><AlertTriangle className="mt-0.5 size-3.5 shrink-0" /> Loan exceeds the scheme cap of {inr(routing.scheme.max_loan_amount)} — the excess is not approved eligibility.</p>
                )}
              </>
            ) : (
              <div className="flex items-center gap-1.5 text-sm font-bold text-[#C0392B]"><AlertTriangle className="size-4" /> Project cost exceeds the supported ₹50,00,000 limit.</div>
            )}
          </div>
        </div>

        <div className="card-surface">
          <h2 className="font-display text-lg font-semibold text-heading">Comparison</h2>
          <div className="mt-3 overflow-hidden rounded-xl border border-[#EAF1EC]">
            <table className="w-full text-left text-[13px]">
              <thead className="bg-canvas text-muted">
                <tr><th className="px-3 py-2 font-semibold">Feature</th><th className="px-3 py-2 font-semibold">Micro</th><th className="px-3 py-2 font-semibold">Term</th></tr>
              </thead>
              <tbody className="text-ink">
                <tr className="border-t border-[#EAF1EC]"><td className="px-3 py-2 text-muted">Max project</td><td className="px-3 py-2 font-semibold">₹1.4L</td><td className="px-3 py-2 font-semibold">₹50L</td></tr>
                <tr className="border-t border-[#EAF1EC]"><td className="px-3 py-2 text-muted">Max loan</td><td className="px-3 py-2 font-semibold">₹1.25L</td><td className="px-3 py-2 font-semibold">₹45L</td></tr>
                <tr className="border-t border-[#EAF1EC]"><td className="px-3 py-2 text-muted">Interest</td><td className="px-3 py-2 font-semibold">6.5%</td><td className="px-3 py-2 font-semibold">8%</td></tr>
                <tr className="border-t border-[#EAF1EC]"><td className="px-3 py-2 text-muted">Tenure</td><td className="px-3 py-2 font-semibold">3 yr</td><td className="px-3 py-2 font-semibold">7 yr</td></tr>
                <tr className="border-t border-[#EAF1EC]"><td className="px-3 py-2 text-muted">Moratorium</td><td className="px-3 py-2 font-semibold">3 mo</td><td className="px-3 py-2 font-semibold">6 mo</td></tr>
              </tbody>
            </table>
          </div>
          <Link to="/dashboard/repayment" className="btn-secondary mt-3 w-full justify-center">Open repayment planner <ArrowRight className="size-4" /></Link>
        </div>
      </div>

      <div className="flex items-start gap-2 rounded-xl border border-gold-soft/30 bg-gold-soft/10 p-3 text-[13px] text-[#8A5A12]">
        <AlertTriangle className="mt-0.5 size-4 shrink-0" />
        <span>Scheme terms are configurable by administrators and shown for planning. Always confirm current terms with the implementing institution. AI output is not an official loan approval.</span>
      </div>
    </div>
  )
}

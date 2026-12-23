import { useEffect, useMemo, useRef, useState } from 'react'
import { api, fmt, type BankOverrides, type BankWhatIf } from './api'
import { PriceChart } from './charts'
import { Download } from './icons'
import { Rating, Signed, Slider } from './ui'

type Bank = {
  id: string; name: string; ticker: string; hist_years: number[]; years: number[]
  history: Record<string, (number | null)[]>; forecast: Record<string, number[]>
  drivers: Record<string, number[]>; driver_notes: Record<string, string>; valuation_notes: Record<string, string>
  valuation: { value_per_share: number; value_per_share_fye: number; price: number; upside: number; rating: string; ke: number
    terminal_growth: number; long_run_roe: number; beta: number; risk_free_rate: number; bv0: number; pv_ri: number; pv_terminal_premium: number
    bank_equity_value: number; subsidiaries_value: number; holdco_discount: number; equity_value: number
    subsidiaries: { name: string; stake: number; value: number; basis: string; attributable: number; after_discount: number }[]
    pb_at_price: number; justified_pb: number; implied_long_run_roe: number | null; warnings: string[] }
  sensitivity: { ke: number[]; roe_lr: number[]; grid: number[][] }
  market: { prices?: { date: string; close: number; index: number | null }[] }
  files?: Record<string, string | null>
  peers?: { subject: string; basis: string; rows: { ticker: string; name: string; mcap: number; pb: number; pe: number; roe: number; gnpa: number; beta: number; ke_capm: number; ke_implied: number }[]
    median: Record<string, number>; implied: { pb: { mid: number }; pe: { mid: number } } } | null
}

const NOTE_LABEL: Record<string, string> = { advances_growth: 'Advances growth', deposits_growth: 'Deposits growth', nim: 'Net interest margin',
  other_income_to_assets: 'Other income / assets', cost_to_income: 'Cost-to-income', credit_cost: 'Credit cost', tax_rate: 'Tax rate', payout: 'Payout' }

function BankWhatIfPanel({ b }: { b: Bank }) {
  const v = b.valuation
  const defaults: BankOverrides = useMemo(() => ({ ke_delta: 0, long_run_roe: v.long_run_roe, terminal_growth: v.terminal_growth, growth_delta: 0, nim_delta: 0, credit_cost_delta: 0 }), [v])
  const [o, setO] = useState<BankOverrides>(defaults)
  const [res, setRes] = useState<BankWhatIf | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const ctl = useRef<AbortController | null>(null)
  const changed = JSON.stringify(o) !== JSON.stringify(defaults)
  useEffect(() => { setO(defaults); setRes(null) }, [defaults])
  useEffect(() => {
    const t = setTimeout(() => {
      ctl.current?.abort()
      const a = new AbortController(); ctl.current = a
      setBusy(true); setErr(null)
      api.revalueBank(b.id, o, a.signal).then(setRes)
        .catch((e: Error) => { if (e.name !== 'AbortError') { setErr(e.message); setRes(null) } })
        .finally(() => { if (ctl.current === a) setBusy(false) })
    }, 250)
    return () => clearTimeout(t)
  }, [o, b.id])
  const set = (k: keyof BankOverrides) => (x: number) => setO({ ...o, [k]: x })
  const lastFy = b.years[b.years.length - 1] % 100
  return (
    <div className="whatif">
      <div>
        <Slider id="ke" label="Cost of equity" value={o.ke_delta} min={-0.04} max={0.04} step={0.0025}
          show={(x) => fmt.pct(v.ke + x, 2)} help={`Model ${fmt.pct(v.ke, 2)}. This matters most.`} onChange={set('ke_delta')} />
        <Slider id="roe" label="Long-run return on equity" value={o.long_run_roe} min={0.10} max={0.24} step={0.005}
          show={(x) => fmt.pct(x, 1)} help={`Model ${fmt.pct(v.long_run_roe, 1)}; the price implies ${fmt.pct(v.implied_long_run_roe, 1)}`} onChange={set('long_run_roe')} />
        <Slider id="tg" label="Terminal growth" value={o.terminal_growth} min={0.02} max={0.07} step={0.0025}
          show={(x) => fmt.pct(x, 2)} help={`Model ${fmt.pct(v.terminal_growth, 1)}; riskless rate ${fmt.pct(v.risk_free_rate, 2)}`} onChange={set('terminal_growth')} />
        <Slider id="gr" label="Loan and deposit growth, every forecast year" value={o.growth_delta} min={-0.05} max={0.05} step={0.005}
          show={(x) => fmt.pp(x)} help="Added to both, so the funding mix stays close to the model" onChange={set('growth_delta')} />
        <Slider id="nim" label="Net interest margin, every forecast year" value={o.nim_delta} min={-0.005} max={0.005} step={0.0005}
          show={(x) => fmt.pp(x, 2)} help={`Model ${fmt.pct(b.drivers.nim[0], 2)} rising to ${fmt.pct(b.drivers.nim[b.drivers.nim.length - 1], 2)}`} onChange={set('nim_delta')} />
        <Slider id="cc" label="Credit cost, every forecast year" value={o.credit_cost_delta} min={-0.003} max={0.01} step={0.0005}
          show={(x) => fmt.pp(x, 2)} help={`Model ${fmt.pct(b.drivers.credit_cost[0], 2)} of average advances`} onChange={set('credit_cost_delta')} />
        <button className="btn" onClick={() => setO(defaults)} disabled={!changed}>Reset to model</button>
      </div>
      <div className="result" aria-live="polite">
        <div className="stat"><span className="label">What-if value per share</span><span className="big">{err ? '–' : fmt.inr(res?.value_per_share ?? v.value_per_share)}</span></div>
        {!err && <>
          <div className="row"><span>vs price {fmt.inr(v.price, 2)}</span><Signed x={res?.upside ?? v.upside}>{fmt.pct(res?.upside ?? v.upside)}</Signed></div>
          <div className="row"><span>vs model {fmt.inr(v.value_per_share)}</span><span>{fmt.pct((res?.value_per_share ?? v.value_per_share) / v.value_per_share - 1)}</span></div>
          <div className="row"><span>Rating</span><Rating r={res?.rating ?? v.rating} /></div>
          <div className="row"><span>Justified P/B</span><span>{(res?.justified_pb ?? v.justified_pb).toFixed(2)}x</span></div>
          <div className="row"><span>FY{lastFy} ROE</span><span>{fmt.pct(res?.roe_last ?? b.forecast.roe[b.forecast.roe.length - 1])}</span></div>
        </>}
        <div className="busy">{busy ? 'Recalculating…' : err ? '' : 'Same engine as the Excel model'}</div>
        {res?.warnings.map((w) => <div key={w} className="src">{w}</div>)}
        {err && <div className="error" role="alert">{err}</div>}
      </div>
    </div>
  )
}

export function BankView({ id }: { id: string }) {
  const [b, setB] = useState<Bank | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => { fetch(`/api/companies/${id}`).then((r) => (r.ok ? r.json() : Promise.reject(new Error(r.statusText)))).then(setB).catch((e: Error) => setErr(e.message)) }, [id])
  if (err) return <div className="error" role="alert">{err}</div>
  if (!b) return <div className="skeleton" style={{ height: 480 }} />
  const v = b.valuation
  const rows: [string, string, 'pct' | 'num', number?][] = [
    ['Net interest income', 'nii', 'num'], ['Other income (core)', 'other_income', 'num'], ['Operating expenses', 'opex', 'num'],
    ['Credit provisions', 'credit_provisions', 'num'], ['Net profit', 'pat', 'num'], ['Net interest margin', 'nim', 'pct', 2],
    ['ROE', 'roe', 'pct'], ['ROA', 'roa', 'pct', 2], ['Credit-deposit ratio', 'cd_ratio', 'pct'], ['Equity / assets', 'equity_to_assets', 'pct'],
  ]
  const histKey: Record<string, string> = { other_income: 'core_other_income' }
  const H = b.hist_years.length
  return (
    <>
      <div className="header">
        <div><div className="kicker">Bank · residual-income engine · NSE: {b.ticker}</div><h1>{b.name}</h1>
          <div className="subtitle">Standalone bank valued on book value plus returns above the cost of equity; listed subsidiaries at market value.</div></div>
        <div className="price-block">
          <div className="stat"><span className="label">Price</span><span className="value">{fmt.inr(v.price, 2)}</span></div>
          <div className="stat"><span className="label">Fair value</span><span className="value">{fmt.inr(v.value_per_share)}</span></div>
          <div className="stat"><span className="label">Upside</span><span className={`value ${v.upside < 0 ? 'neg' : 'pos'}`}>{fmt.pct(v.upside)}</span></div>
          <Rating r={v.rating} />
        </div>
      </div>
      <div className="downloads" style={{ marginBottom: 16 }}>
        {[['model', 'Excel model'], ['report', 'Research report (PDF)'], ['onepager', 'One-pager (PDF)']].map(([k, lab]) => (
          <a key={k} className="btn" href={b.files?.[k] ?? undefined} aria-disabled={!b.files?.[k]} download><Download />{lab}</a>
        ))}
      </div>
      <div className="kpis">
        <div className="kpi"><div className="label">Cost of equity</div><div className="value">{fmt.pct(v.ke, 2)}</div><div className="hint">beta {v.beta.toFixed(2)}</div></div>
        <div className="kpi"><div className="label">Long-run ROE / growth</div><div className="value">{fmt.pct(v.long_run_roe, 0)}</div><div className="hint">g {fmt.pct(v.terminal_growth, 1)}</div></div>
        <div className="kpi"><div className="label">Bank P/B at today's price</div><div className="value">{v.pb_at_price.toFixed(2)}x</div><div className="hint">justified {v.justified_pb.toFixed(2)}x</div></div>
        <div className="kpi"><div className="label">Price implies long-run ROE of</div><div className="value">{fmt.pct(v.implied_long_run_roe, 1)}</div><div className="hint">FY26 ROE {fmt.pct(b.history.roe[H - 1], 1)}</div></div>
        <div className="kpi"><div className="label">Subsidiaries (listed less {fmt.pct(v.holdco_discount, 0)})</div><div className="value">₹{fmt.num(v.subsidiaries_value)} cr</div><div className="hint">{fmt.inr(v.subsidiaries_value / (v.equity_value / v.value_per_share_fye))} per share</div></div>
      </div>
      <div className="grid">
        <section className="card span-12" aria-labelledby="bwi"><div className="card-head"><h2 id="bwi">What-if valuation</h2><span className="meta">Nothing is saved</span></div>
          <BankWhatIfPanel b={b} />
        </section>
        <section className="card span-5" aria-labelledby="bv"><div className="card-head"><h2 id="bv">From book value to value per share</h2><span className="meta">₹ crore</span></div>
          <table className="build"><tbody>
            <tr><td>Book value, March 2026 (excl. subsidiaries at cost)</td><td>{fmt.num(v.bv0)}</td></tr>
            <tr><td>PV of residual income, FY27–FY31</td><td>{fmt.num(v.pv_ri)}</td></tr>
            <tr><td>PV of terminal premium (justified P/B {v.justified_pb.toFixed(2)}x)</td><td>{fmt.num(v.pv_terminal_premium)}</td></tr>
            <tr className="b"><td>Standalone bank equity value</td><td>{fmt.num(v.bank_equity_value)}</td></tr>
            <tr><td>Subsidiaries, attributable, less holdco discount</td><td>{fmt.num(v.subsidiaries_value)}</td></tr>
            <tr className="b"><td>Equity value</td><td>{fmt.num(v.equity_value)}</td></tr>
            <tr><td>Per share at 31 Mar 2026</td><td>{fmt.inr(v.value_per_share_fye)}</td></tr>
            <tr className="b"><td>Per share today (rolled forward, less dividend)</td><td>{fmt.inr(v.value_per_share)}</td></tr>
          </tbody></table>
          {v.warnings.map((w) => <div key={w} className="error">{w}</div>)}
        </section>
        <section className="card span-7" aria-labelledby="subs"><div className="card-head"><h2 id="subs">Subsidiaries (sum of the parts)</h2><span className="meta">₹ crore</span></div>
          <div className="table-wrap"><table>
            <thead><tr><th scope="col">Company</th><th scope="col">Stake</th><th scope="col">Value (100%)</th><th scope="col">Attributable</th><th scope="col" className="l">Basis</th></tr></thead>
            <tbody>{v.subsidiaries.map((s) => (<tr key={s.name}><td>{s.name}</td><td>{fmt.pct(s.stake, 1)}</td><td>{fmt.num(s.value)}</td><td>{fmt.num(s.attributable)}</td><td className="l" style={{ fontSize: 12, color: '#475569' }}>{s.basis}</td></tr>))}</tbody>
          </table></div>
        </section>
        <section className="card span-12" aria-labelledby="bfs"><div className="card-head"><h2 id="bfs">Bank financials</h2><span className="meta">Post-merger years only; shaded = forecast</span></div>
          <div className="table-wrap"><table>
            <thead><tr><th scope="col">₹ crore</th>{b.hist_years.map((y) => <th key={y}>FY{y % 100}A</th>)}{b.years.map((y) => <th key={y} className="f">FY{y % 100}E</th>)}</tr></thead>
            <tbody>{rows.map(([lab, k, kind, d]) => {
              const hv = b.history[histKey[k] ?? k] ?? []
              const f = (x: number | null) => (kind === 'pct' ? fmt.pct(x, d ?? 1) : fmt.num(x))
              return <tr key={k}><td>{lab}</td>{b.hist_years.map((_, i) => <td key={i}>{f(hv[i] ?? null)}</td>)}{b.forecast[k].map((x, i) => <td key={i} className="f">{f(x)}</td>)}</tr>
            })}</tbody>
          </table></div>
        </section>
        <section className="card span-6" aria-labelledby="bs"><div className="card-head"><h2 id="bs">Sensitivity: cost of equity × long-run ROE</h2></div>
          <div className="table-wrap"><table className="heat">
            <thead><tr><th scope="col">ROE \ Ke</th>{b.sensitivity.ke.map((k) => <th key={k}>{fmt.pct(k, 1)}</th>)}</tr></thead>
            <tbody>{b.sensitivity.grid.map((row, ri) => (<tr key={ri}><th scope="row" style={{ textAlign: 'left' }}>{fmt.pct(b.sensitivity.roe_lr[ri], 1)}</th>
              {row.map((x, ci) => { const up = x / v.price - 1; const a = Math.min(Math.abs(up), 1) * 0.35
                return <td key={ci} className={ri === 2 && ci === 2 ? 'base' : ''} style={{ background: up < 0 ? `rgba(185,28,28,${a})` : `rgba(21,128,61,${a})` }}>{fmt.num(x)}</td> })}</tr>))}</tbody>
          </table></div>
          <div className="src">Value per share (₹); shading by distance from the price; outlined = base case.</div>
        </section>
        <section className="card span-6" aria-labelledby="bp"><div className="card-head"><h2 id="bp">Share price, 12 months</h2><span className="meta">rebased to 100</span></div>
          {b.market.prices ? <PriceChart prices={b.market.prices} name={b.ticker} /> : <div className="empty">No price history</div>}</section>
        {b.peers && <section className="card span-12" aria-labelledby="bpeer"><div className="card-head"><h2 id="bpeer">Peer banks and cost-of-equity cross-check</h2><span className="meta">Consolidated FY26</span></div>
          <div className="table-wrap"><table>
            <thead><tr><th scope="col">Bank</th><th>Market cap (₹ cr)</th><th>P/B</th><th>P/E</th><th>ROE</th><th>Gross NPA</th><th>Beta</th><th>CAPM Ke</th><th>Ke implied by P/B</th></tr></thead>
            <tbody>{b.peers.rows.map((r) => (<tr key={r.ticker} style={r.ticker === b.peers!.subject ? { fontWeight: 600 } : undefined}>
              <td>{r.name}</td><td>{fmt.num(r.mcap)}</td><td>{r.pb.toFixed(2)}x</td><td>{r.pe.toFixed(1)}x</td><td>{fmt.pct(r.roe, 1)}</td><td>{fmt.pct(r.gnpa, 2)}</td>
              <td>{r.beta.toFixed(2)}</td><td>{fmt.pct(r.ke_capm, 1)}</td><td>{fmt.pct(r.ke_implied, 1)}</td></tr>))}
              <tr style={{ fontWeight: 600 }}><td>Peer median</td><td></td><td>{b.peers.median.pb.toFixed(2)}x</td><td>{b.peers.median.pe.toFixed(1)}x</td><td>{fmt.pct(b.peers.median.roe, 1)}</td><td></td>
              <td>{b.peers.median.beta.toFixed(2)}</td><td>{fmt.pct(b.peers.median.ke_capm, 1)}</td><td>{fmt.pct(b.peers.median.ke_implied, 1)}</td></tr></tbody>
          </table></div>
          <div className="src">At peer-median multiples: {fmt.inr(b.peers.implied.pb.mid)} (P/B) or {fmt.inr(b.peers.implied.pe.mid)} (P/E) a share, against fair value {fmt.inr(v.value_per_share)} and price {fmt.inr(v.price, 2)}. Ke implied by P/B = g + (ROE − g) / (P/B). {b.peers.basis}</div>
        </section>}
        <section className="card span-12" aria-labelledby="ba"><div className="card-head"><h2 id="ba">Assumptions and their basis</h2></div>
          <div className="table-wrap"><table><tbody>{Object.entries(b.driver_notes).map(([k, t]) => (
            <tr key={k}><td>{NOTE_LABEL[k] ?? k}</td><td className="l">{b.drivers[k].map((x) => fmt.pct(x, k === 'nim' || k === 'credit_cost' || k === 'other_income_to_assets' ? 2 : 1)).join(' · ')}</td><td className="l" style={{ color: '#475569' }}>{t}</td></tr>))}
          </tbody></table></div>
        </section>
      </div>
    </>
  )
}

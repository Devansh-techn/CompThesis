import { useEffect, useMemo, useRef, useState } from 'react'
import { api, fmt, type Company, type Flags, type Overrides, type Valuation } from './api'
import { MarginChart, PriceChart, RevenueChart, ValueBars } from './charts'
import { Check, Cross, Download } from './icons'
import { Rating, Signed, Slider } from './ui'

function WhatIf({ c, onMargin }: { c: Company; onMargin: (m?: number[]) => void }) {
  const v = c.valuation
  const defaults: Overrides = useMemo(() => ({ growth_delta: 0, cogs_delta: 0, wacc_delta: 0, terminal_growth: v.terminal_growth,
    ronic: v.ronic ?? 0.2, fade_years: 10 }), [v])
  const [o, setO] = useState<Overrides>(defaults)
  const [res, setRes] = useState<Valuation | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const ctl = useRef<AbortController | null>(null)
  useEffect(() => { setO(defaults); setRes(null); onMargin(undefined) }, [defaults, onMargin])
  useEffect(() => {
    const t = setTimeout(() => {
      ctl.current?.abort()
      const a = new AbortController(); ctl.current = a
      setBusy(true); setErr(null)
      api.revalue(c.id, o, a.signal)
        .then((r) => { setRes(r.valuation); onMargin(r.ebitda_margin) })
        .catch((e: Error) => { if (e.name !== 'AbortError') setErr(e.message) })
        .finally(() => setBusy(false))
    }, 250)
    return () => clearTimeout(t)
  }, [o, c.id, onMargin])
  const set = (k: keyof Overrides) => (x: number) => setO({ ...o, [k]: x })
  const changed = JSON.stringify(o) !== JSON.stringify(defaults)
  const val = res ?? v
  return (
    <div className="whatif">
      <div>
        <Slider id="g" label="Revenue growth, every forecast year" value={o.growth_delta} min={-0.08} max={0.08} step={0.005}
          show={(x) => fmt.pp(x)} help="Added to each year of the segment-built growth path" onChange={set('growth_delta')} />
        <Slider id="cogs" label="COGS, % of revenue" value={o.cogs_delta} min={-0.04} max={0.04} step={0.0025}
          show={(x) => fmt.pp(x, 2)} help="Positive = lower gross margin" onChange={set('cogs_delta')} />
        <Slider id="wacc" label="WACC" value={o.wacc_delta} min={-0.04} max={0.04} step={0.0025}
          show={(x) => `${fmt.pct(v.wacc + x, 2)}`} help={`Model ${fmt.pct(v.wacc, 2)}; price implies ${fmt.pct(c.implied.wacc, 1)}`} onChange={set('wacc_delta')} />
        <Slider id="tg" label="Terminal growth" value={o.terminal_growth} min={0.02} max={0.08} step={0.0025}
          show={(x) => fmt.pct(x, 2)} help={`Model ${fmt.pct(v.terminal_growth, 1)}; riskless rate ${fmt.pct(v.risk_free_rate, 2)}`} onChange={set('terminal_growth')} />
        <Slider id="ronic" label="Terminal return on new capital" value={o.ronic} min={0.1} max={0.8} step={0.05}
          show={(x) => fmt.pct(x, 0)} help="Sets how much reinvestment terminal growth needs" onChange={set('ronic')} />
        <Slider id="fade" label="Fade years" value={o.fade_years} min={0} max={15} step={1}
          show={(x) => `${x}`} help="Years over which growth and returns fade to terminal levels" onChange={set('fade_years')} />
        <button className="btn" onClick={() => setO(defaults)} disabled={!changed}>Reset to model</button>
      </div>
      <div className="result" aria-live="polite">
        <div className="stat"><span className="label">What-if value per share</span><span className="big">{fmt.inr(val.value_per_share)}</span></div>
        <div className="row"><span>vs price {fmt.inr(v.price, 2)}</span><Signed x={val.upside}>{fmt.pct(val.upside)}</Signed></div>
        <div className="row"><span>vs model {fmt.inr(v.value_per_share)}</span><span>{fmt.pct(val.value_per_share / v.value_per_share - 1)}</span></div>
        <div className="row"><span>Rating</span><Rating r={val.rating} /></div>
        <div className="row"><span>WACC / g</span><span>{fmt.pct(val.wacc, 2)} / {fmt.pct(val.terminal_growth, 2)}</span></div>
        <div className="row"><span>Beyond FY31</span><span>{fmt.pct(val.beyond_forecast_share, 0)} of EV</span></div>
        <div className="busy">{busy ? 'Recalculating…' : err ? '' : 'Same engine as the Excel model'}</div>
        {err && <div className="error" role="alert">{err}</div>}
      </div>
    </div>
  )
}

const ROWS: [string, string, 'num' | 'pct', boolean?][] = [
  ['Revenue', 'revenue', 'num', true], ['EBITDA', 'ebitda', 'num', true], ['EBITDA margin', 'ebitda_margin', 'pct'],
  ['EBIT', 'ebit', 'num'], ["Owners' net income", 'net_income_owners', 'num', true], ['EPS (₹)', 'eps', 'num'],
  ['Cash flow from operations', 'cfo', 'num', true], ['Capex', 'capex', 'num'], ['Free cash flow', 'fcf', 'num', true],
  ['Cash + treasury investments', 'cash_inv', 'num'], ['Total debt (incl. leases)', 'total_debt', 'num'], ['Total equity', 'equity', 'num'],
  ['Gross margin', 'gross_margin', 'pct'], ['ROE', 'roe', 'pct'], ['ROCE', 'roce', 'pct'],
  ['Receivable days', 'receivable_days', 'num'], ['Inventory days', 'inventory_days', 'num'], ['Payable days', 'payable_days', 'num'],
]

function Statements({ c }: { c: Company }) {
  const series = (k: string): (number | null)[] => {
    if (k === 'cash_inv') return c.financials.cash.map((x, i) => x + c.financials.investments[i])
    if (k === 'ebitda_margin') return c.ratios.ebitda_margin
    return c.financials[k] ?? c.ratios[k] ?? []
  }
  return (
    <div className="table-wrap">
      <table>
        <caption className="sr-only" style={{ position: 'absolute', left: -9999 }}>Financial summary, actual and forecast</caption>
        <thead><tr><th scope="col">₹ crore</th>{c.years.map((y, i) => <th scope="col" key={y} className={i >= c.n_hist ? 'f' : ''}>FY{y % 100}{i < c.n_hist ? 'A' : 'E'}</th>)}</tr></thead>
        <tbody>
          {ROWS.map(([lab, k, kind, bold]) => {
            const s = series(k)
            const d = k === 'eps' ? 1 : 0
            return (
              <tr key={k} className={bold ? 'b' : ''}>
                <th scope="row" style={{ fontWeight: bold ? 600 : 400, textAlign: 'left' }}>{lab}</th>
                {s.map((v, i) => <td key={i} className={i >= c.n_hist ? 'f' : ''}>{kind === 'pct' ? fmt.pct(v) : fmt.num(v, d)}</td>)}
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

function Sensitivity({ c }: { c: Company }) {
  const { waccs, gs, grid } = c.sensitivity
  const price = c.valuation.price
  return (
    <div className="table-wrap">
      <table className="heat">
        <thead><tr><th scope="col">g \ WACC</th>{waccs.map((w) => <th scope="col" key={w}>{fmt.pct(w, 1)}</th>)}</tr></thead>
        <tbody>
          {grid.map((row, ri) => (
            <tr key={ri}><th scope="row" style={{ textAlign: 'left' }}>{fmt.pct(gs[ri], 1)}</th>
              {row.map((v, ci) => {
                const up = v == null ? 0 : v / price - 1
                // sequential shading by distance from the price (one hue), value always printed
                const a = Math.min(Math.abs(up), 1) * 0.35
                return <td key={ci} className={ri === 2 && ci === 2 ? 'base' : ''}
                  style={{ background: up < 0 ? `rgba(185,28,28,${a})` : `rgba(21,128,61,${a})` }}>{v == null ? 'n/a' : fmt.num(v)}</td>
              })}</tr>
          ))}
        </tbody>
      </table>
      <div className="src">Value per share (₹). Shading: distance below (red) or above (green) the market price. Outlined cell = model base case.</div>
    </div>
  )
}

function Checks({ c }: { c: Company }) {
  const items = [
    { ok: c.checks.tieout_failures.length === 0, label: 'Historical figures tie out to every reported total',
      detail: c.checks.tieout_failures.join('; ') || `${c.n_hist} years from the audited filings` },
    { ok: !c.checks.validation.some((x) => x.startsWith('ERROR')), label: 'Balance sheet balances and cash reconciles every year',
      detail: c.checks.validation.join('; ') || 'no issues' },
    { ok: c.valuation.terminal_growth < c.valuation.risk_free_rate, label: 'Terminal growth below the riskless rate',
      detail: `${fmt.pct(c.valuation.terminal_growth, 1)} vs ${fmt.pct(c.valuation.risk_free_rate, 2)}` },
    { ok: c.valuation.beyond_forecast_share <= 0.75, label: 'Value beyond the explicit forecast ≤ 75% of EV',
      detail: `${fmt.pct(c.valuation.beyond_forecast_share, 0)} (warning, not an error: long-lived franchise)` },
  ]
  return (
    <ul className="checks">
      {items.map((x) => (
        <li key={x.label} className={x.ok ? 'ok' : 'fail'}>{x.ok ? <Check /> : <Cross />}
          <div><div>{x.label}<span style={{ position: 'absolute', left: -9999 }}>{x.ok ? ' passed' : ' flagged'}</span></div><div className="detail">{x.detail}</div></div>
        </li>
      ))}
    </ul>
  )
}

function FlagsCard({ id }: { id: string }) {
  const [f, setF] = useState<Flags | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => { setF(null); api.flags(id).then(setF).catch((e: Error) => setErr(e.message)) }, [id])
  const askAI = () => { setBusy(true); api.flags(id, true).then(setF).catch((e: Error) => setErr(e.message)).finally(() => setBusy(false)) }
  if (err) return <div className="error" role="alert">{err}</div>
  if (!f) return <div className="skeleton" style={{ height: 160 }} />
  return (
    <>
      <p style={{ marginBottom: 6 }}>{f.commentary.text}</p>
      <div className="src" style={{ marginTop: 0, marginBottom: 10 }}>
        {f.commentary.source === 'rules' ? 'Rule-based summary.' : `Worded by local model ${f.commentary.source.replace('ollama:', '')}; every figure checked against the findings.`}
        {f.commentary.note ? ` ${f.commentary.note}` : ''}{' '}
        <button className="btn" style={{ minHeight: 30, padding: '2px 10px', marginLeft: 6 }} onClick={askAI} disabled={busy}>
          {busy ? 'Asking local model…' : 'Word with local AI (Ollama)'}</button>
      </div>
      <div className="table-wrap" style={{ maxHeight: 300, overflowY: 'auto' }}>
        <table>
          <thead><tr><th scope="col">Year</th><th scope="col" className="l">Area</th><th scope="col" className="l">Finding</th></tr></thead>
          <tbody>{f.flags.map((x, i) => (
            <tr key={i}><td>FY{x.year % 100}</td><td className="l">{x.area}{x.severity === 'notable' ? <strong> · notable</strong> : ''}</td><td className="l">{x.text}</td></tr>))}
          </tbody>
        </table>
      </div>
    </>
  )
}

export function CompanyView({ id }: { id: string }) {
  const [c, setC] = useState<Company | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [margin, setMargin] = useState<number[] | undefined>()
  useEffect(() => { setC(null); setErr(null); api.company(id).then(setC).catch((e: Error) => setErr(e.message)) }, [id])
  if (err) return <div className="error" role="alert">Could not load the company: {err}</div>
  if (!c) return <div className="skeleton" style={{ height: 480 }} aria-busy="true" aria-label="Loading" />
  const v = c.valuation
  const H = c.n_hist
  const m = c.market.meta
  const valueRows = [
    ...c.scenarios.map((s) => ({ name: `DCF ${s.name.toLowerCase()}`, v: s.value_per_share })),
    { name: 'Weighted', v: c.weighted },
  ]
  return (
    <>
      <div className="header">
        <div>
          <div className="kicker">{c.content.sector ?? 'Equity research'} · NSE: {c.ticker}</div>
          <h1>{c.name}</h1>
          {c.content.subtitle && <div className="subtitle">{c.content.subtitle}</div>}
        </div>
        <div className="price-block">
          <div className="stat"><span className="label">Price</span><span className="value">{fmt.inr(v.price, 2)}</span></div>
          <div className="stat"><span className="label">Fair value (DCF)</span><span className="value">{fmt.inr(v.value_per_share)}</span></div>
          <div className="stat"><span className="label">Upside</span><span className="value"><Signed x={v.upside}>{fmt.pct(v.upside)}</Signed></span></div>
          <Rating r={v.rating} />
        </div>
      </div>
      <div className="downloads" style={{ marginBottom: 16 }}>
        {[['model', 'Excel model'], ['report', 'Research report (PDF)'], ['onepager', 'One-pager (PDF)']].map(([k, lab]) => (
          <a key={k} className="btn" href={c.files[k] ?? undefined} aria-disabled={!c.files[k]} download><Download />{lab}</a>
        ))}
      </div>

      <div className="kpis">
        <div className="kpi"><div className="label">WACC / cost of equity</div><div className="value">{fmt.pct(v.wacc, 2)}</div><div className="hint">Ke {fmt.pct(v.ke, 2)} · beta {v.beta.toFixed(2)}</div></div>
        <div className="kpi"><div className="label">Terminal growth</div><div className="value">{fmt.pct(v.terminal_growth, 1)}</div><div className="hint">RONIC {fmt.pct(v.ronic, 0)}</div></div>
        <div className="kpi"><div className="label">Enterprise value</div><div className="value">₹{fmt.num(v.enterprise_value)} cr</div><div className="hint">{fmt.pct(v.beyond_forecast_share, 0)} beyond FY31</div></div>
        <div className="kpi"><div className="label">Scenario-weighted</div><div className="value">{fmt.inr(c.weighted)}</div><div className="hint">{c.scenarios.map((s) => `${s.name} ${fmt.pct(s.probability, 0)}`).join(' · ')}</div></div>
        <div className="kpi"><div className="label">Price implies WACC of</div><div className="value">{fmt.pct(c.implied.wacc, 1)}</div><div className="hint">or g {fmt.pct(c.implied.terminal_growth, 1)}</div></div>
        <div className="kpi"><div className="label">…or revenue CAGR, 10 yrs</div><div className="value">{fmt.pct(c.implied.revenue_cagr_10y, 0)}</div><div className="hint">at FY31 margins</div></div>
      </div>

      <div className="grid">
        <section className="card span-7" aria-labelledby="wi">
          <div className="card-head"><h2 id="wi">What-if valuation</h2><span className="meta">Moves recalculate on the server; nothing is saved</span></div>
          <WhatIf c={c} onMargin={setMargin} />
        </section>
        <section className="card span-5" aria-labelledby="vr">
          <div className="card-head"><h2 id="vr">Value per share vs price</h2><span className="meta">₹ per share</span></div>
          <ValueBars rows={valueRows} price={v.price} />
          {m?.fifty_two_week_low && <div className="src">52-week range {fmt.inr(m.fifty_two_week_low)} – {fmt.inr(m.fifty_two_week_high)}.</div>}
          <table style={{ marginTop: 12 }}>
            <thead><tr><th scope="col">Scenario</th><th scope="col">Weight</th><th scope="col">Changes vs base</th><th scope="col">Value</th><th scope="col">vs price</th></tr></thead>
            <tbody>{c.scenarios.map((s) => (
              <tr key={s.name}><td>{s.name}</td><td>{fmt.pct(s.probability, 0)}</td>
                <td className="l" style={{ fontSize: 12, color: '#475569' }}>{[['growth', s.growth_delta], ['COGS', s.cogs_delta], ['WACC', s.wacc_delta], ['g', s.tg_delta]]
                  .filter(([, x]) => Math.abs(x as number) > 1e-9).map(([k, x]) => `${k} ${fmt.pp(x as number)}`).join(', ') || 'model drivers'}</td>
                <td>{fmt.inr(s.value_per_share)}</td><td className={s.upside < 0 ? 'neg' : 'pos'}>{fmt.pct(s.upside, 0)}</td></tr>))}
            </tbody>
          </table>
        </section>

        <section className="card span-4" aria-labelledby="rev"><div className="card-head"><h2 id="rev">Revenue</h2><span className="meta">₹ crore</span></div>
          <RevenueChart years={c.years} values={c.financials.revenue} nHist={H} /></section>
        <section className="card span-4" aria-labelledby="mg"><div className="card-head"><h2 id="mg">EBITDA margin</h2><span className="meta">excl. other income</span></div>
          <MarginChart years={c.years} base={c.ratios.ebitda_margin as number[]} whatif={margin} nHist={H} /></section>
        <section className="card span-4" aria-labelledby="px"><div className="card-head"><h2 id="px">Share price, 12 months</h2><span className="meta">rebased to 100</span></div>
          {c.market.prices ? <PriceChart prices={c.market.prices} name={c.ticker} /> : <div className="empty">No price history</div>}</section>

        <section className="card span-7 thesis" aria-labelledby="th">
          <div className="card-head"><h2 id="th">Investment thesis</h2></div>
          {c.content.headline && <p className="headline">{c.content.headline}</p>}
          {c.content.thesis?.map((t) => (<div key={t.title}><h3>{t.title}</h3><p>{t.text}</p></div>))}
        </section>
        <section className="card span-5" aria-labelledby="ev">
          <div className="card-head"><h2 id="ev">From enterprise value to equity</h2><span className="meta">₹ crore</span></div>
          <table>
            <tbody>
              <tr><th scope="row" style={{ textAlign: 'left', fontWeight: 400 }}>PV of FCFF, FY27–FY31</th><td>{fmt.num(v.pv_explicit)}</td></tr>
              <tr><th scope="row" style={{ textAlign: 'left', fontWeight: 400 }}>PV of fade years</th><td>{fmt.num(v.pv_fade)}</td></tr>
              <tr><th scope="row" style={{ textAlign: 'left', fontWeight: 400 }}>PV of terminal value</th><td>{fmt.num(v.pv_terminal)}</td></tr>
              <tr className="b"><th scope="row" style={{ textAlign: 'left' }}>Enterprise value</th><td>{fmt.num(v.enterprise_value)}</td></tr>
              <tr><th scope="row" style={{ textAlign: 'left', fontWeight: 400 }}>Debt incl. leases</th><td>{fmt.num(v.bridge.debt)}</td></tr>
              <tr><th scope="row" style={{ textAlign: 'left', fontWeight: 400 }}>Cash and treasury investments</th><td>{fmt.num(v.bridge.cash_and_investments)}</td></tr>
              <tr><th scope="row" style={{ textAlign: 'left', fontWeight: 400 }}>Associates</th><td>{fmt.num(v.bridge.associates)}</td></tr>
              <tr><th scope="row" style={{ textAlign: 'left', fontWeight: 400 }}>Non-controlling interest</th><td>{fmt.num(v.bridge.minority_interest)}</td></tr>
              <tr><th scope="row" style={{ textAlign: 'left', fontWeight: 400 }}>Other debt-like items</th><td>{fmt.num(v.bridge.other_debt_like)}</td></tr>
              <tr className="b"><th scope="row" style={{ textAlign: 'left' }}>Equity value</th><td>{fmt.num(v.equity_value)}</td></tr>
              <tr><th scope="row" style={{ textAlign: 'left', fontWeight: 400 }}>Per share at 31 Mar 2026</th><td>{fmt.inr(v.value_per_share_fye)}</td></tr>
              <tr className="b"><th scope="row" style={{ textAlign: 'left' }}>Per share today (rolled forward)</th><td>{fmt.inr(v.value_per_share)}</td></tr>
            </tbody>
          </table>
        </section>

        <section className="card span-6" aria-labelledby="sens"><div className="card-head"><h2 id="sens">Sensitivity: WACC × terminal growth</h2></div><Sensitivity c={c} /></section>
        <section className="card span-6" aria-labelledby="ck"><div className="card-head"><h2 id="ck">Model checks</h2></div><Checks c={c} />
          {c.content.risks_downside && (<><h3 style={{ marginTop: 14 }}>Key risks</h3><ul className="plain">{c.content.risks_downside.slice(0, 4).map((r) => <li key={r}>{r}</li>)}</ul></>)}
        </section>

        <section className="card span-12" aria-labelledby="fl">
          <div className="card-head"><h2 id="fl">Unusual movements in the history</h2><span className="meta">Detected by rules; AI only words them</span></div>
          <FlagsCard id={c.id} />
        </section>
        <section className="card span-12" aria-labelledby="fs">
          <div className="card-head"><h2 id="fs">Financial summary</h2><span className="meta">Shaded columns are forecasts</span></div>
          <Statements c={c} />
        </section>
      </div>
    </>
  )
}

import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { api, fmt, type Company, type CompanyListItem, type Flags, type Overrides, type Valuation } from './api'
import { PriceLine, YearBars, YearLine } from './charts'
import { Check, Flag } from './icons'
import { Key, ValueRule } from './rule'
import { Bridge, Docs, Heat, Needs, ReadingBar, Section, Slider, Thesis, useTween, Verdict } from './ui'

const LINKS: [string, string][] = [['try', 'Try it'], ['thesis', 'Thesis'], ['needs', 'What the price needs'], ['value', 'The value'], ['record', 'Financials'], ['checks', 'Checks']]

function WhatIf({ c, onChange }: { c: Company; onChange: (v: Valuation | null, margin?: number[]) => void }) {
  const v = c.valuation
  const defaults: Overrides = useMemo(() => ({ growth_delta: 0, cogs_delta: 0, wacc_delta: 0, terminal_growth: v.terminal_growth, ronic: v.ronic ?? 0.2, fade_years: 10 }), [v])
  const [o, setO] = useState<Overrides>(defaults)
  const [res, setRes] = useState<Valuation | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const ctl = useRef<AbortController | null>(null)
  const changed = JSON.stringify(o) !== JSON.stringify(defaults)
  useEffect(() => {
    if (!changed) { ctl.current?.abort(); setRes(null); setErr(null); setBusy(false); onChange(null); return }
    const t = setTimeout(() => {
      ctl.current?.abort()
      const a = new AbortController(); ctl.current = a
      setBusy(true); setErr(null)
      api.revalue(c.id, o, a.signal).then((r) => { setRes(r.valuation); onChange(r.valuation, r.ebitda_margin) })
        .catch((e: Error) => { if (e.name !== 'AbortError') setErr(e.message) })
        .finally(() => { if (ctl.current === a) setBusy(false) })
    }, 120)
    return () => clearTimeout(t)
  }, [o, changed, c.id, onChange])
  const set = (k: keyof Overrides) => (x: number) => setO({ ...o, [k]: x })
  const val = res ?? v
  const shown = useTween(val.value_per_share)
  return (
    <div className="whatif">
      <div className="sliders">
        <Slider id="g" label="Revenue growth, each year" value={o.growth_delta} model={0} min={-0.08} max={0.08} step={0.005} show={(x) => fmt.pp(x)} help="Added to every forecast year" onChange={set('growth_delta')} />
        <Slider id="cogs" label="Cost of goods, share of revenue" value={o.cogs_delta} model={0} min={-0.04} max={0.04} step={0.0025} show={(x) => fmt.pp(x, 2)} help="Lower means a fatter gross margin" onChange={set('cogs_delta')} />
        <Slider id="wacc" label="Cost of capital" value={o.wacc_delta} model={0} min={-0.04} max={0.04} step={0.0025} show={(x) => fmt.pct(v.wacc + x, 2)} help={`We use ${fmt.pct(v.wacc, 2)}; the price implies ${fmt.pct(c.implied.wacc, 1)}`} onChange={set('wacc_delta')} />
        <Slider id="tg" label="Growth for ever after" value={o.terminal_growth} model={v.terminal_growth} min={0.02} max={0.08} step={0.0025} show={(x) => fmt.pct(x, 2)} help={`Government bonds yield ${fmt.pct(v.risk_free_rate, 2)} after default risk`} onChange={set('terminal_growth')} />
        <Slider id="ronic" label="Return on new investment" value={o.ronic} model={v.ronic ?? 0.2} min={0.1} max={0.8} step={0.05} show={(x) => fmt.pct(x, 0)} help="Sets how much must be reinvested to keep growing" onChange={set('ronic')} />
        <Slider id="fade" label="Years to fade" value={o.fade_years} model={10} min={0} max={15} step={1} show={(x) => `${x} years`} help="How long growth and returns take to settle" onChange={set('fade_years')} />
      </div>
      <div className="result">
        <span className="sr" aria-live="polite">{changed && res ? `Value ${fmt.inr(res.value_per_share)}, ${fmt.rating(res.rating)}` : ''}</span>
        <span>{changed ? 'With your assumptions' : 'With our assumptions'}</span>
        <strong className="num">{fmt.inr(shown)}</strong>
        <dl className="pairs">
          <dt>Against the price</dt><dd className={val.upside < 0 ? 'neg' : 'pos'}>{fmt.pct(val.upside)}</dd>
          <dt>Against our value</dt><dd>{changed ? fmt.pct(val.value_per_share / v.value_per_share - 1) : 'same'}</dd>
          <dt>Rating</dt><dd className={`rate-${val.rating}`}>{fmt.rating(val.rating)}</dd>
        </dl>
        <button className="btn" onClick={() => setO(defaults)} disabled={!changed}>Back to our model</button>
        <div className="status">{busy ? 'Recalculating' : ''}</div>
        {err && <p className="error" role="alert">{err}</p>}
      </div>
    </div>
  )
}

const ROWS: [string, string, 'num' | 'pct', boolean?][] = [
  ['Revenue', 'revenue', 'num', true], ['EBITDA', 'ebitda', 'num', true], ['EBITDA margin', 'ebitda_margin', 'pct'],
  ['EBIT', 'ebit', 'num'], ["Owners' net income", 'net_income_owners', 'num', true], ['EPS (₹)', 'eps', 'num'],
  ['Cash flow from operations', 'cfo', 'num', true], ['Capex', 'capex', 'num'], ['Free cash flow', 'fcf', 'num', true],
  ['Cash and treasury investments', 'cash_inv', 'num'], ['Total debt, with leases', 'total_debt', 'num'], ['Total equity', 'equity', 'num'],
  ['Gross margin', 'gross_margin', 'pct'], ['ROE', 'roe', 'pct'], ['ROCE', 'roce', 'pct'],
  ['Receivable days', 'receivable_days', 'num'], ['Inventory days', 'inventory_days', 'num'], ['Payable days', 'payable_days', 'num'],
]

function Statements({ c }: { c: Company }) {
  const series = (k: string): (number | null)[] => k === 'cash_inv' ? c.financials.cash.map((x, i) => x + c.financials.investments[i])
    : k === 'ebitda_margin' ? c.ratios.ebitda_margin : c.financials[k] ?? c.ratios[k] ?? []
  const f = (i: number) => (i >= c.n_hist ? 'fc' : '')
  return (
    <div className="scroll"><table>
      <caption className="sr">Financial summary, reported and forecast</caption>
      <thead><tr><th scope="col">₹ crore</th>{c.years.map((y, i) => <th scope="col" key={y} className={f(i)}>FY{y % 100}{i >= c.n_hist && <span className="sr"> forecast</span>}</th>)}</tr></thead>
      <tbody>{ROWS.map(([lab, k, kind, bold]) => (
        <tr key={k} className={bold ? 'b' : ''}><th scope="row">{lab}</th>{series(k).map((v, i) => <td key={i} className={f(i)}>{kind === 'pct' ? fmt.pct(v) : fmt.num(v, k === 'eps' ? 1 : 0)}</td>)}</tr>))}
      </tbody>
    </table></div>
  )
}

function Checks({ c }: { c: Company }) {
  const v = c.valuation
  const items = [
    { ok: c.checks.tieout_failures.length === 0, label: 'Past figures add up to every reported total', detail: c.checks.tieout_failures.join('; ') || `${c.n_hist} years of annual reports` },
    { ok: !c.checks.validation.some((x) => x.startsWith('ERROR')), label: 'The balance sheet balances and cash reconciles every year', detail: c.checks.validation.join('; ') || 'No differences' },
    { ok: v.terminal_growth < v.risk_free_rate, label: 'Growth for ever stays below the riskless rate', detail: `${fmt.pct(v.terminal_growth, 1)} against ${fmt.pct(v.risk_free_rate, 2)}` },
    { ok: v.beyond_forecast_share <= 0.75, label: 'At least a quarter of the value falls inside the five-year forecast', detail: `${fmt.pct(v.beyond_forecast_share, 0)} lies beyond FY${c.years[c.years.length - 1] % 100}. A warning, not an error: these are long-lived businesses` },
  ]
  return <ul className="checks">{items.map((x) => <li key={x.label} className={x.ok ? 'ok' : 'flag'}>{x.ok ? <Check /> : <Flag />}<div>{x.label}<span className="sr">{x.ok ? ', passed' : ', flagged'}</span><span>{x.detail}</span></div></li>)}</ul>
}

function Movements({ id, localAi }: { id: string; localAi: boolean }) {
  const [f, setF] = useState<Flags | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => { api.flags(id).then(setF).catch((e: Error) => setErr(e.message)) }, [id])
  const askAI = () => { setBusy(true); api.flags(id, true).then(setF).catch((e: Error) => setErr(e.message)).finally(() => setBusy(false)) }
  if (err) return <p className="error" role="alert">{err}</p>
  if (!f) return <div style={{ height: 240 }} aria-busy="true" />
  return (
    <>
      <p style={{ maxWidth: '76ch' }}>{f.commentary.text}</p>
      {(localAi || f.commentary.note) && <div className="note">{f.commentary.source === 'rules' ? '' : `Worded by the local model ${f.commentary.source.replace('ollama:', '')}; every figure was checked against the findings. `}{f.commentary.note}
        {localAi && <div style={{ marginTop: 12 }}><button className="btn" onClick={askAI} disabled={busy}>{busy ? 'Asking the local model' : 'Reword with local AI'}</button></div>}</div>}
      <div className="scroll" style={{ marginTop: 20 }}><table>
        <thead><tr><th scope="col">Year</th><th scope="col" className="t">Area</th><th scope="col" className="t">What moved</th></tr></thead>
        <tbody>{f.flags.map((x, i) => <tr key={i} className={x.severity === 'notable' ? 'b' : ''}><td>FY{x.year % 100}</td><td className="t">{x.area.charAt(0).toUpperCase() + x.area.slice(1)}</td><td className="t" style={{ fontWeight: 400 }}>{x.text}</td></tr>)}</tbody>
      </table></div>
    </>
  )
}

export function CompanyView({ id, co, top, localAi }: { id: string; co: CompanyListItem; top: ReactNode; localAi: boolean }) {
  const [c, setC] = useState<Company | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [mine, setMine] = useState<{ v: Valuation; margin?: number[] } | null>(null)
  const onChange = useCallback((v: Valuation | null, margin?: number[]) => setMine(v ? { v, margin } : null), [])
  useEffect(() => { api.company(id).then(setC).catch((e: Error) => setErr(e.message)) }, [id])
  const name = co.short_name ?? co.name ?? ''
  const v = c?.valuation
  const m = c?.market.meta
  const H = c?.n_hist ?? 0
  const lastFy = c ? c.years[c.years.length - 1] % 100 : 0
  const now = mine?.v.value_per_share ?? co.value_per_share!
  const hist = c ? (c.financials.revenue[H - 1] / c.financials.revenue[0]) ** (1 / (H - 1)) - 1 : 0
  return (
    <>
      <div className="cover"><div className="wrap">
        {top}
        <div className="title">
          <div><h1>{name}</h1><p className="sub">{co.subtitle}</p></div>
          <Verdict rating={co.rating!} upside={co.upside!} />
        </div>
        <ValueRule price={co.price!} value={now} model={co.value_per_share!} low={co.low!} high={co.high!} rangeLabel={`Bear to bull case ${fmt.inr(co.low)} to ${fmt.inr(co.high)}`} wkLow={m?.fifty_two_week_low} wkHigh={m?.fifty_two_week_high} />
        <Docs files={c?.files ?? {}} asof={`${co.sector}, NSE: ${co.ticker}${co.price_date ? `. Price on ${fmt.date(co.price_date)}` : ''}`} />
      </div></div>
      <ReadingBar name={name} value={now} price={co.price!} changed={!!mine} links={LINKS} />
      <main className="wrap">
        {err && <p className="error" role="alert">This company did not load: {err}</p>}
        {!c || !v ? <div className="wait" aria-busy="true" /> : <>
          <Section id="try" title="Think we're wrong? Change it" note="Move an assumption and the value above follows. It is the same model as the Excel workbook, and nothing is saved.">
            <WhatIf c={c} onChange={onChange} />
          </Section>
          <Section id="thesis" title="Our view"><Thesis headline={c.content.headline} points={c.content.thesis} /></Section>
          <Section id="needs" title="What the price needs" note={`For ${fmt.price(v.price)} to be a fair price, one of these would have to hold, with everything else as we model it.`}>
            <Needs items={[
              { figure: fmt.pct(c.implied.wacc, 1), what: 'cost of capital', against: `We use ${fmt.pct(v.wacc, 1)}` },
              { figure: fmt.pct(c.implied.terminal_growth, 1), what: 'growth for ever', against: `We use ${fmt.pct(v.terminal_growth, 1)}` },
              { figure: fmt.pct(c.implied.revenue_cagr_10y, 0), what: 'revenue growth a year, for ten years', against: `The last ${H - 1} years averaged ${fmt.pct(hist, 0)}` },
            ].filter((x) => x.figure !== '–')} />
          </Section>
          <Section id="value" title="How the value adds up" note={`Cash flows to FY${lastFy}, ten years of fading growth and everything after, less what is owed. ₹ crore.`}>
            <Bridge rows={[
              { label: `Cash flows, FY${c.years[H] % 100} to FY${lastFy}`, v: v.pv_explicit }, { label: 'Fading growth', v: v.pv_fade }, { label: 'Everything after', v: v.pv_terminal },
              { label: 'Enterprise value', v: v.enterprise_value, total: true },
              { label: 'Debt, with leases', v: v.bridge.debt }, { label: 'Cash and treasury investments', v: v.bridge.cash_and_investments }, { label: 'Associates', v: v.bridge.associates },
              { label: 'Minority interest', v: v.bridge.minority_interest }, { label: 'Other debt-like items', v: v.bridge.other_debt_like },
              { label: 'Equity value', v: v.equity_value, total: true }]} />
            <p className="note">{fmt.inr(v.value_per_share_fye)} a share on 31 March 2026. Rolled forward to the price date, less dividends paid since, that is {fmt.inr(v.value_per_share)}.</p>
            <h3>If growth and the cost of capital move together</h3>
            <Heat corner="Growth for ever, by cost of capital" cols={c.sensitivity.waccs.map((x) => fmt.pct(x, 1))} rows={c.sensitivity.gs.map((x) => fmt.pct(x, 1))} grid={c.sensitivity.grid} price={v.price} />
            <h3>Scenarios</h3>
            <div className="scroll"><table>
              <thead><tr><th scope="col">Case</th><th scope="col" className="t">What changes</th><th scope="col">Weight</th><th scope="col">Value</th><th scope="col">Against the price</th></tr></thead>
              <tbody>
                {c.scenarios.map((s) => (<tr key={s.name}><td>{s.name}</td>
                  <td className="t">{([['Growth', s.growth_delta], ['cost of goods', s.cogs_delta], ['cost of capital', s.wacc_delta], ['growth for ever', s.tg_delta]] as [string, number][]).filter(([, x]) => Math.abs(x) > 1e-9).map(([k, x]) => `${k} ${fmt.pp(x)}`).join(', ') || 'Nothing, this is our model'}</td>
                  <td>{fmt.pct(s.probability, 0)}</td><td>{fmt.inr(s.value_per_share)}</td><td>{fmt.pct(s.upside, 0)}</td></tr>))}
                <tr className="b"><td>Weighted</td><td /><td>100%</td><td>{fmt.inr(c.weighted)}</td><td>{fmt.pct(c.weighted / v.price - 1, 0)}</td></tr>
              </tbody>
            </table></div>
          </Section>
          <Section id="record" title="The record and the forecast" note="Five reported years and five forecast years. Point at a chart to read any year." aside={<Key items={[['solid', 'Reported'], ['hatch', 'Forecast'], ['dash', 'Forecast, in line charts']]} />}>
            <div className="two">
              <YearBars title="Revenue" years={c.years} values={c.financials.revenue} nHist={H} />
              <YearLine title="EBITDA margin" years={c.years} values={c.ratios.ebitda_margin} mine={mine?.margin} nHist={H} />
            </div>
            <Statements c={c} />
            {c.market.prices && <PriceLine prices={c.market.prices} name={name} />}
          </Section>
          <Section id="checks" title="Checks and risks" note="What the model tests about itself, and what could prove us wrong.">
            <Checks c={c} />
            <div className="two">
              {c.content.risks_upside && <div><h3>If we are too low</h3><ul className="risks">{c.content.risks_upside.map((r) => <li key={r}>{r}</li>)}</ul></div>}
              {c.content.risks_downside && <div><h3>If we are too high</h3><ul className="risks">{c.content.risks_downside.map((r) => <li key={r}>{r}</li>)}</ul></div>}
            </div>
          </Section>
          <Section id="moves" title="Unusual movements" note="Found by fixed rules in the reported years. These are the questions an analyst would ask first."><Movements id={c.id} localAi={localAi} /></Section>
        </>}
      </main>
    </>
  )
}

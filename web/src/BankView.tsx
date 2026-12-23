import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { api, fmt, type Bank, type BankOverrides, type BankWhatIf, type CompanyListItem } from './api'
import { PriceLine, YearBars, YearLine } from './charts'
import { Key, ValueRule } from './rule'
import { Bridge, Docs, Heat, Needs, ReadingBar, Section, Slider, Thesis, useTween, Verdict } from './ui'

const NOTE_LABEL: Record<string, string> = { advances_growth: 'Loan growth', deposits_growth: 'Deposit growth', nim: 'Net interest margin',
  other_income_to_assets: 'Other income, share of assets', cost_to_income: 'Cost to income', credit_cost: 'Credit cost', tax_rate: 'Tax rate', payout: 'Dividend payout' }

function WhatIf({ b, onChange }: { b: Bank; onChange: (v: BankWhatIf | null) => void }) {
  const v = b.valuation
  const defaults: BankOverrides = useMemo(() => ({ ke_delta: 0, long_run_roe: v.long_run_roe, terminal_growth: v.terminal_growth, growth_delta: 0, nim_delta: 0, credit_cost_delta: 0 }), [v])
  const [o, setO] = useState<BankOverrides>(defaults)
  const [res, setRes] = useState<BankWhatIf | null>(null)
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
      api.revalueBank(b.id, o, a.signal).then((r) => { setRes(r); onChange(r) })
        .catch((e: Error) => { if (e.name !== 'AbortError') setErr(e.message) })
        .finally(() => { if (ctl.current === a) setBusy(false) })
    }, 120)
    return () => clearTimeout(t)
  }, [o, changed, b.id, onChange])
  const set = (k: keyof BankOverrides) => (x: number) => setO({ ...o, [k]: x })
  const val = res ?? v
  const shown = useTween(val.value_per_share)
  const nim = b.drivers.nim
  return (
    <div className="whatif">
      <div className="sliders">
        <Slider id="ke" label="Cost of equity" value={o.ke_delta} model={0} min={-0.04} max={0.04} step={0.0025} show={(x) => fmt.pct(v.ke + x, 2)} help={`We use ${fmt.pct(v.ke, 2)}; the price implies ${fmt.pct(v.implied_ke, 1)}`} onChange={set('ke_delta')} />
        <Slider id="roe" label="Return on equity, long run" value={o.long_run_roe} model={v.long_run_roe} min={0.10} max={0.24} step={0.005} show={(x) => fmt.pct(x, 1)} help={`We use ${fmt.pct(v.long_run_roe, 1)}; the price implies ${fmt.pct(v.implied_long_run_roe, 1)}`} onChange={set('long_run_roe')} />
        <Slider id="tg" label="Growth for ever after" value={o.terminal_growth} model={v.terminal_growth} min={0.02} max={0.07} step={0.0025} show={(x) => fmt.pct(x, 2)} help={`Government bonds yield ${fmt.pct(v.risk_free_rate, 2)} after default risk`} onChange={set('terminal_growth')} />
        <Slider id="gr" label="Loan and deposit growth, each year" value={o.growth_delta} model={0} min={-0.05} max={0.05} step={0.005} show={(x) => fmt.pp(x)} help="Added to both, so the funding mix holds" onChange={set('growth_delta')} />
        <Slider id="nim" label="Net interest margin, each year" value={o.nim_delta} model={0} min={-0.005} max={0.005} step={0.0005} show={(x) => fmt.pp(x, 2)} help={`We go from ${fmt.pct(nim[0], 2)} to ${fmt.pct(nim[nim.length - 1], 2)}`} onChange={set('nim_delta')} />
        <Slider id="cc" label="Credit cost, each year" value={o.credit_cost_delta} model={0} min={-0.003} max={0.01} step={0.0005} show={(x) => fmt.pp(x, 2)} help={`We use ${fmt.pct(b.drivers.credit_cost[0], 2)} of average loans`} onChange={set('credit_cost_delta')} />
      </div>
      <div className="result">
        <span className="sr" aria-live="polite">{changed && res ? `Value ${fmt.inr(res.value_per_share)}, ${fmt.rating(res.rating)}` : ''}</span>
        <span>{changed ? 'With your assumptions' : 'With our assumptions'}</span>
        <strong className="num">{fmt.inr(shown)}</strong>
        <dl className="pairs">
          <dt>Against the price</dt><dd className={val.upside < 0 ? 'neg' : 'pos'}>{fmt.pct(val.upside)}</dd>
          <dt>Against our value</dt><dd>{changed ? fmt.pct(val.value_per_share / v.value_per_share - 1) : 'same'}</dd>
          <dt>Fair price to book</dt><dd>{val.justified_pb.toFixed(2)}x</dd>
          <dt>Rating</dt><dd className={`rate-${val.rating}`}>{fmt.rating(val.rating)}</dd>
        </dl>
        <button className="btn" onClick={() => setO(defaults)} disabled={!changed}>Back to our model</button>
        <div className="status">{busy ? 'Recalculating' : ''}</div>
        {res?.warnings.map((w) => <p key={w} className="note">{w}</p>)}
        {err && <p className="error" role="alert">{err}</p>}
      </div>
    </div>
  )
}

const ROWS: [string, string, 'pct' | 'num', number?, string?][] = [
  ['Net interest income', 'nii', 'num'], ['Other income, core', 'other_income', 'num', 0, 'core_other_income'], ['Operating expenses', 'opex', 'num'],
  ['Credit provisions', 'credit_provisions', 'num'], ['Net profit', 'pat', 'num'], ['Net interest margin', 'nim', 'pct', 2],
  ['ROE', 'roe', 'pct'], ['ROA', 'roa', 'pct', 2], ['Loans to deposits', 'cd_ratio', 'pct'], ['Equity to assets', 'equity_to_assets', 'pct'],
]

export function BankView({ id, co, top }: { id: string; co: CompanyListItem; top: ReactNode }) {
  const [b, setB] = useState<Bank | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [mine, setMine] = useState<BankWhatIf | null>(null)
  const onChange = useCallback((v: BankWhatIf | null) => setMine(v), [])
  useEffect(() => { api.bank(id).then(setB).catch((e: Error) => setErr(e.message)) }, [id])
  const name = co.short_name ?? co.name ?? ''
  const links = useMemo<[string, string][]>(() => [['try', 'Try it'], ['thesis', 'Thesis'], ['needs', 'What the price needs'], ['value', 'The value'], ...(b?.peers ? [['peers', 'Peers'] as [string, string]] : []), ['record', 'Financials'], ['why', 'Assumptions']], [b])
  const v = b?.valuation
  const m = b?.market.meta
  const H = b?.hist_years.length ?? 0
  const now = mine?.value_per_share ?? co.value_per_share!
  return (
    <>
      <div className="cover"><div className="wrap">
        {top}
        <div className="title">
          <div><h1>{name}</h1><p className="sub">{co.subtitle}</p></div>
          <Verdict rating={co.rating!} upside={co.upside!} />
        </div>
        <ValueRule price={co.price!} value={now} model={co.value_per_share!} low={co.low!} high={co.high!} rangeLabel={`Cost of equity a point either way ${fmt.inr(co.low)} to ${fmt.inr(co.high)}`} wkLow={m?.fifty_two_week_low} wkHigh={m?.fifty_two_week_high} />
        <Docs files={b?.files ?? {}} asof={`${co.sector}, NSE: ${co.ticker}${co.price_date ? `. Price on ${fmt.date(co.price_date)}` : ''}`} />
      </div></div>
      <ReadingBar name={name} value={now} price={co.price!} changed={!!mine} links={links} />
      <main className="wrap">
        {err && <p className="error" role="alert">This company did not load: {err}</p>}
        {!b || !v ? <div className="wait" aria-busy="true" /> : <>
          <Section id="try" title="Think we're wrong? Change it" note="Move an assumption and the value above follows. It is the same model as the Excel workbook, and nothing is saved.">
            <WhatIf b={b} onChange={onChange} />
          </Section>
          <Section id="thesis" title="Our view"><Thesis headline={b.content.headline} points={b.content.thesis} /></Section>
          <Section id="needs" title="What the price needs" note={`For ${fmt.price(v.price)} to be a fair price, one of the first two would have to hold, with everything else as we model it.`}>
            <Needs items={[
              { figure: fmt.pct(v.implied_long_run_roe, 1), what: 'return on equity, long run', against: `We use ${fmt.pct(v.long_run_roe, 0)}; FY26 was ${fmt.pct(b.history.roe[H - 1], 1)}` },
              { figure: fmt.pct(v.implied_ke, 1), what: 'cost of equity', against: `We use ${fmt.pct(v.ke, 1)}` },
              { figure: `${v.pb_at_price.toFixed(2)}x`, what: 'book value, what you pay for the bank alone', against: `We can justify ${v.justified_pb.toFixed(2)}x` },
            ].filter((x) => x.figure !== '–')} />
          </Section>
          <Section id="value" title="How the value adds up" note="A bank is worth its book value plus the profit it earns above its cost of equity. The subsidiaries are added separately. ₹ crore.">
            <Bridge rows={[
              { label: 'Book value, March 2026, without subsidiaries', v: v.bv0 }, { label: `Profit above cost of equity, FY${b.years[0] % 100} to FY${b.years[b.years.length - 1] % 100}`, v: v.pv_ri }, { label: 'Everything after', v: v.pv_terminal_premium },
              { label: 'The bank alone', v: v.bank_equity_value, total: true }, { label: 'Subsidiaries', v: v.subsidiaries_value }, { label: 'Equity value', v: v.equity_value, total: true }]} />
            <p className="note">{fmt.inr(v.value_per_share_fye)} a share on 31 March 2026. Rolled forward to the price date, less the dividend paid since, that is {fmt.inr(v.value_per_share)}.</p>
            {v.warnings.map((w) => <p key={w} className="error">{w}</p>)}
            <h3>If the cost of equity and long-run return move together</h3>
            <Heat corner="Return on equity, by cost of equity" cols={b.sensitivity.ke.map((x) => fmt.pct(x, 1))} rows={b.sensitivity.roe_lr.map((x) => fmt.pct(x, 1))} grid={b.sensitivity.grid} price={v.price} />
            <h3>Subsidiaries</h3>
            <div className="scroll"><table>
              <thead><tr><th scope="col">Company</th><th scope="col">Stake</th><th scope="col">Whole company</th><th scope="col">Bank's share</th><th scope="col">Value used</th></tr></thead>
              <tbody>{v.subsidiaries.map((s) => <tr key={s.name}><td>{s.name}</td><td>{fmt.pct(s.stake, 1)}</td><td>{fmt.num(s.value)}</td><td>{fmt.num(s.attributable)}</td><td>{fmt.num(s.after_discount)}</td></tr>)}</tbody>
            </table></div>
            <p className="note">₹ crore. Listed subsidiaries at market value less {fmt.pct(v.holdco_discount, 0)}, because they are held through the bank; unlisted ones at book value. The report gives the share counts and prices used.</p>
          </Section>
          {b.peers && <Section id="peers" title="Against other banks" note={`At the typical peer's price to book, ${name} would be worth ${fmt.inr(b.peers.implied.pb.mid)}; at its price to earnings, ${fmt.inr(b.peers.implied.pe.mid)}. Our rating is a view on how the whole group is priced.`}>
            <div className="scroll"><table>
              <thead><tr><th scope="col">Bank</th><th scope="col">Market value, ₹ crore</th><th scope="col">Price to book</th><th scope="col">Price to earnings</th><th scope="col">ROE</th><th scope="col">Bad loans</th><th scope="col">Beta</th><th scope="col">Cost of equity</th><th scope="col">Implied by price</th></tr></thead>
              <tbody>{b.peers.rows.map((r) => (<tr key={r.ticker} className={r.ticker === b.peers!.subject ? 'b' : ''}>
                <td>{r.name}</td><td>{fmt.num(r.mcap)}</td><td>{r.pb.toFixed(2)}x</td><td>{r.pe.toFixed(1)}x</td><td>{fmt.pct(r.roe, 1)}</td><td>{fmt.pct(r.gnpa, 2)}</td><td>{r.beta.toFixed(2)}</td><td>{fmt.pct(r.ke_capm, 1)}</td><td>{fmt.pct(r.ke_implied, 1)}</td></tr>))}
                <tr><td>Median of the other three</td><td /><td>{b.peers.median.pb.toFixed(2)}x</td><td>{b.peers.median.pe.toFixed(1)}x</td><td>{fmt.pct(b.peers.median.roe, 1)}</td><td /><td>{b.peers.median.beta.toFixed(2)}</td><td>{fmt.pct(b.peers.median.ke_capm, 1)}</td><td>{fmt.pct(b.peers.median.ke_implied, 1)}</td></tr></tbody>
            </table></div>
            <p className="note">{b.peers.basis}</p>
          </Section>}
          <Section id="record" title="The record and the forecast" note="Starts in FY24, the first full year after the merger. Point at a chart to read any year." aside={<Key items={[['solid', 'Reported'], ['hatch', 'Forecast'], ['dash', 'Forecast, in line charts']]} />}>
            <div className="two">
              <YearBars title="Net profit" years={[...b.hist_years, ...b.years]} values={[...(b.history.pat as number[]), ...b.forecast.pat]} nHist={H} />
              <YearLine title="Return on equity" years={[...b.hist_years, ...b.years]} values={[...b.history.roe, ...b.forecast.roe]} nHist={H} />
            </div>
            <div className="scroll"><table>
              <caption className="sr">Bank financials, reported and forecast</caption>
              <thead><tr><th scope="col">₹ crore</th>{b.hist_years.map((y) => <th scope="col" key={y}>FY{y % 100}</th>)}{b.years.map((y) => <th scope="col" key={y} className="fc">FY{y % 100}<span className="sr"> forecast</span></th>)}</tr></thead>
              <tbody>{ROWS.map(([lab, k, kind, d, hk]) => {
                const f = (x: number | null) => (kind === 'pct' ? fmt.pct(x, d ?? 1) : fmt.num(x)), h = b.history[hk ?? k] ?? []
                return <tr key={k} className={k === 'pat' ? 'b' : ''}><th scope="row">{lab}</th>{b.hist_years.map((y, i) => <td key={y}>{f(h[i] ?? null)}</td>)}{b.forecast[k].map((x, i) => <td key={i} className="fc">{f(x)}</td>)}</tr>
              })}</tbody>
            </table></div>
            {b.market.prices && <PriceLine prices={b.market.prices} name={name} />}
          </Section>
          <Section id="why" title="Why we assume what we assume">
            <dl className="origins">{Object.entries(b.driver_notes).map(([k, t]) => {
              const x = b.drivers[k], d = ['nim', 'credit_cost', 'other_income_to_assets'].includes(k) ? 2 : 1, a = fmt.pct(x[0], d), z = fmt.pct(x[x.length - 1], d)
              return [<dt key={k}>{NOTE_LABEL[k] ?? k}<span style={{ display: 'block', fontWeight: 400, color: 'var(--ink-3)' }}>{a === z ? `${a} each year` : `${a} to ${z}`}</span></dt>, <dd key={`${k}d`}>{t}</dd>]
            })}</dl>
          </Section>
          <Section id="risks" title="What could prove us wrong">
            <div className="two">
              <div><h3>If we are too low</h3><ul className="risks">{b.content.risks_upside?.map((r) => <li key={r}>{r}</li>)}</ul></div>
              <div><h3>If we are too high</h3><ul className="risks">{b.content.risks_downside?.map((r) => <li key={r}>{r}</li>)}</ul></div>
            </div>
          </Section>
        </>}
      </main>
    </>
  )
}

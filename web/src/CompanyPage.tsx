import { useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { api, fmt, NO_CASE, type Case, type CompanyListItem, type Driver, type Lever, type Link, type Model, type Published, type Tab } from './api'
import { PriceLine, Ranges, YearBars, YearLine } from './charts'
import { MODELS } from './models'
import { CoverageRule, Key, ValueRule } from './rule'
import { Bridge, Chain, Checks, Docs, DriverTable, Heat, Inputs, Lines, Needs, Section, Slider, Table, Thesis, Trace, useTween, Verdict } from './ui'

export const TABS: [Tab, string][] = [['overview', 'Overview'], ['filings', 'Filings'], ['analysis', 'Analysis'], ['forecast', 'Forecast'], ['statements', 'Statements'],
  ['valuation', 'Valuation'], ['cases', 'Scenarios'], ['peers', 'Peers'], ['checks', 'Checks']]
export const isTab = (t: string): t is Tab => TABS.some(([k]) => k === t)

const modelId = (name: string) => MODELS.find((m) => m.match.includes(name))?.id ?? 'reported'
const cases = (c: Case) => Object.keys(c.levers).length + Object.keys(c.drivers).length + Object.keys(c.inputs).length
const same = (a: number, b: number) => Math.abs(a - b) < 1e-9

/** A section for one model: the question it answers and its answer stand beside the working. */
function ModelSection({ link, note, children }: { link: Link; note?: ReactNode; children: ReactNode }) {
  const id = modelId(link.name)
  return <Section id={id} title={link.name} note={link.q} aside={<><p className="out">{link.out}</p>{note && <div className="more">{note}</div>}<Trace sheet={link.sheet} model={id} /></>}>{children}</Section>
}

type P = { pub: Published; m: Model; mine: boolean; name: string; setDriver: (d: Driver, i: number, v: number) => void; setInput: (k: string, v: number, model: number) => void }
const link = (m: Model, tab: Tab, n = 0) => m.chain.filter((x) => x.tab === tab)[n]
const fys = (ys: number[]) => ys.map((y) => `FY${y % 100}`)

function Filings({ pub, m }: P) {
  const src = pub.reported[0].sources ?? []
  const main = pub.reported.filter((t) => !t.title.startsWith('Note')), notes = pub.reported.filter((t) => t.title.startsWith('Note'))
  return (
    <>
      <ModelSection link={link(m, 'filings')} note={<p>{pub.reported_basis}. The last column shows the line of our standard layout each figure goes into.</p>}>
        <div>
          <h3>Where each year was copied from</h3>
          <dl className="origins narrow">{[...src].reverse().map((s) => <div key={s.year}><dt>FY{s.year % 100}</dt><dd>{s.url ? <a href={s.url} target="_blank" rel="noreferrer">{s.text}</a> : s.text}</dd></div>)}</dl>
        </div>
        <div><h3>{main[0].title}, as reported</h3><Table t={main[0]} /></div>
      </ModelSection>
      {main.slice(1).map((t) => <Section key={t.title} id={t.title} title={`${t.title}, as reported`} note={t.sources?.length ? `FY${t.sources[t.sources.length - 1].year % 100}: ${t.sources[t.sources.length - 1].text}` : undefined}><Table t={t} /></Section>)}
      {notes.length > 0 && <Section id="notes" title="Figures from the notes" note="Needed to split lines the statements report as one.">{notes.map((t) => <div key={t.title}><h3>{t.title.replace(/^Note: ./, (x) => x.slice(6).toUpperCase())}</h3><Table t={t} /></div>)}</Section>}
    </>
  )
}

function Charts({ pub, m, only }: { pub: Published; m: Model; only?: number[] }) {
  const pick = <T,>(a: T[]) => (only ? only.map((i) => a[i]) : a), ours = pick(pub.charts)
  return <div className="two">{pick(m.charts).map((c, i) => c.kind === 'bars'
    ? <YearBars key={c.title} title={c.title} years={m.years} vals={c.vals} ours={ours[i].vals} f={c.f} nHist={m.n_hist} />
    : <YearLine key={c.title} title={c.title} years={m.years} vals={c.vals} ours={ours[i].vals} f={c.f} nHist={m.n_hist} />)}</div>
}

function Analysis({ pub, m, localAi }: P & { localAi: boolean }) {
  const [ai, setAi] = useState<{ text: string; source: string; note?: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const ask = () => { setBusy(true); setErr(null); api.commentary(pub.id).then(setAi).catch((e: Error) => setErr(e.message)).finally(() => setBusy(false)) }
  return (
    <>
      <ModelSection link={link(m, 'analysis')} note={<Key items={[['solid', 'Reported'], ['hatch', 'Forecast']]} />}><Charts pub={pub} m={m} /></ModelSection>
      <Section id="ratios-all" title="Every ratio" note="The forecast years, shaded, come out of the forecast statements. They are results, not assumptions.">
        {m.ratios.map((t) => <div key={t.title}><h3>{t.title}</h3><Table t={t} head="Ratio" /></div>)}
      </Section>
      {pub.flags && <Section id="moves" title="Unusual movements" note="Found by fixed rules, such as an EBITDA margin that moves by 1.5 points in a year.">
        <p className="body">{ai?.text ?? pub.flags.text}</p>
        {ai && <p className="note">{ai.source === 'rules' ? '' : `Worded by the local model ${ai.source.replace('ollama:', '')}. Every figure was checked against the findings. `}{ai.note}</p>}
        {err && <p className="error" role="alert">{err}</p>}
        {localAi && <div><button className="btn" onClick={ask} disabled={busy}>{busy ? 'Asking the local model' : 'Reword with local AI'}</button></div>}
        <div className="scroll" tabIndex={0} role="group" aria-label="Table, scrolls sideways"><table>
          <thead><tr><th scope="col">Year</th><th scope="col" className="t">Area</th><th scope="col" className="t">What moved</th></tr></thead>
          <tbody>{pub.flags.items.map((x, i) => <tr key={i} className={x.severity === 'notable' ? 'total' : ''}><th scope="row">FY{x.year % 100}</th><td className="t">{x.area.charAt(0).toUpperCase() + x.area.slice(1)}</td><td className="t plain">{x.text}</td></tr>)}</tbody>
        </table></div>
      </Section>}
    </>
  )
}

function Forecast({ pub, m, setDriver }: P) {
  const [open, setOpen] = useState(false)
  const hist = fys(m.years.slice(0, m.n_hist)), years = fys(m.years.slice(m.n_hist))
  const reasons = <button className="btn" aria-pressed={open} onClick={() => setOpen(!open)}>{open ? 'Hide every reason' : 'Show every reason'}</button>
  return (
    <>
      <ModelSection link={link(m, 'forecast')} note={<><p><b className="blue">Blue figures</b> are yours to change. Every statement and the value run again when you do. Our figure shows when you point at a changed one.</p>{reasons}</>}>
        {m.drivers.map((g) => <div key={g.title}><h3>{g.title}</h3><DriverTable rows={g.rows} hist={hist} years={years} onSet={setDriver} open={open} /></div>)}
      </ModelSection>
      {m.segments && <Section id="build" title="Sales by business" note={pub.segment_source ? <Source text={pub.segment_source} /> : undefined}><Table t={m.segments} /></Section>}
      <Section id="effect" title="What the assumptions produce" note="Bars and lines in reported and forecast years. Change a figure above and yours turn blue, with ours marked beside them."><Charts pub={pub} m={m} only={[0, 1]} /></Section>
    </>
  )
}

/** Source text with any web address in it turned into a link. */
function Source({ text }: { text: string }) {
  return <>{text.split(/(https?:\/\/\S+)/).map((x, i) => (x.startsWith('http') ? <a key={i} href={x} target="_blank" rel="noreferrer">Open the source</a> : <span key={i}>{x.replace(/\s+;/g, ';')}</span>))}</>
}

function Statements({ m }: P) {
  return (
    <>
      <ModelSection link={link(m, 'statements')} note={<p>Shaded years are forecasts. The last line of each statement is a check, and should read zero.</p>}>
        <div><h3>{m.statements[0].title}</h3><Table t={m.statements[0]} /></div>
      </ModelSection>
      {m.statements.slice(1).map((t) => <Section key={t.title} id={t.title} title={t.title}><Table t={t} /></Section>)}
    </>
  )
}

const CAPITAL = ['risk_free_rate', 'beta', 'equity_risk_premium', 'pre_tax_cost_of_debt', 'tax_rate']
function Valuation({ m, setInput }: P) {
  const links = m.chain.filter((x) => x.tab === 'valuation'), bank = m.engine === 'bank'
  const cap = m.inputs.filter((x) => CAPITAL.includes(x.key)), rest = m.inputs.filter((x) => !CAPITAL.includes(x.key))
  return (
    <>
      <ModelSection link={links[0]}>
        <div className="two"><div><h3>Inputs</h3><Inputs rows={cap} onSet={setInput} /></div><div><h3>Result</h3><Lines rows={m.coc} /></div></div>
      </ModelSection>
      <ModelSection link={links[1]} note={m.flows ? <Key items={[['solid', 'Five forecast years'], ['hatch', 'Fade years']]} /> : undefined}>
        {m.flows && <YearBars title="Free cash flow, worth today" years={m.flows.years} vals={m.flows.pv} f="n0" nHist={m.flows.n_solid} words={['is worth', 'is worth']} />}
        {m.schedule.map((t) => <div key={t.title}><h3>{t.title}</h3><Table t={t} /></div>)}
        <div className="two"><div><h3>What happens after that</h3><Inputs rows={rest} onSet={setInput} /></div><div><h3>Everything after FY{m.flows ? m.flows.years[m.flows.years.length - 1] % 100 : m.years[m.years.length - 1] % 100}</h3><Lines rows={m.terminal} /></div></div>
      </ModelSection>
      {m.subs && links[2] && <ModelSection link={links[2]}><Table t={m.subs} head="Company" /></ModelSection>}
      <Section id="bridge" title="From business to share" note={bank ? 'In ₹ crore. Book value, plus the profit earned above the cost of equity, plus the subsidiaries.' : 'In ₹ crore. The business belongs to lenders first, then to shareholders.'}>
        <Bridge rows={m.bridge} />
        <div className="two"><div><h3>To one share, on the price date</h3><Lines rows={[...m.fixed, { label: 'Value of one share', v: m.result.value, f: 'r2', total: true }]} /></div><div><h3>{m.multiples.title}</h3><Table t={m.multiples} head="Multiple" /></div></div>
      </Section>
    </>
  )
}

const say = (l: Lever, coc: number) => (l.show === 'pp' ? fmt.pp(l.value) : l.show === 'pp2' ? fmt.pp(l.value, 2) : l.show === 'wacc' ? fmt.pct(coc + l.value, 2) : l.show === 'y0' ? `${l.value} years` : fmt.by(l.show, l.value))

function Cases({ pub, m, mine, name, levers, coc, setLever, reset }: P & { levers: Lever[]; coc: number; setLever: (l: Lever, v: number) => void; reset: () => void }) {
  const links = m.chain.filter((x) => x.tab === 'cases'), r = m.result, shown = useTween(r.value)
  const sc = m.scenarios ? [...m.scenarios].sort((a, b) => a.value - b.value) : null
  return (
    <>
      <ModelSection link={links[0]}>
        <div className="whatif">
          <div className="sliders">{levers.map((l) => <Slider key={l.key} l={l} text={say(l, coc)} onChange={(v) => setLever(l, v)} />)}</div>
          <div className="result">
            <span>{mine ? 'With your assumptions' : 'With our assumptions'}</span>
            <strong className="num">{fmt.inr(shown)}</strong>
            <dl className="pairs">
              <dt>Against the price</dt><dd className={r.upside < 0 ? 'neg' : 'pos'}>{fmt.pct(r.upside)}</dd>
              <dt>Against our value</dt><dd>{mine ? `${r.value >= pub.result.value ? '+' : ''}${fmt.pct(r.value / pub.result.value - 1)}` : 'same'}</dd>
              <dt>Rating</dt><dd className={`rate-${r.rating}`}>{fmt.rating(r.rating)}</dd>
            </dl>
            <button className="btn" onClick={reset} disabled={!mine}>Back to our model</button>
          </div>
        </div>
      </ModelSection>
      {sc && <Section id="scen" title={mine ? 'Bear, base and bull, from your case' : 'Bear, base and bull'} note="Each case runs the whole model again with the changes shown, on top of the figures in use now." aside={<Key items={[['solid', 'Value'], ['hatch', 'What the price asks beyond it']]} />}>
        <div className="scen">{sc.map((s) => (
          <div key={s.name}>
            <div className="scen-name"><strong>{s.name}</strong><span>{s.growth === 0 && s.cogs === 0 && s.wacc === 0 && s.g === 0 ? 'The figures in use' : [s.growth && `growth ${fmt.pp(s.growth)}`, s.cogs && `cost of goods ${fmt.pp(s.cogs)}`, s.wacc && `cost of capital ${fmt.pp(s.wacc)}`, s.g && `growth for ever ${fmt.pp(s.g)}`].filter(Boolean).join(', ').replace(/^./, (x) => x.toUpperCase())}</span></div>
            <CoverageRule price={r.price} value={s.value} name={`${name}, ${s.name}`} max={Math.max(1, ...sc.map((x) => x.value / r.price))} />
            <div className="scen-fig"><span className="num">{fmt.inr(s.value)}</span><span>{fmt.pct(s.upside)}, weight {fmt.pct(s.p, 0)}</span></div>
          </div>))}
        </div>
        {r.weighted != null && <p className="body">Weighted by how likely we think each case is, the shares are worth {fmt.inr(r.weighted)}.</p>}
      </Section>}
      <Section id="sens" title="Value at each pair of assumptions" note={`In ₹ a share. The outlined cell is the figure in use. The deeper the red, the further below the ${fmt.price(r.price)} price; green is above it.`}>
        {m.grids.map((g) => <Heat key={g.id} h={g} price={r.price} />)}
      </Section>
      {links[1] ? <ModelSection link={links[1]}><Needs items={m.needs} /></ModelSection> : <Section id="reverse" title="What the price needs" note="The model run backwards, one assumption at a time."><Needs items={m.needs} /></Section>}
    </>
  )
}

function Peers({ m, mine, name }: P) {
  const l = link(m, 'peers')
  if (!m.peers) return <Section id="peers" title={l.name} note={l.q}><p className="lead">Rivals have not been worked through for {name} yet.</p><p className="body">Its value rests on its own cash flows. See <a href="#/company/asian_paints/peers">Asian Paints</a> or <a href="#/company/hdfc_bank/peers">HDFC Bank</a> for how this model looks when it is built.</p></Section>
  const p = m.peers
  return (
    <>
      <ModelSection link={l}>
        <Ranges rows={p.implied} value={m.result.value} price={m.result.price} mine={mine} />
        <p className="body">Bars run from the cheapest rival to the dearest, with the middle one marked. This says what the market pays for similar businesses. It does not say the market is right, so it informs the rating and does not set it.</p>
        <div><h3>The figures</h3><Table t={{ title: 'Rivals', cols: p.cols, fs: p.fs, fc: null, rows: p.rows }} head="Company" /></div>
      </ModelSection>
      <Section id="peer-src" title="How the figures were made"><p className="body small">{p.note}</p>
        <dl className="origins narrow">{p.sources.map((s) => <div key={s.name}><dt>{s.url ? <a href={s.url} target="_blank" rel="noreferrer">{s.name}</a> : s.name}</dt><dd>{s.note || 'Taken from the linked filing as it stands.'}</dd></div>)}</dl>
      </Section>
    </>
  )
}

function ChecksTab({ m, mine }: P) {
  const r = m.result
  return (
    <>
      <ModelSection link={link(m, 'checks')} note={mine ? <p>These are the checks on your case.</p> : undefined}><Checks items={m.checks} /></ModelSection>
      <Section id="rule" title="How the rating is set" note="One rule for every company.">
        <p className="lead">{mine ? 'Your' : 'Our'} value of {fmt.inr(r.value)} is {fmt.pct(Math.abs(r.upside))} {r.upside < 0 ? 'below' : 'above'} the price of {fmt.price(r.price)}, so the rating is {fmt.rating(r.rating)}.</p>
        <p className="body">Buy needs a value at least 15% above the price. Sell means at least 10% below it. Anything between is Hold.</p>
      </Section>
      <Section id="limits" title="What this model leaves out"><ul className="risks">{m.limits.map((x) => <li key={x}>{x}</li>)}</ul></Section>
    </>
  )
}

function Overview({ pub, m, mine, name, id }: P & { id: string }) {
  const c = pub.content
  return (
    <>
      <Section id="chain" title={`How ${mine ? 'you' : 'we'} get to ${fmt.inr(m.result.value)}`} note={`${m.chain.length === 10 ? 'Ten' : m.chain.length} models, each feeding the next. Open any of them to see the working and change it.`}><Chain links={m.chain} id={id} /></Section>
      <Section id="thesis" title="Why we say so" note={mine ? "Written for our own figures. It does not follow your changes." : undefined}><Thesis headline={c.headline} points={c.thesis} /></Section>
      <Section id="needs" title="What the price needs" note="The model run backwards. Change one assumption until our value equals the price, and this is where it lands."><Needs items={m.needs} /></Section>
      <Section id="risks" title="What could prove us wrong">
        <div className="two"><div><h3>The shares could be worth more</h3><ul className="risks">{c.risks_upside?.map((x) => <li key={x}>{x}</li>)}</ul></div>
          <div><h3>They could be worth less</h3><ul className="risks">{c.risks_downside?.map((x) => <li key={x}>{x}</li>)}</ul></div></div>
        {!!c.monitorables?.length && <div><h3>What to watch</h3><ul className="risks">{c.monitorables.map((x) => <li key={x}>{x}</li>)}</ul></div>}
      </Section>
      {!!pub.market.prices?.length && <Section id="price" title="The market so far" note="Daily closes from Yahoo Finance, both starting at 100."><PriceLine prices={pub.market.prices} name={name} /></Section>}
    </>
  )
}

export function CompanyPage({ id, tab, co, top, localAi }: { id: string; tab: Tab; co: CompanyListItem; top: ReactNode; localAi: boolean }) {
  const [pub, setPub] = useState<Published | null>(null)
  const [fatal, setFatal] = useState<string | null>(null)
  const [kase, setKase] = useState<Case>(NO_CASE)
  const [done, setDone] = useState<{ m: Model; of: Case } | null>(null)   // the last case that ran, and what it was run with
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const ctl = useRef<AbortController | null>(null), links = useRef<HTMLDivElement>(null)
  const n = cases(kase)
  useEffect(() => { api.company(id).then(setPub).catch((e: Error) => setFatal(e.message)) }, [id])
  useEffect(() => {
    ctl.current?.abort()
    if (!cases(kase)) { setDone(null); setErr(null); setBusy(false); return }
    const a = new AbortController(); ctl.current = a
    const t = setTimeout(() => {
      setBusy(true)
      api.run(id, kase, a.signal).then((r) => { setDone({ m: r, of: kase }); setErr(null) })
        .catch((e: Error) => { if (e.name !== 'AbortError') setErr(e.message) })
        .finally(() => { if (ctl.current === a) setBusy(false) })
    }, 100)
    return () => clearTimeout(t)
  }, [kase, id])
  useLayoutEffect(() => { links.current?.querySelector('[aria-current]')?.scrollIntoView({ block: 'nearest', inline: 'center' }) }, [tab])

  const setKey = <K extends keyof Case>(part: K, key: string, v: Case[K][string] | null) => setKase((c) => {
    const next = { ...c[part] } as Record<string, unknown>
    if (v == null) delete next[key]; else next[key] = v
    return { ...c, [part]: next }
  })
  // A cell shows the figure in use. A slider may already have moved it, so that part is kept apart and never counted twice.
  const run = done?.m ?? null, of = done?.of ?? NO_CASE
  const moved = (d: Driver, i: number) => d.vals[i] - (of.drivers[d.key] ?? d.model)[i]
  const setDriver = (d: Driver, i: number, v: number) => {
    const next = (kase.drivers[d.key] ?? d.model).map((o, k) => (k === i ? Number((v - moved(d, i)).toFixed(8)) : o))
    setKey('drivers', d.key, next.every((x, k) => same(x, d.model[k])) ? null : next)
  }
  const setInput = (k: string, v: number, model: number) => setKey('inputs', k, same(v, model) ? null : v)
  const setLever = (l: Lever, v: number) => setKey(l.target === 'lever' ? 'levers' : 'inputs', l.key, same(v, l.model) ? null : v)
  const reset = () => setKase(NO_CASE)

  const name = co.short_name ?? co.name ?? '', m: Model | null = run ?? pub, r = m?.result
  const mine = !!run
  const levers = useMemo(() => (pub?.levers ?? []).map((l) => ({ ...l, value: (l.target === 'lever' ? kase.levers[l.key] : kase.inputs[l.key]) ?? l.model })), [pub, kase])
  const coc = pub && m ? m.coc[m.coc.length - 1].v - (run ? run.levers.find((l) => l.show === 'wacc')?.value ?? 0 : 0) : 0
  const mk = pub?.market.meta
  const value = r?.value ?? co.value!, rating = r?.rating ?? co.rating!, upside = r?.upside ?? co.upside!, price = r?.price ?? co.price!
  const live = useTween(value)
  const full = tab === 'overview' || tab === 'cases'
  const at = TABS.findIndex(([k]) => k === tab), next = TABS[at + 1]
  // What was typed shows at once; everything that follows from it arrives with the next run.
  const typed: Model | null = m && kase !== of ? { ...m, inputs: m.inputs.map((x) => ({ ...x, val: kase.inputs[x.key] ?? x.model })),
    drivers: m.drivers.map((g) => ({ ...g, rows: g.rows.map((d) => (d.locked ? d : { ...d, vals: d.vals.map((_, i) => (kase.drivers[d.key] ?? d.model)[i] + moved(d, i)) })) })) } : m
  const p: P | null = pub && typed ? { pub, m: typed, mine, name, setDriver, setInput } : null
  return (
    <>
      <div className={`cover${full ? '' : ' compact'}`}><div className="wrap">
        {top}
        <div className="title">
          <div><h1>{name}</h1>{tab === 'overview' && <p className="sub">{co.subtitle}</p>}</div>
          {full ? <Verdict rating={rating} upside={upside} mine={mine} /> : <p className="gist"><span className="num">{fmt.inr(value)}</span> {mine ? 'your value' : 'our value'}, against <span className="num">{fmt.price(price)}</span></p>}
        </div>
        {full ? <ValueRule price={price} value={value} model={co.value!} low={r?.low ?? co.low!} high={r?.high ?? co.high!} rangeLabel={`${r?.range_label ?? co.range_label} ${fmt.inr(r?.low ?? co.low)} to ${fmt.inr(r?.high ?? co.high)}`} wkLow={mk?.fifty_two_week_low} wkHigh={mk?.fifty_two_week_high} />
          : <CoverageRule price={price} value={value} name={name} ink="var(--cover-ink)" slim max={Math.max(1, value / price)} />}
        {tab === 'overview' ? <Docs files={pub?.files ?? {}} asof={`${co.sector}, NSE: ${co.ticker}${co.price_date ? `. Price on ${fmt.date(co.price_date)}` : ''}`} /> : <div className="pad" />}
      </div></div>
      <div className="tabs"><div className="wrap">
        <nav className="links" ref={links} aria-label={`${name} models`}>{TABS.map(([k, lab]) => <a key={k} href={`#/company/${id}${k === 'overview' ? '' : `/${k}`}`} aria-current={k === tab ? 'page' : undefined}>{lab}</a>)}</nav>
        <div className="live">
          <span><span className="num">{fmt.inr(live)}</span> <em className={`rate-${rating}`}>{fmt.rating(rating)}</em></span>
          {n > 0 && <button onClick={reset}>Undo {n === 1 ? 'your change' : `your ${n} changes`}</button>}
        </div>
        <span className="sr" aria-live="polite">{run && !busy ? `Your value is ${fmt.inr(run.result.value)}, ${fmt.rating(run.result.rating)}` : ''}</span>
      </div>
      {err && <div className="wrap"><p className="error" role="alert">{err}. The figures below are from before that change. <button onClick={() => { setErr(null); setKase(of) }}>Take it back</button></p></div>}</div>
      <main className={`wrap${busy ? ' busy' : ''}`}>
        {fatal && <p className="error" role="alert">{name} did not load: {fatal}</p>}
        {!p && !fatal && <div style={{ height: '80vh' }} aria-busy="true" />}
        {p && (tab === 'overview' ? <Overview {...p} id={id} /> : tab === 'filings' ? <Filings {...p} /> : tab === 'analysis' ? <Analysis {...p} localAi={localAi} /> : tab === 'forecast' ? <Forecast {...p} />
          : tab === 'statements' ? <Statements {...p} /> : tab === 'valuation' ? <Valuation {...p} /> : tab === 'cases' ? <Cases {...p} levers={levers} coc={coc} setLever={setLever} reset={reset} /> : tab === 'peers' ? <Peers {...p} /> : <ChecksTab {...p} />)}
        {p && next && <a className="onward" href={`#/company/${id}/${next[0]}`}><span>Next</span><strong className="num">{tab === 'overview' ? 'Start with what the company reported' : next[1]}</strong></a>}
      </main>
    </>
  )
}

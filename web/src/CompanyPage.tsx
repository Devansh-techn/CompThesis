import { useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { api, fmt, R, unit, NO_CASE, type Case, type CompanyListItem, type Driver, type Lever, type Link, type Model, type Published, type Tab, tally } from './api'
import { PriceLine, Ranges, YearBars, YearLine } from './charts'
import { Health, Minute, Outlook, SaleBox, Stairs, Worth } from './Glance'
import { MODELS } from './models'
import { CoverageRule, Key, ValueRule } from './rule'
import { Bridge, Chain, Checks, Docs, DriverTable, Heat, Inputs, Lines, Needs, Section, Slider, Table, Thesis, Trace, useTween, Verdict } from './ui'

export const TABS: [Tab, string][] = [['overview', 'Overview'], ['filings', 'Filings'], ['analysis', 'Analysis'], ['forecast', 'Forecast'], ['statements', 'Three statements'],
  ['valuation', 'DCF'], ['cases', 'Scenarios'], ['peers', 'Comparables'], ['checks', 'Checks']]
/** Banks and other lenders are valued on their net worth, not with a DCF. */
export const tabName = (t: Tab, engine?: string) => (t === 'valuation' && (engine === 'bank' || engine === 'equity') ? 'Valuation' : TABS.find(([k]) => k === t)![1])
export const isTab = (t: string): t is Tab => TABS.some(([k]) => k === t)

const modelId = (name: string) => MODELS.find((m) => m.match.includes(name))?.id ?? 'reported'
const cases = (c: Case) => Object.keys(c.levers).length + Object.keys(c.drivers).length + Object.keys(c.inputs).length
const same = (a: number, b: number) => Math.abs(a - b) < 1e-9
/** Whose figure it is: the reader's, ours, or what the fixed rules came to. */
const whose = (mine: boolean, auto?: boolean) => (mine ? 'your' : auto ? 'the rules’' : 'our')

/** A section for one model: the question it answers and its answer stand beside the working. */
function ModelSection({ link, note, children }: { link: Link; note?: ReactNode; children: ReactNode }) {
  const id = modelId(link.name)
  return <Section id={id} title={link.name} note={link.q} aside={<><p className="out">{link.out}</p>{note && <div className="more">{note}</div>}<Trace sheet={link.sheet} model={id} /></>}>{children}</Section>
}

type P = { pub: Published; m: Model; mine: boolean; name: string; setDriver: (d: Driver, i: number, v: number) => void; setInput: (k: string, v: number, model: number) => void }
const link = (m: Model, tab: Tab, n = 0) => m.chain.filter((x) => x.tab === tab)[n]
const fys = (ys: number[]) => ys.map((y) => `FY${y % 100}`)

function Filings({ pub, m }: P) {
  const all = pub.reported[0]?.sources ?? [], src = all.filter((s) => !s.fix), fixes = all.filter((s) => s.fix)
  const main = pub.reported.filter((t) => !t.title.startsWith('Note')), notes = pub.reported.filter((t) => t.title.startsWith('Note'))
  return (
    <>
      <ModelSection link={link(m, 'filings') ?? { tab: 'filings', name: 'Reported statements', q: 'What did the company report?', out: `${src.length === 1 ? 'One yearly filing' : `${src.length} yearly filings`} with the NSE`, sheet: '' }} note={<p>{pub.reported_basis}. {pub.auto ? 'Lines the company left blank are not shown.' : 'The last column shows the line of our standard layout each figure goes into.'}</p>}>
        <div>
          <h3>Where each year was copied from</h3>
          <dl className="origins narrow">{[...src].reverse().map((s) => <div key={s.year}><dt>FY{s.year % 100}</dt><dd>{s.url ? <a href={s.url} target="_blank" rel="noreferrer">{s.text}</a> : s.text}</dd></div>)}</dl>
        </div>
        {fixes.length > 0 && <div><h3>Where we corrected the filing</h3><dl className="origins narrow">{fixes.map((s) => <div key={s.text}><dt>FY{s.year % 100}</dt><dd>{s.text.replace(/^Correction to FY\d+\. /, '')} {s.url && <a href={s.url} target="_blank" rel="noreferrer">The company’s own accounts</a>}</dd></div>)}</dl></div>}
        <div><h3>{main[0].title}, as reported</h3><Table t={main[0]} /></div>
      </ModelSection>
      {main.slice(1).map((t) => <Section key={t.title} id={t.title} title={`${t.title}, as reported`} note={src.length ? `FY${src[src.length - 1].year % 100}: ${src[src.length - 1].text}` : undefined}><Table t={t} /></Section>)}
      {notes.length > 0 && <Section id="notes" title="Figures from the notes" note={pub.auto ? 'As the company splits them in its last filing.' : 'Needed to split lines the statements report as one.'}>{notes.map((t) => <div key={t.title}><h3>{t.title.replace(/^Note: ./, (x) => x.slice(6).toUpperCase())}</h3><Table t={t} /></div>)}</Section>}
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

function Forecast({ pub, m, mine, setDriver }: P) {
  const [open, setOpen] = useState(false)
  const hist = fys(m.years.slice(0, m.n_hist)), years = fys(m.years.slice(m.n_hist))
  const reasons = <button className="btn" aria-pressed={open} onClick={() => setOpen(!open)}>{open ? 'Hide every reason' : 'Show every reason'}</button>
  return (
    <>
      <Outlook m={m} ours={pub} mine={mine} auto={pub.auto} />
      <ModelSection link={link(m, 'forecast')} note={<><p><b className="blue">Underlined figures</b> are yours to change. Every statement and the value run again when you do. {pub.auto ? 'The rule’s figure' : 'Our figure'} shows when you point at a changed one.</p>{reasons}</>}>
        {m.drivers.map((g) => <div key={g.title}><h3>{g.title}</h3><DriverTable rows={g.rows} hist={hist} years={years} onSet={setDriver} open={open} /></div>)}
      </ModelSection>
      {m.segments && <Section id="build" title="Sales by business" note={pub.segment_source ? <Source text={pub.segment_source} /> : undefined}><Table t={m.segments} /></Section>}
      <Section id="effect" title="What the assumptions produce" note="Bars and lines in reported and forecast years. Change a figure above and yours turn coral, with the first ones marked beside them."><Charts pub={pub} m={m} only={[0, 1]} /></Section>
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
  const links = m.chain.filter((x) => x.tab === 'valuation'), bank = m.engine === 'bank' || m.engine === 'equity'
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
      <Section id="bridge" title="From business to share" note={m.engine === 'equity' ? `In ${unit()}. Net worth, plus the worth today of every future year’s profit above what shareholders ask for.` : bank ? `In ${unit()}. Book value, plus the profit earned above the cost of equity, plus the subsidiaries.` : `In ${unit()}. The business belongs to lenders first, then to shareholders.`}>
        <Bridge rows={m.bridge} />
        <div className="two"><div><h3>To one share, on the price date</h3><Lines rows={[...m.fixed, ...(m.result.value == null ? [] : [{ label: 'Value of one share', v: m.result.value, f: 'r2', total: true }])]} /></div>{m.multiples && <div><h3>{m.multiples.title}</h3><Table t={m.multiples} head="Multiple" /></div>}</div>
      </Section>
    </>
  )
}

const say = (l: Lever, coc: number) => (l.show === 'pp' ? fmt.pp(l.value) : l.show === 'pp2' ? fmt.pp(l.value, 2) : l.show === 'wacc' ? fmt.pct(coc + l.value, 2) : l.show === 'y0' ? `${l.value} years` : fmt.by(l.show, l.value))

function Cases({ pub, m, mine, name, levers, coc, setLever, reset }: P & { levers: Lever[]; coc: number; setLever: (l: Lever, v: number) => void; reset: () => void }) {
  const links = m.chain.filter((x) => x.tab === 'cases'), r = m.result, shown = useTween(r.value ?? 0), auto = pub.auto
  const sc = m.scenarios ? [...m.scenarios].sort((a, b) => a.value - b.value) : null
  return (
    <>
      <ModelSection link={links[0]}>
        <div className="whatif">
          <div className="sliders">{levers.map((l) => <Slider key={l.key} l={l} text={say(l, coc)} onChange={(v) => setLever(l, v)} />)}</div>
          <div className="result">
            <span>With {whose(mine, auto)} assumptions</span>
            <strong className="num">{r.value == null ? 'None' : fmt.inr(shown)}</strong>
            {r.value == null && <p className="note">{m.reason}</p>}
            <dl className="pairs">
              <dt>Against the price</dt><dd className={(r.upside ?? 0) < 0 ? 'neg' : 'pos'}>{fmt.pct(r.upside)}</dd>
              {pub.result.value != null && <><dt>Against {whose(false, auto)} value</dt><dd>{mine && r.value != null ? `${r.value >= pub.result.value ? '+' : ''}${fmt.pct(r.value / pub.result.value - 1)}` : 'same'}</dd></>}
              {r.rating && <><dt>Rating</dt><dd className={`rate-${r.rating}`}>{fmt.rating(r.rating)}</dd></>}
            </dl>
            <button className="btn" onClick={reset} disabled={!mine}>Back to {auto ? 'the rules' : 'our model'}</button>
          </div>
        </div>
      </ModelSection>
      {sc && r.price != null && <Section id="scen" title={mine ? 'Bear, base and bull, from your case' : 'Bear, base and bull'} note="Each case runs the whole model again with the changes shown, on top of the figures in use now." aside={<Key items={[['solid', 'Value'], ['hatch', 'What the price asks beyond it']]} />}>
        <div className="scen">{sc.map((s) => (
          <div key={s.name}>
            <div className="scen-name"><strong>{s.name}</strong><span>{s.growth === 0 && s.cogs === 0 && s.wacc === 0 && s.g === 0 ? 'The figures in use' : [s.growth && `growth ${fmt.pp(s.growth)}`, s.cogs && `${auto ? 'running costs' : 'cost of goods'} ${fmt.pp(s.cogs)}`, s.wacc && `cost of capital ${fmt.pp(s.wacc)}`, s.g && `growth for ever ${fmt.pp(s.g)}`].filter(Boolean).join(', ').replace(/^./, (x) => x.toUpperCase())}</span></div>
            <CoverageRule price={r.price!} value={Math.max(s.value, 0)} name={`${name}, ${s.name}`} max={Math.max(1, ...sc.map((x) => x.value / r.price!))} />
            <div className="scen-fig"><span className="num">{fmt.inr(s.value)}</span><span>{fmt.pct(s.upside)}, weight {fmt.pct(s.p, 0)}</span></div>
          </div>))}
        </div>
        {r.weighted != null && <p className="body">{auto ? 'Weighted one half for the base and a quarter for each of the others, the shares come to' : 'Weighted by how likely we think each case is, the shares are worth'} {fmt.inr(r.weighted)}.</p>}
      </Section>}
      <Section id="sens" title="Value at each pair of assumptions" note={`In ${R()} a share. The outlined cell is the figure in use. The deeper the coral, the further below the ${fmt.price(r.price)} price; teal is above it.`}>
        {m.grids.map((g) => <Heat key={g.id} h={g} price={r.price ?? 1} />)}
      </Section>
      {links[1] ? <ModelSection link={links[1]}><Needs items={m.needs} /></ModelSection> : <Section id="reverse" title="What the price needs" note="The model run backwards, one assumption at a time."><Needs items={m.needs} /></Section>}
    </>
  )
}

function Peers({ pub, m, mine, name }: P) {
  const l = link(m, 'peers')
  if (!m.peers && pub.auto) return <Section id="peers" title={l.name} note={l.q}><p className="lead">There are too few companies like it to compare.</p><p className="body">The NSE names an industry only for its 750 largest companies, and at least three in the same one are needed. {name} rests on its own figures.</p></Section>
  if (!m.peers) return <Section id="peers" title={l.name} note={l.q}><p className="lead">Rivals have not been worked through for {name} yet.</p><p className="body">Its value rests on its own cash flows. See <a href="#/company/asian_paints/peers">Asian Paints</a> or <a href="#/company/hdfc_bank/peers">HDFC Bank</a> for how this model looks when it is built.</p></Section>
  const p = m.peers
  return (
    <>
      <ModelSection link={l}>
        {p.implied.length > 0 && m.result.value != null && m.result.price != null && <Ranges rows={p.implied} value={m.result.value} price={m.result.price} mine={mine} auto={pub.auto} />}
        {p.implied.length > 0 && <p className="body">{pub.auto ? 'Bars run across the middle half of the group, with the middle company marked. This says what the market pays for companies of its kind. It does not say the market is right.' : 'Bars run from the cheapest rival to the dearest, with the middle one marked. This says what the market pays for similar businesses. It does not say the market is right, so it informs the rating and does not set it.'}</p>}
        <div><h3>The figures</h3><Table t={{ title: 'Rivals', cols: p.cols, fs: p.fs, fc: null, rows: p.rows }} head="Company" /></div>
      </ModelSection>
      <Section id="peer-src" title="How the figures were made"><p className="body small">{p.note}</p>
        {p.sources.length > 0 && <dl className="origins narrow">{p.sources.map((s) => <div key={s.name}><dt>{s.url ? <a href={s.url} target="_blank" rel="noreferrer">{s.name}</a> : s.name}</dt><dd>{s.note || 'Taken from the linked filing as it stands.'}</dd></div>)}</dl>}
      </Section>
    </>
  )
}

function ChecksTab({ pub, m, mine }: P) {
  const r = m.result
  if (m.engine === 'none') return <Section id="checks" title="Checks on the filings" note="Totals the company printed, held against each other."><Checks items={m.checks} /></Section>
  return (
    <>
      <ModelSection link={link(m, 'checks')} note={mine ? <p>These are the checks on your case.</p> : undefined}><Checks items={m.checks} /></ModelSection>
      {pub.auto ? <Section id="rule" title="Why there is no rating"><p className="lead">A rating is a judgement, and nobody has judged this company.</p><p className="body">The rules turned its filings into a model. They have not read its annual report, met its rivals or followed its news. <a href="#/models/rules">What the rules are</a></p></Section> : <Section id="rule" title="How the rating is set" note="One rule for every company we research.">
        <p className="lead">{mine ? 'Your' : 'Our'} value of {fmt.inr(r.value)} is {fmt.pct(Math.abs(r.upside ?? 0))} {(r.upside ?? 0) < 0 ? 'below' : 'above'} the price of {fmt.price(r.price)}, so the rating is {fmt.rating(r.rating)}.</p>
        <p className="body">Buy needs a value at least 15% above the price. Sell means at least 10% below it. Anything between is Hold.</p>
      </Section>}
      <Section id="limits" title="What this model leaves out"><ul className="risks">{[...(m.caveats ?? []), ...m.limits].map((x) => <li key={x}>{x}</li>)}</ul></Section>
    </>
  )
}

const COUNT = ['No', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten']
function Overview({ pub, m, mine, name, id }: P & { id: string }) {
  const c = pub.content, auto = pub.auto, p = m.place, g = pub.glance, r = m.result, needs = m.needs.filter((x) => !(m.sale && x.f === 'x0'))
  return (
    <>
      {g && <Minute g={g} name={name} />}
      {m.bridge.length > 0 && <Worth m={m} id={id} mine={mine} auto={auto} excel={pub.files.model} pdf={pub.files.onepager} />}
      {g?.hundred && <Stairs h={g.hundred} />}
      {!!g?.health.length && <Health items={g.health} />}
      {!auto && !!c.thesis?.length && <Section id="thesis" title="Why we say so" note={mine ? 'Written for our own figures. It does not follow your changes.' : undefined}><Thesis headline={c.headline} points={c.thesis} /></Section>}
      {needs.length > 0 && <Section id="needs" title="What the price needs" note={`The model run backwards. Change one assumption until ${whose(mine, auto)} value equals the price, and this is where it lands.`}>
        {auto && !mine && c.headline && <p className="lead">{c.headline}</p>}<Needs items={needs} /></Section>}
      {m.sale && r.value != null && r.price != null && <SaleBox key={mine ? 'mine' : 'ours'} s={m.sale} price={r.price} value={r.value} mine={mine} auto={auto} />}
      {m.chain.length > 0 && <Section id="chain" title={r.value == null ? 'How the model runs' : `How ${mine ? 'you' : auto ? 'the rules' : 'we'} get to ${fmt.inr(r.value)}`} note={`${COUNT[m.chain.length] ?? m.chain.length} models, each feeding the next. Open any of them to see the working and change it.`}><Chain links={m.chain} id={id} /></Section>}
      {auto && (m.engine !== 'none' || !!m.caveats?.length) && <Section id="read-first" title="Before you rely on it" note={<><a href="#/models/rules">What the rules are</a></>}>
        <p className="lead">{m.engine === 'none' ? 'Rules read these filings. Nobody has reviewed them.' : 'Rules built this model from the company’s filings. Nobody has reviewed it, so it carries no rating.'}</p>
        {!!m.caveats?.length && <ul className="risks">{m.caveats.map((x) => <li key={x}>{x}</li>)}</ul>}
        {p && r.value != null && <p className="body">The rules find {fmt.pct(r.value / r.price!, 0)} of the price here, and {fmt.pct(p.middle, 0)} for the company in the middle. {p.below >= 0.5 ? `That is more than for ${fmt.pct(p.below, 0)}` : `That is less than for ${fmt.pct(1 - p.below, 0)}`} of the {fmt.num(p.n)} companies they can value.</p>}
      </Section>}
      {!auto && <Section id="risks" title="What could prove us wrong">
        <div className="two"><div><h3>The shares could be worth more</h3><ul className="risks">{c.risks_upside?.map((x) => <li key={x}>{x}</li>)}</ul></div>
          <div><h3>They could be worth less</h3><ul className="risks">{c.risks_downside?.map((x) => <li key={x}>{x}</li>)}</ul></div></div>
        {!!c.monitorables?.length && <div><h3>What to watch</h3><ul className="risks">{c.monitorables.map((x) => <li key={x}>{x}</li>)}</ul></div>}
      </Section>}
      {!!pub.market.prices?.length && <Section id="price" title="The market so far" note={pub.market.source ?? 'Daily closes from Yahoo Finance, both starting at 100.'}><PriceLine prices={pub.market.prices} name={auto ? pub.ticker : name} idx={pub.market.index} /></Section>}
    </>
  )
}

/** The band across the top when there is no value to draw: the price, and the reason in plain words. */
function NoValue({ price, reason, date, links, floor }: { price: number | null; reason?: string | null; date?: string | null; links?: { text: string; url: string }[]; floor?: { value: number; fy: string; note: string } | null }) {
  return <div className={`no-value${floor ? ' with-floor' : ''}`}>
    <div className="figs">{price != null && <p><strong className="num">{fmt.price(price)}</strong><span>Price{date ? ` on ${fmt.date(date)}` : ''}</span></p>}
      {floor && <p><strong className="num">{fmt.price(floor.value)}</strong><span>Net worth a share, {floor.fy}</span></p>}</div><p className="why">{reason}</p>
    {floor && <p className="note">{floor.note}</p>}
    {!!links?.length && <p className="elsewhere">{links.map((l, i) => <span key={l.url}>{i > 0 && ' · '}<a href={l.url} target="_blank" rel="noopener noreferrer">{l.text}</a></span>)}</p>}</div>
}

// A first visit opens this once; after that it stays shut unless asked for.
function Guide({ auto }: { auto: boolean }) {
  const [open] = useState(() => { try { const seen = localStorage.getItem('ct-guide'); localStorage.setItem('ct-guide', '1'); return !seen } catch { return false } })
  return (
    <details className="guide" open={open}>
      <summary>How to read this page</summary>
      <dl>
        <div><dt>Value and price</dt><dd>The value is what one share is worth if the company keeps doing what its filings show. The price is what the market paid on the date shown. The gap between them is the story.</dd></div>
        <div><dt>Rating</dt><dd>It compares the two. A value well above the price reads as cheap, well below as dear. {auto ? 'This page is valued by fixed rules from the filings, so treat it as a first look.' : 'This page was modelled by hand, with each assumption written down.'}</dd></div>
        <div><dt>The range</dt><dd>No one knows the future, so the bar shows the value under a gloomier and a brighter set of assumptions.</dd></div>
        <div><dt>The tabs</dt><dd>Read them left to right: what the company reported, the forecast built on it, the valuation, then the cases where you can move the assumptions yourself.</dd></div>
        <div><dt>Downloads</dt><dd>The Excel file holds every formula, so you can check any number. The PDF is a one-page summary.</dd></div>
      </dl>
    </details>
  )
}

export function CompanyPage({ id, tab, co, top, localAi }: { id: string; tab: Tab; co: CompanyListItem; top: ReactNode; localAi: boolean }) {
  const [pub, setPub] = useState<Published | null>(null)
  useEffect(() => { tally('open', id) }, [id])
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
  const coc = pub && m?.coc.length ? m.coc[m.coc.length - 1].v - (run ? run.levers.find((l) => l.show === 'wacc')?.value ?? 0 : 0) : 0
  const mk = pub?.market.meta
  const auto = !!(pub?.auto ?? co.auto), value = r ? r.value : co.value ?? null, rating = r ? r.rating : co.rating ?? null, price = r ? r.price : co.price ?? null
  const upside = value != null && price ? value / price - 1 : null
  const live = useTween(value ?? 0), drawn = value != null && price != null
  const tabs = TABS.filter(([k]) => m?.engine !== 'none' || k === 'overview' || (k === 'filings' && !!pub?.reported.length) || (k === 'checks' && m.checks.length > 0))
  const full = tab === 'overview' || tab === 'cases'
  const next = tabs[tabs.findIndex(([k]) => k === tab) + 1]
  // What was typed shows at once; everything that follows from it arrives with the next run.
  const typed: Model | null = m && kase !== of ? { ...m, inputs: m.inputs.map((x) => ({ ...x, val: kase.inputs[x.key] ?? x.model })),
    drivers: m.drivers.map((g) => ({ ...g, rows: g.rows.map((d) => (d.locked ? d : { ...d, vals: d.vals.map((_, i) => (kase.drivers[d.key] ?? d.model)[i] + moved(d, i)) })) })) } : m
  const p: P | null = pub && typed ? { pub, m: typed, mine, name, setDriver, setInput } : null
  return (
    <>
      <div className={`cover${full ? '' : ' compact'}`}><div className="wrap">
        {top}
        <div className="title">
          <div><h1>{name}</h1>{tab === 'overview' && <p className="sub">{co.subtitle ?? (auto ? `${co.ticker}${co.sector ? `, ${co.sector}` : ''}` : '')}</p>}</div>
          {full ? drawn && <Verdict rating={rating} upside={upside!} mine={mine} auto={auto} warned={tab === 'overview' && !!pub} /> : drawn ? <p className="gist"><span className="num">{fmt.inr(value)}</span> {mine ? 'your value' : auto ? 'by rule' : 'our value'}, against <span className="num">{fmt.price(price)}</span></p> : price != null && <p className="gist"><span className="num">{fmt.price(price)}</span> price</p>}
        </div>
        {!drawn ? full && (m || co.price == null ? <NoValue price={price} reason={m?.reason ?? pub?.reason} date={co.price_date} links={pub?.elsewhere} floor={pub?.floor} /> : <div style={{ height: 180 }} />)
          : full ? <ValueRule price={price} value={value} model={pub?.result.value ?? co.value ?? value} auto={auto} low={r?.low ?? co.low} high={r?.high ?? co.high} rangeLabel={r?.low != null || co.low != null ? `${r?.range_label ?? co.range_label} ${fmt.inr(r?.low ?? co.low)} to ${fmt.inr(r?.high ?? co.high)}` : ''} wkLow={mk?.fifty_two_week_low} wkHigh={mk?.fifty_two_week_high} />
          : <CoverageRule price={price} value={value} name={name} ink="var(--cover-ink)" slim max={Math.max(1, value / price)} />}
        {tab === 'overview' ? <Docs files={pub?.files ?? {}} auto={auto} asof={auto ? (co.price_date && drawn ? `Price on ${fmt.date(co.price_date)}` : '') : `${co.sector}, NSE: ${co.ticker}${co.price_date ? `. Price on ${fmt.date(co.price_date)}` : ''}`} /> : <div className="pad" />}
      </div></div>
      <div className="tabs"><div className="wrap">
        <nav className="links" ref={links} aria-label={`${name} models`}>{tabs.map(([k, lab]) => <a key={k} href={`#/company/${id}${k === 'overview' ? '' : `/${k}`}`} aria-current={k === tab ? 'page' : undefined}>{k === 'valuation' ? tabName(k, m?.engine) : lab}</a>)}</nav>
        <div className="live">
          {m?.engine !== 'none' && (m || co.value != null) && <span><span className="num">{value == null ? 'No value' : fmt.inr(live)}</span>{rating && <> <em className={`rate-${rating}`}>{fmt.rating(rating)}</em></>}</span>}
          {n > 0 && <button onClick={reset}>Undo {n === 1 ? 'your change' : `your ${n} changes`}</button>}
        </div>
        <span className="sr" aria-live="polite">{run && !busy ? run.result.value == null ? 'With your figures there is no value' : `Your value is ${fmt.inr(run.result.value)}${run.result.rating ? `, ${fmt.rating(run.result.rating)}` : ''}` : ''}</span>
      </div>
      {err && <div className="wrap"><p className="error" role="alert">{err}. The figures below are from before that change. <button onClick={() => { setErr(null); setKase(of) }}>Take it back</button></p></div>}</div>
      <main className={`wrap${busy ? ' busy' : ''}`}>
        {fatal && <p className="error" role="alert">{name} did not load: {fatal}</p>}
        {!p && !fatal && <div style={{ height: '80vh' }} aria-busy="true" />}
        {p && tab === 'overview' && drawn && <Guide auto={auto} />}
        {p && (tab === 'overview' ? <Overview {...p} id={id} /> : tab === 'filings' ? (pub?.reported.length ? <Filings {...p} /> : null) : tab === 'analysis' ? <Analysis {...p} localAi={localAi} /> : tab === 'forecast' ? <Forecast {...p} />
          : tab === 'statements' ? <Statements {...p} /> : tab === 'valuation' ? <Valuation {...p} /> : tab === 'cases' ? <Cases {...p} levers={levers} coc={coc} setLever={setLever} reset={reset} /> : tab === 'peers' ? <Peers {...p} /> : <ChecksTab {...p} />)}
        {p && next && <a className="onward" href={`#/company/${id}/${next[0]}`}><span>Next</span><strong className="num">{tab === 'overview' ? 'Start with what the company reported' : tabName(next[0], m?.engine)}</strong></a>}
      </main>
    </>
  )
}

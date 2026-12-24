import { useEffect, useId, useRef, useState, type CSSProperties } from 'react'
import { fmt, R, U, unit, type Ask, type GlanceT, type Hundred, type Mini, type Model, type Sale } from './api'
import { YearBars } from './charts'
import { Hatch, Key } from './rule'
import { Section, useTween, useWidth } from './ui'

const fy = (y: number) => `FY${String(y % 100).padStart(2, '0')}`
const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches

/** True once the element has come into view, so a drawing plays when it can be seen and only once. */
function useSeen<T extends Element>() {
  const ref = useRef<T>(null), [seen, setSeen] = useState(calm)
  useEffect(() => {
    if (seen || !ref.current) return
    const io = new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) { setSeen(true); io.disconnect() } }, { threshold: 0.2 })
    io.observe(ref.current)
    return () => io.disconnect()
  }, [seen])
  return [ref, seen] as const
}

/* ---------------------------------------------------------------- the minute */
const HH = 132, FOOT = 26

/** One small yearly chart. What it owes is hatched and what it holds is solid, as everywhere else. */
function Small({ m }: { m: Mini }) {
  const [ref, W] = useWidth<HTMLElement>()
  const [on, setOn] = useState<number | null>(null)
  const [box, seen] = useSeen<HTMLDivElement>()
  const id = useId(), n = m.years.length, i = on ?? n - 1, owes = m.key === 'debt'
  const all = [...m.vals, ...(m.other ?? [])].map((v) => v ?? 0), hi = Math.max(0, ...all), lo = Math.min(0, ...all), span = hi - lo || 1
  const bw = Math.min(W / n, 160), y = (v: number) => 6 + (HH - FOOT - 6) * (1 - (v - lo) / span)
  const read = (v: number | null | undefined) => (v == null ? 'not filed' : m.f[0] === 'p' ? fmt.by(m.f, v) : `${v < 0 ? '\u2212' : ''}${R()}${fmt.num(Math.abs(v), Math.abs(v) < 100 ? 1 : 0)} ${U()}`)
  const bar = (v: number | null | undefined, x: number, w: number, k: number, fill: string, line?: string) => v == null ? null
    : <rect key={`${k}${fill}`} x={x} y={Math.min(y(v), y(0))} width={w} height={Math.max(1, Math.abs(y(0) - y(v)))} fill={fill} stroke={line} className="grow" style={{ '--i': k, transformOrigin: `0 ${y(0)}px` } as CSSProperties} />
  const xs = m.vals.map((_, k) => bw * (k + 0.5)), pts = m.vals.map((v, k) => (v == null ? null : `${xs[k]} ${y(v)}`)).filter(Boolean)
  return (
    <figure ref={ref} className="small">
      <figcaption><h3>{m.title}</h3><p className="num">{read(m.vals[i])}<span>{fy(m.years[i])}</span></p></figcaption>
      <div ref={box} className={seen ? 'seen' : ''}>
        <svg className="chart" width={W} height={HH} role="img" aria-label={`${m.title}: ${m.years.map((q, k) => `${fy(q)} ${read(m.vals[k])}`).join(', ')}`} onPointerLeave={() => setOn(null)}>
          <defs><Hatch id={id} color="var(--data)" gap={5} weight={0.5} /></defs>
          {W > 0 && <>
            {m.kind === 'line' ? <><path d={`M${pts.join('L')}`} fill="none" stroke="var(--data)" strokeWidth="2" />{m.vals.map((v, k) => v != null && <circle key={k} cx={xs[k]} cy={y(v)} r={k === i ? 5 : 3.5} fill="var(--data)" stroke="var(--ground)" strokeWidth="2" />)}</>
              : m.years.map((_, k) => m.other ? [bar(m.vals[k], bw * k + bw * 0.12, bw * 0.36, k, owes ? `url(#${id})` : 'var(--data)', owes ? 'var(--data)' : undefined), bar(m.other[k], bw * k + bw * 0.5, bw * 0.36, k, owes ? 'var(--data)' : 'var(--data-2)')]
                : bar(m.vals[k], bw * k + bw * 0.12, bw * 0.74, k, 'var(--data)'))}
            <path d={`M0 ${y(0)}H${bw * n}`} stroke="var(--line-strong)" />
            {m.breaks?.map((y0) => m.years.indexOf(y0)).filter((k) => k > 0).map((k) => <path key={k} d={`M${bw * k} 0V${HH - FOOT + 6}`} stroke="var(--ink-3)" strokeDasharray="3 4" />)}
            {m.years.map((q, k) => <g key={q} onPointerEnter={() => setOn(k)}><rect x={bw * k} y="0" width={bw} height={HH} fill="transparent" /><text x={bw * (k + 0.49)} y={HH - 5} textAnchor="middle" className={k === i ? 'on' : ''}>{fy(q)}</text></g>)}
          </>}
        </svg>
      </div>
      <p className="said">{m.line}</p>
      {m.why && <p className="why">{m.why}</p>}
      {m.other && m.names && <Key items={owes ? [['hatch', m.names[0]], ['solid', m.names[1]]] : [['solid', m.names[0]], ['pale', m.names[1]]]} />}
    </figure>
  )
}

export function Minute({ g, name }: { g: GlanceT; name: string }) {
  const max = Math.max(...g.mix.map((x) => x.share))
  return (
    <Section id="minute" title="In one minute" note={`${name}, from the figures it filed. In ${unit()}. Choose a year to read it.`}>
      <div className="minute">{g.minute.map((m) => <Small key={m.key} m={m} />)}</div>
      {g.mix.length > 0 && <div><h3>Where its sales come from, {fy(g.mix_year)}</h3>
        <ul className="mix">{g.mix.map((x) => <li key={x.label}><span>{x.label}</span><i aria-hidden="true"><b style={{ width: `${(x.share / max) * 100}%` }} /></i><span className="num">{fmt.pct(x.share, 0)}</span></li>)}</ul></div>}
    </Section>
  )
}

/* ---------------------------------------------------------------- every ₹100 */
const rs = (x: number) => `${x < 0 ? '\u2212' : ''}${R()}${Math.abs(x) >= 9.95 || Math.abs(x) < 0.05 ? Math.abs(x).toFixed(0) : Math.abs(x).toFixed(1)}`

/** ₹100 walks down the stairs: each cost takes its step, and what reaches the floor is profit. */
export function Stairs({ h }: { h: Hundred }) {
  const [ref, seen] = useSeen<HTMLDivElement>()
  const steps = h.parts.reduce<{ left: number; rows: { key: string; label: string; from: number; to: number; now: number; then: number | null }[] }>((s, p) => ({ left: s.left - p.now, rows: [...s.rows, { ...p, from: s.left, to: s.left - p.now }] }), { left: 100, rows: [] }).rows
  const low = Math.min(0, h.profit), at = (v: number) => ((v - low) / (100 - low)) * 100
  const good = h.profit >= 0, was = h.profit_then, two = h.first != null
  const lead = good ? `${rs(h.profit)} of every ${R()}100 it took in was left as profit in ${fy(h.year)}.` : `It spent ${rs(100 - h.profit)} for every ${R()}100 it took in during ${fy(h.year)}.`
  const before = was == null || h.first == null ? '' : was < 0 ? ` In\u00a0${fy(h.first)} it spent ${rs(100 - was)}.` : ` In\u00a0${fy(h.first)} it was ${rs(was)}.`
  return (
    <Section id="hundred" title={`Where each ${R()}100 goes`} note={h.word === 'sales' && h.from_sales < 99 ? `${rs(h.from_sales)} of it came from selling, the rest from other income.` : 'Everything that came in, and what it was spent on.'}>
      <p className="lead">{lead}{before}</p>
      <div ref={ref} className={`stairs${seen ? ' seen' : ''}${two ? '' : ' one'}`} role="table" aria-label={`Where each ${R()}100 went, ${fy(h.year)}${two ? ` and ${fy(h.first!)}` : ''}`}>
        <div role="row" className="head"><span role="columnheader">Out of {R()}100</span><span role="columnheader" className="sr">Drawing</span><span role="columnheader">{fy(h.year)}</span>{two && <span role="columnheader">{fy(h.first!)}</span>}</div>
        <div role="row" className="in"><span role="cell">Came in</span><i role="cell" aria-hidden="true"><b style={{ left: `${at(0)}%`, width: `${at(100) - at(0)}%` }} /></i><span role="cell">{R()}100</span>{two && <span role="cell">{R()}100</span>}</div>
        {steps.map((s, k) => <div role="row" key={s.key}><span role="cell">{s.label}</span><i role="cell" aria-hidden="true"><b style={{ left: `${at(Math.min(s.from, s.to))}%`, width: `${Math.abs(at(s.from) - at(s.to))}%`, '--i': k } as CSSProperties} /></i><span role="cell">{rs(s.now)}</span>{two && <span role="cell">{s.then == null ? '–' : rs(s.then)}</span>}</div>)}
        <div role="row" className={good ? 'out' : 'out loss'}><span role="cell">{good ? 'Left as profit' : 'Short'}</span><i role="cell" aria-hidden="true"><b style={{ left: `${at(Math.min(0, h.profit))}%`, width: `${Math.abs(at(h.profit) - at(0))}%`, '--i': steps.length } as CSSProperties} /></i><span role="cell">{rs(good ? h.profit : -h.profit)}</span>{two && <span role="cell">{was == null ? '–' : rs(was)}</span>}</div>
      </div>
    </Section>
  )
}

/* ---------------------------------------------------------------- yes or no */
const WORDS = ['none', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine']
export function Health({ items }: { items: Ask[] }) {
  const n = items.length, miss = items.filter((x) => !x.ok).map((x) => x.short), yes = n - miss.length
  const list = miss.length > 1 ? `${miss.slice(0, -1).join(', ')} and ${miss[miss.length - 1]}` : miss[0]
  return (
    <Section id="health" title="Is it in good shape?" note="Each question has one fixed rule, the same for every company. Open a line to see it. They are not added into a score, because they do not weigh the same.">
      <p className="lead">{yes === n ? `Yes to all ${WORDS[n]}.` : yes === 0 ? `No to all ${WORDS[n]}.` : `Yes to ${WORDS[yes]} of ${WORDS[n]}. It falls short on ${list}.`}</p>
      <div className="asks">{items.map((x) => (
        <details key={x.q} className={x.ok ? 'yes' : 'no'}>
          <summary><span className="num">{x.ok ? 'Yes' : 'No'}</span><span><strong>{x.q}</strong><span>{x.a}</span></span></summary>
          <p>{x.rule}</p>
        </details>))}
      </div>
    </Section>
  )
}

/* ---------------------------------------------------------------- one, three and five years out */
const AHEAD: Record<number, string> = { 1: 'Next year', 3: 'In 3 years', 5: 'In 5 years' }
export function Outlook({ m, ours, mine, auto }: { m: Model; ours: Model; mine: boolean; auto?: boolean }) {
  const [at, setAt] = useState(0), o = m.outlook, r = o?.rows[at], r0 = ours.outlook?.rows[at]
  if (!o || !r) return null
  const who = mine ? 'You expect' : auto ? 'The rules expect' : 'We expect', what = r.label.charAt(0).toLowerCase() + r.label.slice(1), end = o.years[o.years.length - 1], past = r.past[r.past.length - 1]
  const dir = (g: number) => (Math.abs(g) < 0.0005 ? 'stay where it is' : `${g > 0 ? 'grow' : 'shrink'} ${fmt.pct(Math.abs(g))} a year`)
  return (
    <Section id="outlook" title="Where it is heading" note={`Up to ${fy(end)}, beside what it did before. It follows every assumption below, so change one and watch this move.`}>
      <div className="pick" role="group" aria-label="Show">{o.rows.map((x, i) => <button key={x.label} aria-pressed={i === at} onClick={() => setAt(i)}>{x.label}</button>)}</div>
      <p className="lead">{r.ahead == null ? `${who} ${what} to end in a loss by ${fy(end)}.` : `${who} ${what} to ${dir(r.ahead)}.`}{past ? ` Over the last ${past.n === 1 ? 'year' : `${past.n} years`} ${what === 'sales' || what === 'loans' ? 'they' : 'it'} ${past.g >= 0 ? 'grew' : 'shrank'} ${fmt.pct(Math.abs(past.g))}${past.n === 1 ? '' : ' a year'}.` : ''}</p>
      <div className="ahead">{r.steps.map((s) => <div key={s.n}><span>{AHEAD[s.n]}, {fy(s.year)}</span><strong className="num">{s.v != null && s.v < 0 ? '\u2212' : ''}{R()}{fmt.num(Math.abs(s.v ?? 0))}<small> {U()}</small></strong><span>{s.change == null ? '' : `${s.change >= 0 ? '+' : ''}${fmt.pct(s.change)} on ${fy(o.years[o.n_hist - 1])}`}</span></div>)}</div>
      <YearBars title={r.label} years={o.years} vals={r.vals} ours={r0?.vals} f="n0" nHist={o.n_hist} />
      {r.past.length > 1 && <p className="note">Growth a year so far: {r.past.map((x) => `${x.n === 1 ? 'last year' : `last ${x.n} years`} ${x.g >= 0 ? '+' : ''}${fmt.pct(x.g)}`).join(', ')}.</p>}
    </Section>
  )
}

/* ---------------------------------------------------------------- sold in ten years */
const times = (n: number) => `${n < 10 ? n.toFixed(1).replace(/\.0$/, '') : n.toFixed(0)}×`

/** What a share is worth if someone buys the whole business later on. The model never sells; this shows what a sale would add. */
export function SaleBox({ s, price, value, mine, auto }: { s: Sale; price: number; value: number; mine: boolean; auto?: boolean }) {
  const [n, setN] = useState<number | null>(null)
  const own = Math.max(s.own, 0), at = n ?? own, worth = s.held + s.each * at, shown = useTween(worth, 260), marks = [s.own > 0 ? own : null, s.need, s.now].filter((x): x is number => x != null)
  const max = Math.min(120, Math.max(40, Math.ceil((Math.max(...marks.filter((x) => x <= 110), own) * 1.15) / 10) * 10))
  const id = useId(), who = mine ? 'your model' : auto ? 'the rules' : 'our model', years = `in ${fy(s.year)}`
  const [ref, W] = useWidth<HTMLDivElement>()
  const top = Math.max(price, s.held + s.each * Math.min(max, Math.max(at, s.need ?? 0)), value) * 1.04, x = (v: number) => (Math.max(0, v) / top) * W
  const a = x(s.held), b = x(shown), part = worth > 0 && s.held >= 0 ? (s.each * at) / worth : null, gap = worth / price - 1
  const picks = ([[own, mine ? 'As your model ends' : auto ? 'As the rules end' : 'As our model ends'], [s.need, 'What the price needs'], [s.now, 'What it costs today']] as [number | null, string][]).filter((q): q is [number, string] => q[0] != null && q[0] > 0 && q[0] <= max)
  const same = Math.abs(at - own) < 0.05
  return (
    <Section id="sale" title="What if someone buys it later?" note={`The model runs on for ever and never sells. Many valuations end with a sale instead. This shows how much of an answer that sale can make up. It changes nothing in the model.`}>
      <div className="deal">
        <div>
          <label htmlFor={id}>The whole business is sold {years} for <strong>{times(at)} its yearly profit</strong></label>
          <input id={id} className="tag" type="range" min={0} max={max} step={0.5} value={at} style={{ '--p': `${(at / max) * 100}%` } as CSSProperties} aria-valuetext={`${times(at)} profit, ${fmt.inr(worth)} a share`} onChange={(e) => setN(parseFloat(e.target.value))} />
          <div className="picks">{picks.map(([v, lab]) => <button key={lab} aria-pressed={Math.abs(at - v) < 0.05} onClick={() => setN(v)}><span className="num">{times(v)}</span>{lab}</button>)}</div>
        </div>
        <div className="result"><span>{same ? `Same as ${who}` : 'A share is then worth'}</span><strong className="num">{fmt.inr(Math.abs(shown) < 0.005 ? 0 : shown)}</strong><p>{fmt.pct(Math.abs(gap))} {gap < 0 ? 'below' : 'above'} the price of {fmt.price(price)}</p></div>
      </div>
      <div ref={ref}>
        <svg className="chart" width={W} height="92" role="img" aria-label={`${fmt.inr(s.held)} from the cash before the sale, ${fmt.inr(s.each * at)} from the sale, against a price of ${fmt.price(price)}`}>
          <defs><Hatch id={`${id}h`} color="var(--data)" gap={6} weight={0.5} /></defs>
          {W > 0 && <>
            <rect x="0" y="22" width={a} height="40" fill="var(--data)" /><rect x={a + 0.5} y="22.5" width={Math.max(0, b - a - 1)} height="39" fill={`url(#${id}h)`} stroke="var(--data)" />
            <path d={`M${x(price)} 14V72`} stroke="var(--ink)" strokeWidth="1.5" strokeDasharray="4 3" /><text className="on" x={x(price)} y="88" textAnchor={x(price) > W - 90 ? 'end' : x(price) < 60 ? 'start' : 'middle'}>Price {fmt.price(price)}</text>
          </>}
        </svg>
        <Key items={[['solid', `Cash until ${fy(s.year)}${s.kind === 'firm' ? ', after debt' : ''}`], ['hatch', 'The sale']]} />
      </div>
      <p className="body">{part == null ? `The cash before ${fy(s.year)} does not cover what it owes, so the whole answer is the sale.` : `${fmt.pct(Math.min(1, part), 0)} of this answer is the sale.`} {s.kind === 'firm' ? `Profit is after tax and before interest, ${R()}${fmt.num(s.profit)} ${U()} ${years}.` : `Net profit is ${R()}${fmt.num(s.profit)} ${U()} ${years}.`} Nobody can know what a buyer will pay then.</p>
    </Section>
  )
}

/* ---------------------------------------------------------------- the DCF, on the first page */
const PARTS: [RegExp, string, string][] = [[/^Cash flows/, 'solid', 'The next five years'], [/^Net worth today/, 'solid', 'Net worth today'], [/^Profit beyond/, 'pale', 'Extra profit, next five years'], [/^Fade years/, 'hatch', 'The ten years after'], [/^Everything after/, 'wide', 'Everything after that'], [/^(Subsidiaries|Value of subsidiaries)/, 'pale', 'Its subsidiaries']]

/** How the value is put together: what each stretch of the future adds, and the doors to the models behind it. */
export function Worth({ m, id, mine, auto, excel, pdf }: { m: Model; id: string; mine: boolean; auto?: boolean; excel?: string | null; pdf?: string | null }) {
  const [ref, seen] = useSeen<HTMLDivElement>()
  const firm = m.engine === 'fcff', r = m.result, who = mine ? 'Your' : auto ? 'The rules’' : 'Our'
  const parts = m.bridge.flatMap((x) => { const p = PARTS.find(([re]) => re.test(x.label)); return p && x.v > 0 ? [{ kind: p[1], label: p[2], v: x.v }] : [] })
  const tot = parts.reduce((a, x) => a + x.v, 0), val = (k: string) => m.inputs.find((x) => x.key === k)?.val
  const wacc = m.coc.filter((x) => x.total).at(-1), growth = m.statements[0]?.rows[0]?.vals, H = m.n_hist
  const facts: [string, string][] = [
    ...(wacc ? [[wacc.label.replace('Cost of capital (WACC)', 'Cost of capital, WACC'), fmt.pct(wacc.v!, 1)] as [string, string]] : []),
    ...(firm && m.flows ? [['Free cash flow, FY' + (m.flows.years[0] % 100), `${R()}${fmt.num(m.flows.vals[0]!)} ${U()}`] as [string, string]] : []),
    ...(firm && growth?.[H] && growth[H - 1] ? [[`Sales growth, FY${m.years[H] % 100}`, fmt.pct(growth[H]! / growth[H - 1]! - 1, 1)] as [string, string]] : []),
    ...(val('long_run_roe') != null ? [['Return on equity, long run', fmt.pct(val('long_run_roe')!, 1)] as [string, string]] : []),
    ...(val('terminal_growth') != null ? [['Growth for ever', fmt.pct(val('terminal_growth')!, 1)] as [string, string]] : [])]
  const doors: [string, string][] = [['statements', firm ? 'Three-statement model' : 'Accounts and forecast'], ['cases', 'Scenarios and sensitivity'], ['peers', 'Comparable companies'], ['forecast', 'Every assumption']]
  const first = tot > 0 ? parts[0].v / tot : 0
  return (
    <Section id="dcf" title={firm ? 'The DCF' : 'The valuation'} note={firm ? 'Discounted cash flow. Each year’s free cash is brought back to today’s money at the return investors ask for.' : 'Lenders are valued on net worth, plus the profit they earn beyond what shareholders ask for.'}>
      <p className="lead">{r.value == null ? 'On these assumptions it does not come to a value. Open it to see why, and change what you disagree with.' : <>{who} {firm ? 'DCF' : 'valuation'} comes to {fmt.inr(r.value)} a share. {firm ? `${fmt.pct(first, 0)} of the business is the cash of the next five years; the rest comes later.` : `${fmt.pct(first, 0)} of it is net worth it already has.`}</>}</p>
      {tot > 0 && <div ref={ref} className={`worth${seen ? ' seen' : ''}`}>
        <div className="built" aria-hidden="true">{parts.map((x, i) => <i key={x.label} className={x.kind} style={{ flexGrow: x.v / tot, '--i': i } as CSSProperties} />)}</div>
        <dl>{parts.map((x) => <div key={x.label}><dt><i className={x.kind} aria-hidden="true" />{x.label}</dt><dd className="num">{R()}{fmt.num(x.v)} {U()}</dd></div>)}</dl>
      </div>}
      <dl className="facts">{facts.map(([k, v]) => <div key={k}><dt>{k}</dt><dd className="num">{v}</dd></div>)}</dl>
      <p className="doors"><a className="btn" href={`#/company/${id}/valuation`}>{firm ? 'Open the full DCF' : 'Open the full valuation'}</a>{excel && <a className="btn quiet" href={excel} download>Download the model in Excel</a>}{auto && pdf && <a className="btn quiet" href={pdf} download>PDF summary</a>}{doors.map(([t, l]) => <a key={t} href={`#/company/${id}/${t}`}>{l}</a>)}</p>
    </Section>
  )
}

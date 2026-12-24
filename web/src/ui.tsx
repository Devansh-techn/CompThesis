import { Fragment, useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from 'react'
import { fmt, unit, type Check as CheckT, type Driver, type Grid2, type Heat as HeatT, type Input, type Lever, type Line, type Link } from './api'
import { useAccount } from './account'
import { Check, Download, Flag } from './icons'

const still = () => matchMedia('(prefers-reduced-motion: reduce)').matches

/** Width of an element, kept up to date, for charts drawn at real pixel size. */
export function useWidth<T extends HTMLElement>() {
  const ref = useRef<T>(null)
  const [w, setW] = useState(0)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    const ro = new ResizeObserver(([e]) => setW(Math.floor(e.contentRect.width)))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])
  return [ref, w] as const
}

/** Counts from the previous figure to the new one, so a change can be followed. */
export function useTween(target: number, ms = 220) {
  const [v, setV] = useState(target)
  const from = useRef(target)
  useEffect(() => {
    const a = from.current, t0 = performance.now()
    let id = 0
    const step = (t: number) => {
      const p = still() ? 1 : Math.min(Math.max(t - t0, 0) / ms, 1), x = a + (target - a) * (1 - (1 - p) ** 3)
      from.current = x; setV(x)
      if (p < 1) id = requestAnimationFrame(step)
    }
    id = requestAnimationFrame(step)
    return () => cancelAnimationFrame(id)
  }, [target, ms])
  return v
}

export function Section({ id, title, note, aside, children }: { id: string; title: string; note?: ReactNode; aside?: ReactNode; children: ReactNode }) {
  return (
    <section className="sec" id={id} aria-labelledby={`${id}-h`}>
      <div className="side"><h2 id={`${id}-h`}>{title}</h2>{note && <p>{note}</p>}{aside}</div>
      <div className="main">{children}</div>
    </section>
  )
}

/** Says which workbook sheet holds the same figures, and where the model is explained. */
export function Trace({ sheet, model }: { sheet?: string | null; model: string }) {
  return <p className="trace">{sheet && <>In the workbook: {sheet}. </>}<a href={`#/models/${model}`}>How this model works</a></p>
}

/* ---------------------------------------------------------------- tables */
export function Table({ t, head = unit(), caption }: { t: Grid2; head?: string; caption?: string }) {
  const fc = (i: number) => (t.fc != null && t.fc > 0 && i >= t.fc ? 'fc' : '')
  const feeds = t.rows.some((r) => r.feeds)
  return (
    <div className="scroll" tabIndex={0} role="group" aria-label="Table, scrolls sideways"><table>
      <caption className="sr">{caption ?? t.title}</caption>
      <thead><tr><th scope="col">{head}</th>{t.cols.map((c, i) => <th scope="col" key={c + i} className={fc(i)}>{c}{fc(i) && <span className="sr"> forecast</span>}</th>)}{feeds && <th scope="col" className="t feeds">Goes into</th>}</tr></thead>
      <tbody>{t.rows.map((r, k) => (
        <tr key={r.label + k} className={r.s ?? ''}><th scope="row">{r.id ? <a href={`#/company/${r.id}`}>{r.label}</a> : r.label}{r.note && <small>{r.note}</small>}</th>
          {r.vals.map((v, i) => <td key={i} className={fc(i)}>{fmt.by(t.fs?.[i] ?? r.f, v)}</td>)}{feeds && <td className="t feeds">{r.feeds ?? ''}</td>}</tr>))}
      </tbody>
    </table></div>
  )
}

export function Lines({ rows }: { rows: Line[] }) {
  return <dl className="pairs">{rows.map((x) => <Fragment key={x.label}><dt className={x.total ? 'total' : ''}>{x.label}{x.note && <small>{x.note}</small>}</dt><dd className={x.total ? 'total' : ''}>{fmt.by(x.f, x.v)}</dd></Fragment>)}</dl>
}

/* ---------------------------------------------------------------- editable figures: underlined means yours to change, filled means you did */
const pct = (f: string) => f[0] === 'p'
const digits = (f: string) => (pct(f) ? Math.max(Number(f[1]), 1) : Number(f[1]))
const show = (f: string, v: number) => (pct(f) ? (v * 100).toFixed(digits(f)) : v.toFixed(digits(f)).replace(/\.00$/, ''))

export function Cell({ label, f, val, model, step, onSet }: { label: string; f: string; val: number; model: number; step: number; onSet: (v: number) => void }) {
  const [text, setText] = useState<string | null>(null)
  const changed = Math.abs(val - model) > 1e-9
  const commit = () => {
    if (text == null) return
    const n = Number(text.replace(/[,%₹x\s]/g, '').replace('\u2212', '-'))
    setText(null)
    if (text.trim() !== '' && Number.isFinite(n) && text !== show(f, val)) onSet(pct(f) ? n / 100 : n)
  }
  const key = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') { commit(); e.currentTarget.select() }
    if (e.key === 'Escape') setText(null)
    if (e.key === 'ArrowUp' || e.key === 'ArrowDown') { e.preventDefault(); setText(null); onSet(Number((val + (e.key === 'ArrowUp' ? step : -step)).toFixed(6))) }
  }
  return (
    <span className={`cell${changed ? ' changed' : ''}`} title={changed ? `Before: ${fmt.by(f, model)}` : undefined}>
      <input inputMode="decimal" aria-label={label} value={text ?? show(f, val)} onFocus={(e) => { setText(show(f, val)); const el = e.currentTarget; requestAnimationFrame(() => el.select()) }}
        onChange={(e) => setText(e.target.value)} onBlur={commit} onKeyDown={key} />{pct(f) && <i aria-hidden="true">%</i>}
    </span>
  )
}

export function DriverTable({ rows, hist, years, onSet, open }: { rows: Driver[]; hist: string[]; years: string[]; onSet: (d: Driver, i: number, v: number) => void; open: boolean }) {
  const [mine, setMine] = useState<Record<string, boolean>>({})
  const isOpen = (k: string) => mine[k] ?? open
  useEffect(() => setMine({}), [open])
  return (
    <div className="scroll" tabIndex={0} role="group" aria-label="Table, scrolls sideways"><table className="drivers"><colgroup><col className="first" />{hist.map((y, i) => <col key={y} className={i < hist.length - 1 ? 'past' : ''} />)}{years.map((y) => <col key={y} />)}</colgroup>
      <thead><tr><th scope="col">Assumption</th>{hist.map((h, i) => <th scope="col" key={h} className={i < hist.length - 1 ? 'past' : ''}>{h}</th>)}{years.map((y) => <th scope="col" key={y} className="fc">{y}<span className="sr"> forecast</span></th>)}</tr></thead>
      <tbody>{rows.map((d) => (
        <Fragment key={d.key}>
          <tr className={d.locked ? 'total' : ''}>
            <th scope="row">{d.note ? <button className="why" aria-expanded={isOpen(d.key)} onClick={() => setMine({ ...mine, [d.key]: !isOpen(d.key) })}>{d.label}<span>{isOpen(d.key) ? 'Hide reason' : 'Reason'}</span></button> : d.label}</th>
            {d.hist.map((v, i) => <td key={i} className={i < hist.length - 1 ? 'past' : ''}>{fmt.by(d.f, v)}</td>)}
            {d.vals.map((v, i) => <td key={i} className="fc">{d.locked ? fmt.by(d.f, v)
              : <Cell label={`${d.label}, ${years[i]}`} f={d.f} val={v} model={d.model[i]} step={d.step ?? 0.005} onSet={(x) => onSet(d, i, x)} />}</td>)}
          </tr>
          {isOpen(d.key) && d.note && <tr className="reason"><td colSpan={1 + hist.length + years.length}><p>{d.note}</p></td></tr>}
        </Fragment>))}
      </tbody>
    </table></div>
  )
}

export function Inputs({ rows, onSet }: { rows: Input[]; onSet: (key: string, v: number, model: number) => void }) {
  return (
    <div className="inputs">{rows.map((x) => (
      <div key={x.key}><div className="in-top"><span>{x.label}</span><Cell label={x.label} f={x.f} val={x.val} model={x.model} step={x.step} onSet={(v) => onSet(x.key, v, x.model)} /></div>{x.note && <p>{x.note}</p>}</div>))}
    </div>
  )
}

/* ---------------------------------------------------------------- sliders */
/** The faint tick marks the model's own figure; the line between tick and handle is what the reader has changed. */
export function Slider({ l, text, onChange }: { l: Lever; text: string; onChange: (v: number) => void }) {
  const at = (v: number) => Math.min(1, Math.max(0, (v - l.min) / (l.max - l.min)))
  const css = (p: number) => `calc(6px + ${p} * (100% - 12px))`
  const a = Math.min(at(l.value), at(l.model)), b = Math.max(at(l.value), at(l.model))
  return (
    <div className="slider">
      <div className="top"><label htmlFor={l.key}>{l.label}</label><output htmlFor={l.key}>{text}</output></div>
      <div className="track">
        <i className="was" style={{ left: css(at(l.model)) }} />
        <i className="moved" style={{ left: css(a), width: `calc(${b - a} * (100% - 12px))` }} />
        <input id={l.key} type="range" min={l.min} max={l.max} step={l.step} value={l.value} aria-describedby={`${l.key}-h`} aria-valuetext={text} onChange={(e) => onChange(parseFloat(e.target.value))} />
      </div>
      <span className="help" id={`${l.key}-h`}>{l.help}</span>
    </div>
  )
}

/* ---------------------------------------------------------------- pieces */
export function Docs({ files, asof, auto }: { files: Record<string, string | null>; asof?: string; auto?: boolean }) {
  const acc = useAccount(), shut = acc.enabled && !!acc.person?.guest
  return (
    <div className="docs">
      {[['report', 'Research report'], ['onepager', auto ? 'PDF summary' : 'One-page summary'], ['model', 'Excel model']].filter(([k]) => !auto || files[k]).map(([k, lab]) => shut ? <a key={k} href="#/sign-up"><Download />{lab}</a> : <a key={k} href={files[k] ?? undefined} download><Download />{lab}</a>)}
      {shut && (!auto || files.model) && <span>Files come with a free account</span>}
      {asof && <span className="asof">{asof}</span>}
    </div>
  )
}

export function Verdict({ rating, upside, mine, auto, warned }: { rating: string | null; upside: number; mine: boolean; auto?: boolean; warned?: boolean }) {
  return (
    <div className="verdict">
      <strong className={`num rate-${rating}`}>{rating ? fmt.rating(rating) : 'Not rated'}</strong>
      <span>{mine ? 'Your' : auto ? 'The rules’' : 'Our'} value is {fmt.pct(Math.abs(upside))} {upside < 0 ? 'below' : 'above'} the price</span>
      {auto && warned && <button onClick={() => document.getElementById('read-first')?.scrollIntoView({ behavior: still() ? 'auto' : 'smooth' })}>Built by rule and not reviewed. What to know first</button>}
    </div>
  )
}

/** The models in running order, each with the question it answers and what it said for this company. */
export function Chain({ links, id }: { links: Link[]; id: string }) {
  return (
    <ol className="chain">{links.map((x, i) => (
      <li key={x.name}><a href={x.sheet != null ? `#/company/${id}/${x.tab}` : undefined}>
        <span className="n num" aria-hidden="true">{i + 1}</span>
        <span className="what"><strong>{x.name}</strong><span>{x.q}</span></span>
        <span className={`out${x.sheet != null ? '' : ' none'}`}>{x.out}</span>
      </a></li>))}
    </ol>
  )
}

export function Needs({ items }: { items: { v: number; f: string; what: string; against: string }[] }) {
  return <div className="needs">{items.map((x) => <div key={x.what}><span className="num">{fmt.by(x.f, x.v)}</span><strong>{x.what}</strong><span>{x.against}</span></div>)}</div>
}

export function Thesis({ headline, points }: { headline?: string; points?: { title: string; text: string }[] }) {
  return (
    <>
      {headline && <p className="lead">{headline}</p>}
      <div className="points">{points?.map((t) => <div key={t.title}><h3>{t.title}</h3><p>{t.text}</p></div>)}</div>
    </>
  )
}

/** Each step of the valuation as a bar that starts where the last one ended. */
export function Bridge({ rows }: { rows: { label: string; v: number; total: boolean }[] }) {
  const pos = rows.reduce<{ run: number; out: [number, number][] }>((s, r) => {
    const a = r.total ? 0 : s.run, b = r.total ? r.v : s.run + r.v
    return { run: b, out: [...s.out, [Math.min(a, b), Math.max(a, b)]] }
  }, { run: 0, out: [] }).out
  const max = Math.max(...pos.map((p) => p[1])), min = Math.min(0, ...pos.map((p) => p[0])), w = max - min || 1
  return (
    <div className="bridge">{rows.map((r, i) => (
      <div key={r.label} className={r.total ? 'total' : r.v < 0 ? 'minus' : ''}>
        <span>{r.label}</span>
        <span className="bar" aria-hidden="true"><i style={{ left: `${((pos[i][0] - min) / w) * 100}%`, width: `${((pos[i][1] - pos[i][0]) / w) * 100}%` }} /></span>
        <span className="v">{fmt.num(r.v)}</span>
      </div>))}
    </div>
  )
}

/** Value per share at each pair of assumptions; tint shows distance from the price. */
export function Heat({ h, price }: { h: HeatT; price: number }) {
  return (
    <div>
      <h3>{h.title}</h3>
      <div className="scroll" tabIndex={0} role="group" aria-label="Table, scrolls sideways"><table className="heat">
        <thead><tr><th scope="col">{h.corner}</th>{h.cols.map((c, i) => <th scope="col" key={i}>{fmt.by(h.cf, c)}</th>)}</tr></thead>
        <tbody>{h.grid.map((row, ri) => (
          <tr key={ri}><th scope="row">{fmt.by(h.rf, h.rows[ri])}</th>{row.map((v, ci) => {
            const up = v == null ? 0 : v / price - 1
            return <td key={ci} className={ri === 2 && ci === 2 ? 'base' : ''} style={{ background: `rgba(var(${up < 0 ? '--heat-neg' : '--heat-pos'}), ${(Math.min(Math.abs(up), 1) * 0.28).toFixed(3)})` }}>{v == null ? 'n/a' : fmt.num(v, price < 100 ? 1 : 0)}</td>
          })}</tr>))}
        </tbody>
      </table></div>
      {h.note && <p className="note">{h.note}</p>}
    </div>
  )
}

export function Checks({ items }: { items: CheckT[] }) {
  const groups = [...new Set(items.map((x) => x.group))]
  return <>{groups.map((g) => (
    <div key={g}><h3>{g}</h3><ul className="checks">{items.filter((x) => x.group === g).map((x) => (
      <li key={x.label} className={x.ok ? 'ok' : 'flag'}>{x.ok ? <Check /> : <Flag />}<div>{x.label}<span className="sr">{x.ok ? ', passed' : `, ${x.level}`}</span><span>{x.detail}</span></div></li>))}</ul></div>))}</>
}

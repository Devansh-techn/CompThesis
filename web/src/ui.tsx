import { useEffect, useRef, useState, type ReactNode } from 'react'
import { fmt } from './api'
import { Download } from './icons'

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
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) { from.current = target; setV(target); return }
    const a = from.current, t0 = performance.now()
    let id = 0
    const step = (t: number) => {
      const p = Math.min((t - t0) / ms, 1), x = a + (target - a) * (1 - (1 - p) ** 3)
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

type SliderProps = { id: string; label: string; value: number; model: number; min: number; max: number; step: number; show: (v: number) => string; help: string; onChange: (v: number) => void }
/** The faint tick marks the model's own figure; the line between tick and handle is what the reader has changed. */
export function Slider({ id, label, value, model, min, max, step, show, help, onChange }: SliderProps) {
  const at = (v: number) => (v - min) / (max - min)
  const css = (p: number) => `calc(6px + ${p} * (100% - 12px))`
  const a = Math.min(at(value), at(model)), b = Math.max(at(value), at(model))
  return (
    <div className="slider">
      <div className="top"><label htmlFor={id}>{label}</label><output htmlFor={id}>{show(value)}</output></div>
      <div className="track">
        <i className="was" style={{ left: css(at(model)) }} />
        <i className="moved" style={{ left: css(a), width: `calc(${b - a} * (100% - 12px))` }} />
        <input id={id} type="range" min={min} max={max} step={step} value={value} aria-describedby={`${id}-h`} aria-valuetext={show(value)}
          onChange={(e) => onChange(parseFloat(e.target.value))} />
      </div>
      <span className="help" id={`${id}-h`}>{help}</span>
    </div>
  )
}

export function Docs({ files, asof }: { files: Record<string, string | null>; asof?: string }) {
  return (
    <div className="docs">
      {[['report', 'Research report'], ['onepager', 'One-page summary'], ['model', 'Excel model']].map(([k, lab]) => (
        <a key={k} href={files[k] ?? undefined} download><Download />{lab}</a>
      ))}
      {asof && <span className="asof">{asof}</span>}
    </div>
  )
}

export function Verdict({ rating, upside }: { rating: string; upside: number }) {
  return (
    <div className="verdict">
      <strong className={`num rate-${rating}`}>{fmt.rating(rating)}</strong>
      <span>Our value is {fmt.pct(Math.abs(upside))} {upside < 0 ? 'below' : 'above'} the price</span>
    </div>
  )
}

/** Bar that stays in view while reading: live value and the way around the page. */
export function ReadingBar({ name, value, price, changed, links }: { name: string; value: number; price: number; changed: boolean; links: [string, string][] }) {
  const [on, setOn] = useState('')
  const v = useTween(value)
  useEffect(() => {
    const pick = () => {
      const cur = links.filter(([id]) => (document.getElementById(id)?.getBoundingClientRect().top ?? 1e9) < 140)
      setOn(cur.length ? cur[cur.length - 1][0] : '')
    }
    pick(); window.addEventListener('scroll', pick, { passive: true })
    return () => window.removeEventListener('scroll', pick)
  }, [links])
  const go = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })
  return (
    <div className="subnav"><div className="wrap">
      <div className="live"><em style={{ fontStyle: 'normal' }}>{name}, {changed ? 'your value' : 'our value'} </em><span className="num">{fmt.inr(v)}</span> against {fmt.price(price)}</div>
      <nav className="links" aria-label="On this page">{links.map(([id, lab]) => <button key={id} aria-current={on === id ? 'true' : undefined} onClick={() => go(id)}>{lab}</button>)}</nav>
    </div></div>
  )
}

export function Needs({ items }: { items: { figure: string; what: string; against: string }[] }) {
  return <div className="needs">{items.map((x) => <div key={x.what}><span className="num" style={{ color: 'var(--ink)' }}>{x.figure}</span><strong>{x.what}</strong><span>{x.against}</span></div>)}</div>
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
export function Bridge({ rows }: { rows: { label: string; v: number; total?: boolean }[] }) {
  let run = 0
  const pos = rows.map((r) => {
    if (r.total) { run = r.v; return [0, r.v] }
    const a = run; run += r.v
    return [Math.min(a, run), Math.max(a, run)]
  })
  const max = Math.max(...pos.map((p) => p[1]))
  return (
    <div className="bridge">
      {rows.map((r, i) => (
        <div key={r.label} className={r.total ? 'total' : r.v < 0 ? 'minus' : ''}>
          <span>{r.label}</span>
          <span className="bar" aria-hidden="true"><i style={{ left: `${(pos[i][0] / max) * 100}%`, width: `${((pos[i][1] - pos[i][0]) / max) * 100}%` }} /></span>
          <span className="v">{fmt.num(r.v)}</span>
        </div>
      ))}
    </div>
  )
}

/** Value per share at each pair of assumptions; tint shows distance from the price. */
export function Heat({ corner, cols, rows, grid, price }: { corner: string; cols: string[]; rows: string[]; grid: (number | null)[][]; price: number }) {
  return (
    <>
      <div className="scroll"><table className="heat">
        <thead><tr><th scope="col">{corner}</th>{cols.map((c) => <th scope="col" key={c}>{c}</th>)}</tr></thead>
        <tbody>{grid.map((row, ri) => (
          <tr key={ri}><th scope="row">{rows[ri]}</th>{row.map((v, ci) => {
            const up = v == null ? 0 : v / price - 1
            return <td key={ci} className={ri === 2 && ci === 2 ? 'base' : ''} style={{ background: `rgba(var(${up < 0 ? '--heat-neg' : '--heat-pos'}), ${(Math.min(Math.abs(up), 1) * 0.28).toFixed(3)})` }}>{v == null ? 'n/a' : fmt.num(v)}</td>
          })}</tr>))}
        </tbody>
      </table></div>
      <p className="note">₹ per share. The darker the red, the further below today's price; green is above it. The outlined cell is our base case.</p>
    </>
  )
}

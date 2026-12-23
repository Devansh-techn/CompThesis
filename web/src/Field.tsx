import { memo, useId, useRef, useState, type CSSProperties, type PointerEvent } from 'react'
import { fmt, type Story } from './api'
import { clamp, useSeen } from './motion'
import { Hatch } from './rule'
import { Slider, useTween, useWidth } from './ui'

const Cells = memo(function Cells({ f, price, W, H, hatch, r0, c0 }: { f: Story['field']; price: number; W: number; H: number; hatch: string; r0: number; c0: number }) {
  const nc = f.growth.length, nr = f.capital.length, w = W / nc, h = H / nr
  // the line between squares where the value is below the price and squares where it is not
  const over = (r: number, c: number) => r >= 0 && c >= 0 && r < nr && c < nc && f.values[r][c] >= price
  let edge = ''
  for (let r = 0; r < nr; r++) for (let c = 0; c < nc; c++) if (over(r, c)) {
    if (c > 0 && !over(r, c - 1)) edge += `M${c * w} ${r * h}v${h}`
    if (r < nr - 1 && !over(r + 1, c)) edge += `M${c * w} ${(r + 1) * h}h${w}`
  }
  return (
    <>
      {f.values.map((row, r) => row.map((v, c) => <rect key={`${r}-${c}`} className="sq" style={{ '--d': `${Math.hypot(r - r0, c - c0) * 45}ms` } as CSSProperties} x={c * w + 0.5} y={r * h + 0.5} width={w - 1} height={h - 1}
        fill={over(r, c) ? `url(#${hatch})` : 'var(--data)'} fillOpacity={over(r, c) ? 1 : 0.05 + 0.72 * (v / price) ** 1.25} />))}
      <path d={edge} className="edge" stroke="var(--data)" strokeWidth="2.5" fill="none" />
    </>
  )
})

/** Every square is one run of the model. Drag the dot; the outlined corner is where the price would be fair. */
export function Field({ s }: { s: Story }) {
  const f = s.field, r0 = f.capital.indexOf(0), c0 = f.growth.indexOf(0)
  const [at, setAt] = useState({ r: r0, c: c0 })
  const [box, W] = useWidth<HTMLDivElement>()
  const [seenRef, seen] = useSeen<HTMLDivElement>()
  const id = useId(), drag = useRef(false)
  const H = Math.round(Math.min(W * 0.82, 560)), nc = f.growth.length, nr = f.capital.length, w = W / nc, h = H / nr
  const v = f.values[at.r][at.c], shown = useTween(v), up = v / s.price - 1, moved = at.r !== r0 || at.c !== c0
  const cx = (at.c + 0.5) * w, cy = (at.r + 0.5) * h
  const place = (e: PointerEvent<SVGSVGElement>) => { const b = e.currentTarget.getBoundingClientRect(); setAt({ c: clamp(Math.floor((e.clientX - b.left) / w), 0, nc - 1), r: clamp(Math.floor((e.clientY - b.top) / h), 0, nr - 1) }) }
  const lever = (key: string, label: string, val: number, list: number[], help: string) => ({ key, target: 'lever' as const, label, value: val, model: 0, min: list[0], max: list[list.length - 1], step: Number((list[1] - list[0]).toFixed(4)), show: 'pp', help })
  const find = (list: number[], x: number) => list.reduce((b, y, i) => (Math.abs(y - x) < Math.abs(list[b] - x) ? i : b), 0)
  return (
    <div className="field-row" ref={seenRef}>
      <div className={`field-map${seen ? ' seen' : ''}`}>
        <p className="axis up">Lower cost of capital</p>
        <div ref={box}>
          <svg width={W} height={H} aria-hidden="true" onPointerDown={(e) => { drag.current = true; e.currentTarget.setPointerCapture(e.pointerId); place(e) }} onPointerMove={(e) => drag.current && place(e)} onPointerUp={() => { drag.current = false }} onPointerCancel={() => { drag.current = false }}>
            <defs><Hatch id={id} color="var(--data)" gap={6} weight={0.5} /></defs>
            {W > 0 && <>
              <Cells f={f} price={s.price} W={W} H={H} hatch={id} r0={r0} c0={c0} />
              {moved && <path d={`M${(c0 + 0.5) * w} ${(r0 + 0.5) * h}L${cx} ${cy}`} stroke="var(--accent)" strokeWidth="2" strokeDasharray="3 5" />}
              {moved && <circle cx={(c0 + 0.5) * w} cy={(r0 + 0.5) * h} r="6" fill="var(--ground)" stroke="var(--data)" strokeWidth="2" />}
              <circle className="dot" cx={cx} cy={cy} r="12" fill="var(--accent)" stroke="var(--ground)" strokeWidth="4" />
            </>}
          </svg>
        </div>
        <p className="axis"><span>Slower growth</span><span>Faster growth</span></p>
      </div>
      <div className="field-read">
        <p className="now"><span className="num">{fmt.inr(shown)}</span>{v >= s.price ? <>At these two figures the price is fair.</> : <>{moved ? 'Still ' : ''}{fmt.pct(Math.abs(up), 0)} below the {fmt.price(s.price)} price.</>}</p>
        <Slider l={lever('fg', 'Growth, each year', f.growth[at.c], f.growth, 'Added to all five forecast years')} text={fmt.pp(f.growth[at.c])} onChange={(x) => setAt((p) => ({ ...p, c: find(f.growth, x) }))} />
        <Slider l={lever('fc', 'Cost of capital', f.capital[at.r], f.capital, 'The yearly return investors ask for')} text={fmt.pct(s.coc + f.capital[at.r])} onChange={(x) => setAt((p) => ({ ...p, r: find(f.capital, x) }))} />
        <button className="btn" disabled={!moved} onClick={() => setAt({ r: r0, c: c0 })}>Back to our figures</button>
        <span className="sr" aria-live="polite">{moved ? `Value ${fmt.inr(v)}` : ''}</span>
      </div>
    </div>
  )
}

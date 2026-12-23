import { useId, useState, type PointerEvent } from 'react'
import { fmt, type Prices } from './api'
import { Hatch } from './rule'
import { useWidth } from './ui'

const H = 240, TOP = 24, BOT = 30

function nice(lo: number, hi: number, n = 4) {
  const raw = (hi - lo) / n || 1, mag = 10 ** Math.floor(Math.log10(raw))
  const st = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? raw
  const a = Math.floor(lo / st) * st, out = []
  for (let v = a; v < hi + st * 0.999; v += st) out.push(v)
  return out
}
const fy = (y: number) => `FY${y % 100}`

/** Yearly amounts: reported years solid, forecasts hatched. Point at a year to read it. */
export function YearBars({ title, years, values, nHist, unit = 'crore' }: { title: string; years: number[]; values: number[]; nHist: number; unit?: string }) {
  const [ref, W] = useWidth<HTMLElement>()
  const [on, setOn] = useState<number | null>(null)
  const id = useId()
  const ys = nice(0, Math.max(...values)), max = ys[ys.length - 1], L = 64
  const bw = (W - L) / years.length, y = (v: number) => TOP + (H - TOP - BOT) * (1 - v / max)
  const i = on ?? nHist - 1
  return (
    <figure ref={ref}>
      <figcaption><h3>{title}</h3><span className="read">{fy(years[i])} {i < nHist ? 'reported' : 'forecast'} ₹{fmt.num(values[i])} {unit}</span></figcaption>
      <svg className="chart" width={W} height={H} role="img" aria-label={`${title}, ${fy(years[0])} to ${fy(years[years.length - 1])}`} onPointerLeave={() => setOn(null)}>
        <defs><Hatch id={id} color="var(--data)" gap={5} weight={0.5} /></defs>
        {W > 0 && <>
          {ys.map((t) => <g key={t}><path d={`M${L} ${y(t)}H${W}`} stroke="var(--line)" /><text x={L - 12} y={y(t) + 4} textAnchor="end">{fmt.num(t)}</text></g>)}
          {values.map((v, k) => (
            <g key={k} onPointerEnter={() => setOn(k)}>
              <rect x={L + bw * k} y={0} width={bw} height={H} fill="transparent" />
              <rect x={L + bw * k + bw * 0.16} y={y(v)} width={bw * 0.68} height={y(0) - y(v)} fill={k < nHist ? 'var(--data)' : `url(#${id})`} stroke="var(--data)" strokeWidth={k < nHist ? 0 : 1} />
              <text x={L + bw * (k + 0.5)} y={H - 8} textAnchor="middle" className={k === i ? 'on' : ''}>{bw < 46 ? String(years[k] % 100) : fy(years[k])}</text>
            </g>))}
        </>}
      </svg>
    </figure>
  )
}

/** Yearly ratio: reported solid, forecast dashed; the reader's own path in the accent colour. */
export function YearLine({ title, years, values, mine, nHist }: { title: string; years: number[]; values: (number | null)[]; mine?: number[]; nHist: number }) {
  const [ref, W] = useWidth<HTMLElement>()
  const [on, setOn] = useState<number | null>(null)
  const showMine = !!mine && mine.some((m, k) => k >= nHist && Math.abs(m - (values[k] ?? m)) > 1e-6)
  const all = [...values.filter((v): v is number => v != null), ...(showMine ? mine!.slice(nHist) : [])]
  const lo0 = Math.min(...all), hi0 = Math.max(...all), ys = nice(lo0 - (hi0 - lo0) * 0.15, hi0 + (hi0 - lo0) * 0.1)
  const lo = ys[0], hi = ys[ys.length - 1], L = 56, R = 16
  const x = (k: number) => L + 16 + ((W - L - R - 32) * k) / (years.length - 1), y = (v: number) => TOP + (H - TOP - BOT) * (1 - (v - lo) / (hi - lo))
  const path = (vals: (number | null)[], a: number, b: number) => vals.map((v, k) => [v, k] as const).filter(([v, k]) => v != null && k >= a && k <= b).map(([v, k], n) => `${n ? 'L' : 'M'}${x(k)} ${y(v!)}`).join('')
  const i = on ?? nHist - 1
  const move = (e: PointerEvent<SVGSVGElement>) => { const r = e.currentTarget.getBoundingClientRect(); setOn(Math.max(0, Math.min(years.length - 1, Math.round(((e.clientX - r.left - L - 16) / (W - L - R - 32)) * (years.length - 1))))) }
  return (
    <figure ref={ref}>
      <figcaption><h3>{title}</h3><span className="read">{fy(years[i])} {i < nHist ? 'reported' : 'forecast'} {fmt.pct(values[i])}{showMine && i >= nHist ? `, yours ${fmt.pct(mine![i])}` : ''}</span></figcaption>
      <svg className="chart" width={W} height={H} role="img" aria-label={`${title}, ${fy(years[0])} to ${fy(years[years.length - 1])}`} onPointerMove={move} onPointerLeave={() => setOn(null)}>
        {W > 0 && <>
          {ys.map((t) => <g key={t}><path d={`M${L} ${y(t)}H${W}`} stroke="var(--line)" /><text x={L - 12} y={y(t) + 4} textAnchor="end">{fmt.pct(t, ys[1] - ys[0] < 0.01 ? 1 : 0)}</text></g>)}
          <path d={path(values, 0, nHist - 1)} fill="none" stroke="var(--data)" strokeWidth="2" />
          <path d={path(values, nHist - 1, years.length)} fill="none" stroke="var(--data)" strokeWidth="2" strokeDasharray="5 4" />
          {showMine && <path d={path([...values.slice(0, nHist), ...mine!.slice(nHist)], nHist - 1, years.length)} fill="none" stroke="var(--accent)" strokeWidth="3" />}
          {showMine && <text className="on" x={x(years.length - 1)} y={y(mine![years.length - 1]) + (mine![years.length - 1] >= (values[years.length - 1] ?? 0) ? -12 : 22)} textAnchor="end">Yours</text>}
          {values[i] != null && <circle cx={x(i)} cy={y(values[i]!)} r="5" fill="var(--data)" stroke="var(--ground)" strokeWidth="2" />}
          {years.map((yr, k) => <text key={yr} x={x(k)} y={H - 8} textAnchor="middle" className={k === i ? 'on' : ''}>{(W - L - R) / years.length < 46 ? String(yr % 100) : fy(yr)}</text>)}
        </>}
      </svg>
    </figure>
  )
}

/** Share price and the Nifty 50, both starting at 100 a year ago, named at the line ends. */
export function PriceLine({ prices, name }: { prices: Prices; name: string }) {
  const [ref, W] = useWidth<HTMLElement>()
  const [on, setOn] = useState<number | null>(null)
  const p0 = prices[0].close, i0 = prices.find((p) => p.index)?.index ?? 1
  const s = prices.map((p) => (p.close / p0) * 100)
  const n = prices.reduce<number[]>((acc, p) => [...acc, p.index ? (p.index / i0) * 100 : acc[acc.length - 1] ?? 100], [])
  const ys = nice(Math.min(...s, ...n), Math.max(...s, ...n)), lo = ys[0], hi = ys[ys.length - 1], L = 44, R = 132
  const x = (k: number) => L + ((W - L - R) * k) / (prices.length - 1), y = (v: number) => TOP + (H - TOP - BOT) * (1 - (v - lo) / (hi - lo))
  const line = (v: number[]) => v.map((q, k) => `${k ? 'L' : 'M'}${x(k).toFixed(1)} ${y(q).toFixed(1)}`).join('')
  const last = prices.length - 1, i = on ?? last
  let ya = y(s[last]), yb = y(n[last])
  if (Math.abs(ya - yb) < 20) { const m = (ya + yb) / 2, d = ya < yb ? -10 : 10; ya = m + d; yb = m - d }
  const months = prices.map((p, k) => [p.date.slice(0, 7), k] as const).filter(([m, k]) => k > 0 && m !== prices[k - 1].date.slice(0, 7)).filter((_, k, a) => k % Math.ceil(a.length / Math.max(2, Math.floor((W - L - R) / 90))) === 0)
  const move = (e: PointerEvent<SVGSVGElement>) => { const r = e.currentTarget.getBoundingClientRect(); setOn(Math.max(0, Math.min(last, Math.round(((e.clientX - r.left - L) / (W - L - R)) * last)))) }
  const chg = (v: number) => `${v >= 100 ? 'up' : 'down'} ${Math.abs(v - 100).toFixed(1)}%`
  return (
    <figure ref={ref}>
      <figcaption><h3>Share price against the Nifty 50, last 12 months</h3><span className="read">{fmt.date(prices[i].date)}: {fmt.inr(prices[i].close, 2)}, {chg(s[i])}; Nifty {chg(n[i])}</span></figcaption>
      <svg className="chart" width={W} height={H} role="img" aria-label={`${name} is ${chg(s[last])} over 12 months; the Nifty 50 is ${chg(n[last])}`} onPointerMove={move} onPointerLeave={() => setOn(null)}>
        {W > 0 && <>
          {ys.map((t) => <g key={t}><path d={`M${L} ${y(t)}H${W - R}`} stroke={t === 100 ? 'var(--line-strong)' : 'var(--line)'} /><text x={L - 12} y={y(t) + 4} textAnchor="end">{t}</text></g>)}
          {months.map(([m, k]) => <text key={m} x={x(k)} y={H - 8} textAnchor="middle">{new Date(`${m}-01T00:00:00`).toLocaleDateString('en-IN', { month: 'short' })}</text>)}
          <path d={line(n)} fill="none" stroke="var(--data-2)" strokeWidth="2" strokeLinejoin="round" />
          <path d={line(s)} fill="none" stroke="var(--data)" strokeWidth="2" strokeLinejoin="round" />
          <text x={W - R + 10} y={ya + 5} className="on">{name}</text><text x={W - R + 10} y={yb + 5}>Nifty 50</text>
          {on != null && <><path d={`M${x(on)} ${TOP}V${H - BOT}`} stroke="var(--line-strong)" /><circle cx={x(on)} cy={y(s[on])} r="4.5" fill="var(--data)" stroke="var(--ground)" strokeWidth="2" /><circle cx={x(on)} cy={y(n[on])} r="4.5" fill="var(--data-2)" stroke="var(--ground)" strokeWidth="2" /></>}
        </>}
      </svg>
    </figure>
  )
}

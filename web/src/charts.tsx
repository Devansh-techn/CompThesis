import { useId, useState, type PointerEvent } from 'react'
import { fmt, R, U, type Implied, type Prices } from './api'
import { Hatch } from './rule'
import { useWidth } from './ui'

const H = 240, TOP = 24, BOT = 30

function nice(lo: number, hi: number, n = 4) {
  const raw = (hi - lo) / n || 1, mag = 10 ** Math.floor(Math.log10(raw))
  const st = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? raw
  const a = Math.floor(lo / st) * st, out = []
  for (let v = a; v < hi + st * 0.999; v += st) out.push(Math.abs(v) < st / 1e6 ? 0 : v)
  return out
}
const fy = (y: number) => `FY${y % 100}`
const moved = (a: (number | null)[], b?: (number | null)[]) => !!b && a.some((v, i) => v != null && b[i] != null && Math.abs(v - b[i]!) > Math.abs(v) * 1e-6 + 1e-9)

type YearProps = { title: string; years: number[]; vals: (number | null)[]; ours?: (number | null)[]; f: string; nHist: number; words?: [string, string] }

/** Yearly amounts: reported years solid, forecasts hatched. When the reader changes something, theirs turn blue and a line marks where ours stood. */
export function YearBars({ title, years, vals, ours, f, nHist, words = ['reported', 'forecast'] }: YearProps) {
  const [ref, W] = useWidth<HTMLElement>()
  const [on, setOn] = useState<number | null>(null)
  const id = useId()
  const v0 = vals.map((v) => v ?? 0), dif = moved(vals, ours)
  const ys = nice(Math.min(0, ...v0), Math.max(...v0, ...(dif ? ours!.map((v) => v ?? 0) : []))), lo = ys[0], hi = ys[ys.length - 1], L = 64
  const bw = (W - L) / years.length, y = (v: number) => TOP + (H - TOP - BOT) * (1 - (v - lo) / (hi - lo))
  const i = on ?? Math.max(nHist - 1, 0)
  return (
    <figure ref={ref}>
      <figcaption><h3>{title}</h3><span className="read">{fy(years[i])} {i < nHist ? words[0] : words[1]} {R()}{fmt.by(f, vals[i])} {U()}{dif && i >= nHist ? `, ours ${R()}${fmt.by(f, ours![i])}` : ''}</span></figcaption>
      <svg className="chart" width={W} height={H} role="img" aria-label={`${title}, ${fy(years[0])} to ${fy(years[years.length - 1])}`} onPointerLeave={() => setOn(null)}>
        <defs><Hatch id={id} color={dif ? 'var(--accent)' : 'var(--data)'} gap={5} weight={0.5} /></defs>
        {W > 0 && <>
          {ys.map((t) => <g key={t}><path d={`M${L} ${y(t)}H${W}`} stroke={t === 0 && lo < 0 ? 'var(--line-strong)' : 'var(--line)'} /><text x={L - 12} y={y(t) + 4} textAnchor="end">{fmt.num(t)}</text></g>)}
          {v0.map((v, k) => (
            <g key={k} onPointerEnter={() => setOn(k)}>
              <rect x={L + bw * k} y={0} width={bw} height={H} fill="transparent" />
              <rect x={L + bw * k + bw * 0.16} y={Math.min(y(v), y(0))} width={bw * 0.68} height={Math.abs(y(0) - y(v))} fill={k < nHist ? 'var(--data)' : `url(#${id})`} stroke={dif ? 'var(--accent)' : 'var(--data)'} strokeWidth={k < nHist ? 0 : 1} />
              {dif && k >= nHist && <path d={`M${L + bw * k + bw * 0.06} ${y(ours![k] ?? 0)}h${bw * 0.88}`} stroke="var(--data)" strokeWidth="2.5" />}
              <text x={L + bw * (k + 0.5)} y={H - 8} textAnchor="middle" className={k === i ? 'on' : ''}>{bw < 46 ? String(years[k] % 100) : fy(years[k])}</text>
            </g>))}
        </>}
      </svg>
    </figure>
  )
}

/** Yearly ratio: reported solid, forecast dashed. When the reader changes something, ours stays as a pale line. */
export function YearLine({ title, years, vals, ours, f, nHist }: YearProps) {
  const [ref, W] = useWidth<HTMLElement>()
  const [on, setOn] = useState<number | null>(null)
  const dif = moved(vals, ours)
  const all = [...vals, ...(dif ? ours! : [])].filter((v): v is number => v != null)
  const lo0 = Math.min(...all), hi0 = Math.max(...all), ys = nice(lo0 - (hi0 - lo0) * 0.15, hi0 + (hi0 - lo0) * 0.1)
  const lo = ys[0], hi = ys[ys.length - 1], L = 60, R = 16
  const x = (k: number) => L + 16 + ((W - L - R - 32) * k) / (years.length - 1), y = (v: number) => TOP + (H - TOP - BOT) * (1 - (v - lo) / (hi - lo))
  const path = (v: (number | null)[], a: number, b: number) => v.map((q, k) => [q, k] as const).filter(([q, k]) => q != null && k >= a && k <= b).map(([q, k], n) => `${n ? 'L' : 'M'}${x(k)} ${y(q!)}`).join('')
  const i = on ?? nHist - 1, tick = ys[1] - ys[0], td = tick < 0.001 ? 2 : tick < 0.01 ? 1 : 0
  const move = (e: PointerEvent<SVGSVGElement>) => { const r = e.currentTarget.getBoundingClientRect(); setOn(Math.max(0, Math.min(years.length - 1, Math.round(((e.clientX - r.left - L - 16) / (W - L - R - 32)) * (years.length - 1))))) }
  return (
    <figure ref={ref}>
      <figcaption><h3>{title}</h3><span className="read">{fy(years[i])} {i < nHist ? 'reported' : 'forecast'} {fmt.by(f, vals[i])}{dif && i >= nHist ? `, ours ${fmt.by(f, ours![i])}` : ''}</span></figcaption>
      <svg className="chart" width={W} height={H} role="img" aria-label={`${title}, ${fy(years[0])} to ${fy(years[years.length - 1])}`} onPointerMove={move} onPointerLeave={() => setOn(null)}>
        {W > 0 && <>
          {ys.map((t) => <g key={t}><path d={`M${L} ${y(t)}H${W}`} stroke="var(--line)" /><text x={L - 12} y={y(t) + 4} textAnchor="end">{fmt.pct(t, td)}</text></g>)}
          {dif && <path d={path(ours!, nHist - 1, years.length)} fill="none" stroke="var(--data-2)" strokeWidth="2" />}
          <path d={path(vals, 0, nHist - 1)} fill="none" stroke="var(--data)" strokeWidth="2" />
          <path d={path(vals, nHist - 1, years.length)} fill="none" stroke={dif ? 'var(--accent)' : 'var(--data)'} strokeWidth={dif ? 3 : 2} strokeDasharray="5 4" />
          {vals[i] != null && <circle cx={x(i)} cy={y(vals[i]!)} r="5" fill="var(--data)" stroke="var(--ground)" strokeWidth="2" />}
          {years.map((yr, k) => <text key={yr} x={x(k)} y={H - 8} textAnchor="middle" className={k === i ? 'on' : ''}>{(W - L - R) / years.length < 46 ? String(yr % 100) : fy(yr)}</text>)}
        </>}
      </svg>
    </figure>
  )
}

/** Where rivals’ multiples would put the shares, against our value and the price, on one rupee scale. */
export function Ranges({ rows, value, price, mine, auto }: { rows: Implied[]; value: number; price: number; mine: boolean; auto?: boolean }) {
  const [ref, W] = useWidth<HTMLElement>()
  const max = Math.max(price, value, ...rows.map((r) => r.high)) * 1.06, small = W < 560
  const L = small ? 0 : 176, x = (v: number) => L + ((W - L - 8) * v) / max, rh = small ? 64 : 52, h = 40 + rows.length * rh
  const close = Math.abs(x(price) - x(value)) < 150
  return (
    <figure ref={ref}>
      <svg className="chart" width={W} height={h + 8} role="img" aria-label={rows.map((r) => `${r.label}: ${fmt.inr(r.low)} to ${fmt.inr(r.high)}, middle ${fmt.inr(r.mid)}`).join('. ')}>
        {W > 0 && <>
          {([[value, `${mine ? 'Your value' : auto ? 'Value by rule' : 'Our value'} ${fmt.inr(value)}`], [price, `Price ${fmt.price(price)}`]] as [number, string][]).map(([v, lab], k) => (
            <g key={lab}><path d={`M${x(v)} 26V${h}`} stroke="var(--data)" strokeWidth="1.5" strokeDasharray={k ? '4 4' : undefined} />
              <text className="on" x={x(v)} y="16" textAnchor={close ? (v <= Math.min(price, value) ? 'end' : 'start') : x(v) > W - 80 ? 'end' : x(v) < L + 60 ? 'start' : 'middle'}>{lab}</text></g>))}
          {rows.map((r, i) => {
            const y = 40 + i * rh + (small ? 34 : rh / 2)
            return (
              <g key={r.label}>
                <text className="on halo" x="0" y={small ? y - 18 : y + 5}>{r.label}{small && `, middle ${fmt.inr(r.mid)}`}</text>
                <rect x={x(r.low)} y={y - 9} width={x(r.high) - x(r.low)} height="18" fill="var(--data-2)" opacity="0.55" />
                <rect x={x(r.mid) - 2} y={y - 12} width="4" height="24" fill="var(--data)" />
                {!small && <text className="halo" x={x(r.high) + 10 + 130 > W ? x(r.low) - 10 : x(r.high) + 10} textAnchor={x(r.high) + 140 > W ? 'end' : 'start'} y={y + 5}>middle {fmt.inr(r.mid)}</text>}
              </g>)
          })}
        </>}
      </svg>
    </figure>
  )
}

/** Share price and its market's index (Nifty 50 or S&P 500), both starting at 100 at the first week shown, named at the line ends. */
export function PriceLine({ prices, name, idx = 'Nifty 50' }: { prices: Prices; name: string; idx?: string }) {
  const [ref, W] = useWidth<HTMLElement>()
  const [on, setOn] = useState<number | null>(null)
  const p0 = prices[0].close, i0 = prices.find((p) => p.index)?.index ?? 1
  const days = (Date.parse(prices[prices.length - 1].date) - Date.parse(prices[0].date)) / 864e5
  const span = days > 500 ? 'last two years' : days > 300 ? 'last 12 months' : `last ${Math.max(1, Math.round(days / 30))} months`
  const s = prices.map((p) => (p.close / p0) * 100)
  const n = prices.reduce<number[]>((acc, p) => { acc.push(p.index ? (p.index / i0) * 100 : acc[acc.length - 1] ?? 100); return acc }, [])
  const ys = nice(Math.min(...s, ...n), Math.max(...s, ...n)), lo = ys[0], hi = ys[ys.length - 1], L = 44, R = 132
  const x = (k: number) => L + ((W - L - R) * k) / (prices.length - 1), y = (v: number) => TOP + (H - TOP - BOT) * (1 - (v - lo) / (hi - lo))
  const line = (v: number[]) => v.map((q, k) => `${k ? 'L' : 'M'}${x(k).toFixed(1)} ${y(q).toFixed(1)}`).join('')
  const last = prices.length - 1, i = on ?? last
  let ya = y(s[last]), yb = y(n[last])
  if (Math.abs(ya - yb) < 20) { const m = (ya + yb) / 2, d = ya < yb ? -10 : 10; ya = m + d; yb = m - d }
  const starts = prices.map((p, k) => [p.date.slice(0, 7), k] as const).filter(([m, k]) => k > 0 && m !== prices[k - 1].date.slice(0, 7))
  const months = starts.filter((_, k) => k % Math.ceil(starts.length / Math.max(2, Math.floor((W - L - R) / 90))) === 0)
  const move = (e: PointerEvent<SVGSVGElement>) => { const r = e.currentTarget.getBoundingClientRect(); setOn(Math.max(0, Math.min(last, Math.round(((e.clientX - r.left - L) / (W - L - R)) * last)))) }
  const chg = (v: number) => `${v >= 100 ? 'up' : 'down'} ${Math.abs(v - 100).toFixed(1)}%`
  return (
    <figure ref={ref}>
      <figcaption><h3>Share price against the {idx}, {span}</h3><span className="read">{fmt.date(prices[i].date)}: {fmt.price(prices[i].close)}, {chg(s[i])}; {idx === 'Nifty 50' ? 'Nifty' : idx} {chg(n[i])}</span></figcaption>
      <svg className="chart" width={W} height={H} role="img" aria-label={`${name} is ${chg(s[last])} over the ${span.replace('last ', '')}; the ${idx} is ${chg(n[last])}`} onPointerMove={move} onPointerLeave={() => setOn(null)}>
        {W > 0 && <>
          {ys.map((t) => <g key={t}><path d={`M${L} ${y(t)}H${W - R}`} stroke={t === 100 ? 'var(--line-strong)' : 'var(--line)'} /><text x={L - 12} y={y(t) + 4} textAnchor="end">{t}</text></g>)}
          {months.map(([m, k]) => <text key={m} x={x(k)} y={H - 8} textAnchor="middle">{new Date(`${m}-01T00:00:00`).toLocaleDateString('en-IN', m.endsWith('-01') ? { month: 'short', year: 'numeric' } : { month: 'short' })}</text>)}
          <path d={line(n)} fill="none" stroke="var(--data-2)" strokeWidth="2" strokeLinejoin="round" />
          <path d={line(s)} fill="none" stroke="var(--data)" strokeWidth="2" strokeLinejoin="round" />
          <text x={W - R + 10} y={ya + 5} className="on">{name}</text><text x={W - R + 10} y={yb + 5}>{idx}</text>
          {on != null && <><path d={`M${x(on)} ${TOP}V${H - BOT}`} stroke="var(--line-strong)" /><circle cx={x(on)} cy={y(s[on])} r="4.5" fill="var(--data)" stroke="var(--ground)" strokeWidth="2" /><circle cx={x(on)} cy={y(n[on])} r="4.5" fill="var(--data-2)" stroke="var(--ground)" strokeWidth="2" /></>}
        </>}
      </svg>
    </figure>
  )
}

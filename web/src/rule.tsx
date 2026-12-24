import { useId } from 'react'
import { fmt } from './api'
import { useTween, useWidth } from './ui'

/** Engraver's hatching: the part of the price our value does not reach, and forecast years in charts. */
export function Hatch({ id, color, gap = 5, weight = 1 }: { id: string; color: string; gap?: number; weight?: number }) {
  return (
    <pattern id={id} width={gap} height={gap} patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
      <line x1="0" y1="0" x2="0" y2={gap} stroke={color} strokeWidth={weight * 2} />
    </pattern>
  )
}

export function Key({ items }: { items: ['solid' | 'pale' | 'hatch' | 'line' | 'dash', string][] }) {
  const id = useId()
  return (
    <div className="key">{items.map(([k, lab]) => (
      <span key={lab}><svg viewBox="0 0 28 12" aria-hidden="true"><defs><Hatch id={id + k} color="currentColor" gap={4} weight={0.6} /></defs>
        {k === 'solid' && <rect width="28" height="12" fill="var(--data)" />}
        {k === 'pale' && <rect width="28" height="12" fill="var(--data-2)" />}
        {k === 'hatch' && <rect x="0.5" y="0.5" width="27" height="11" fill={`url(#${id + k})`} stroke="currentColor" strokeWidth="1" />}
        {k === 'line' && <path d="M1 2v8M27 2v8M1 6h26" stroke="currentColor" strokeWidth="1.5" fill="none" />}
        {k === 'dash' && <path d="M0 6h28" stroke="currentColor" strokeWidth="2" strokeDasharray="5 4" />}
      </svg>{lab}</span>))}
    </div>
  )
}

const step = (max: number, n: number) => [0.5, 1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 2500, 5000, 10000, 20000, 25000].find((s) => max / s <= n) ?? 50000

type Props = { price: number; value: number; model: number; low?: number | null; high?: number | null; rangeLabel: string; wkLow?: number | null; wkHigh?: number | null; auto?: boolean }
/** The ruler: our value in solid, what the price asks beyond it hatched, both on one rupee scale. */
export function ValueRule({ price, value, model, low, high, rangeLabel, wkLow, wkHigh, auto }: Props) {
  const own = auto ? 'Value by rule' : 'Our value'
  const [ref, W] = useWidth<HTMLDivElement>()
  const id = useId()
  const v = useTween(value)
  const small = W < 700
  const max = useTween(Math.max(price, model * 1.25, high ?? 0, wkHigh ?? 0, value) * 1.03)   // the scale stretches if a value outgrows it
  const x = (n: number) => (Math.min(n, max) / max) * W
  const top = small ? 0 : 76, h = small ? 44 : 60, base = top + h
  const a = x(Math.min(v, price)), b = x(Math.max(v, price))
  const changed = Math.abs(value - model) > 0.5
  const st = step(max, small ? 5 : 8), minor = st / 5
  const ticks = Array.from({ length: Math.floor(max / minor) + 1 }, (_, i) => i * minor)
  const vx = x(v), px = x(price)
  // Each figure ends at its own mark. If they would touch, the left one moves clear of the right one.
  const vt = fmt.inr(v), pt = fmt.price(price), size = W < 960 ? 38 : 46
  const wide = (t: string) => Math.max(t.length * size * 0.52, 76)
  const vLeft = vx <= px
  const rx = Math.max(vLeft ? px : vx, wide(vLeft ? pt : vt)), rw = wide(vLeft ? pt : vt)
  const lx = Math.max(Math.min(vLeft ? vx : px, rx - rw - 24), wide(vLeft ? vt : pt))
  const vEnd = vLeft ? lx : rx, pEnd = vLeft ? rx : lx
  const bracket = (lo: number, hi: number, y: number, label: string) => {
    const l = x(lo), r = x(hi), w = label.length * 7.2, right = r + 12 + w < W
    return (
      <g>
        <path d={`M${l} ${y - 5}v10M${r} ${y - 5}v10M${l} ${y}H${r}`} stroke="var(--cover-ink-2)" fill="none" strokeWidth="1.5" />
        <text x={small ? 0 : right ? r + 12 : l - 12} y={small ? y + 22 : y + 5} textAnchor={small || right ? 'start' : 'end'} fill="var(--cover-ink-2)" fontSize="15">{label}</text>
      </g>
    )
  }
  const ranged = low != null && high != null
  const y1 = base + (small ? 64 : 60), y2 = ranged ? y1 + (small ? 44 : 30) : y1
  const H = (wkLow ? y2 : y1) + (small ? 32 : 16)
  const gapText = value < price ? `${fmt.inr(price - v)} of the price is beyond ${changed ? 'your value' : auto ? 'what the rules find' : 'our value'}` : `${changed ? 'Your' : auto ? 'The rules’' : 'Our'} value is ${fmt.inr(v - price)} above the price`
  return (
    <div ref={ref}>
      {small && (
        <div className="rule-stats">
          <div><strong className="num">{fmt.inr(v)}</strong><span>{changed ? 'Your value' : own}</span></div>
          <div><strong className="num">{fmt.price(price)}</strong><span>Price</span></div>
        </div>
      )}
      <svg className="rule" width={W} height={H} role="img" aria-label={`${changed ? 'Your value' : own} ${fmt.inr(value)} a share against a price of ${fmt.inr(price, 2)}. ${rangeLabel}. 52-week range ${fmt.inr(wkLow)} to ${fmt.inr(wkHigh)}.`}>
        <defs><Hatch id={id} color="var(--cover-ink)" gap={7} weight={0.6} /></defs>
        {W > 0 && <>
          {!small && <>
            <text className="big" x={vEnd} y="38" textAnchor="end" fontSize={size} fill="var(--cover-ink)">{vt}</text>
            <text x={vEnd} y="62" textAnchor="end" fontSize="16" fill="var(--cover-ink-2)">{changed ? 'Your value' : own}</text>
            <text className="big" x={pEnd} y="38" textAnchor="end" fontSize={size} fill="var(--cover-ink)">{pt}</text>
            <text x={pEnd} y="62" textAnchor="end" fontSize="16" fill="var(--cover-ink-2)">Price</text>
          </>}
          <g className="draw">
            <rect x="0" y={top} width={Math.max(a, 0)} height={h} fill="var(--cover-ink)" />
            <rect x={a} y={top + 0.5} width={Math.max(b - a, 0)} height={h - 1} fill={`url(#${id})`} stroke="var(--cover-ink)" strokeWidth="1" />
          </g>
          {!small && b - a > 360 && (() => {
            const w = gapText.length * 7.7 + 28, c = (a + b) / 2
            return <><rect x={c - w / 2} y={top + h / 2 - 16} width={w} height="32" fill="var(--cover)" /><text x={c} y={top + h / 2 + 6} textAnchor="middle" fontSize="16" fill="var(--cover-ink)">{gapText}</text></>
          })()}
          {changed && <><path d={`M${x(model)} ${top - 8}V${base + 4}`} stroke="var(--cover-ink-2)" strokeWidth="1.5" strokeDasharray="3 3" /><text x={x(model)} y={top - 14} fontSize="14" textAnchor="middle" fill="var(--cover-ink-2)" opacity={!small && x(model) + 40 < lx - wide(vLeft ? vt : pt) ? 1 : 0}>{auto ? 'by rule' : 'ours'} {fmt.inr(model)}</text></>}
          <path d={`M0 ${base + 6}H${W}`} stroke="var(--cover-line)" />
          {ticks.map((t) => {
            const big = Math.abs(t / st - Math.round(t / st)) < 1e-6
            return <g key={t}><path d={`M${x(t)} ${base + 6}v${big ? 10 : 5}`} stroke="var(--cover-ink-2)" strokeWidth="1" />
              {big && <text x={x(t)} y={base + 32} fontSize="14" fill="var(--cover-ink-2)" textAnchor={t === 0 ? 'start' : x(t) > W - 20 ? 'end' : 'middle'}>{fmt.num(t, st < 1 ? 1 : 0)}</text>}</g>
          })}
          {ranged && bracket(Math.max(low, 0), high, y1, rangeLabel)}
          {wkLow && wkHigh && bracket(wkLow, wkHigh, y2, `52-week price range ${fmt.inr(wkLow)} to ${fmt.inr(wkHigh)}`)}
        </>}
      </svg>
    </div>
  )
}

/** Room to the right of the price mark, so a value a little above it still fits. */
export const covMax = (rows: { value?: number | null; high?: number | null; price?: number | null }[]) => Math.max(1.06, ...rows.map((r) => (Math.max(r.value ?? 0, r.high ?? 0) / (r.price ?? 1)) * 1.02))
/** The same ruler with every price set to 100%, so companies and cases compare. */
export function CoverageRule({ price, value, low, high, name, max, ink = 'var(--data)', slim = false, tall = false }: { price: number; value: number; low?: number; high?: number; name: string; max: number; ink?: string; slim?: boolean; tall?: boolean }) {
  const [ref, W] = useWidth<HTMLDivElement>()
  const id = useId()
  const v = useTween(value)
  const x = (n: number) => (Math.min(n / price, max) / max) * W
  const a = x(Math.max(0, Math.min(v, price))), b = x(Math.max(v, price)), h = slim ? 16 : tall ? 48 : 28, y = h + 16
  return (
    <div ref={ref} className="cov-rule">
      <svg className="rule" width={W} height={slim ? 20 : low == null ? h + 8 : h + 28} role="img" aria-label={`${name}: value is ${fmt.pct(value / price, 0)} of the price`}>
        <defs><Hatch id={id} color={ink} gap={6} weight={0.5} /></defs>
        {W > 0 && <>
          <rect x="0" y={slim ? 2 : 4} width={a} height={h} fill={ink} />
          <rect x={a} y={(slim ? 2 : 4) + 0.5} width={Math.max(b - a, 0)} height={h - 1} fill={`url(#${id})`} stroke={ink} strokeWidth="1" />
          {low != null && high != null && <path d={`M${x(low)} ${y - 4}v8M${x(high)} ${y - 4}v8M${x(low)} ${y}H${x(high)}`} stroke="var(--ink-3)" strokeWidth="1.5" fill="none" />}
        </>}
      </svg>
    </div>
  )
}

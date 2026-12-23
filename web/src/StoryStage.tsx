import { useId, useMemo } from 'react'
import { fmt, type Story } from './api'
import { clamp, mix } from './motion'
import { Hatch } from './rule'

type Box = { x: number; y: number; w: number; h: number; o: number; s: number; m: number }   // place, size, opacity, solid, marked on the page
export const STEPS = 6
const fy = (y: number) => `FY${y % 100}`

/** One set of 21 shapes that carries Asian Paints from its filing to its value. k is the step, and may be between two. */
export function StoryStage({ s, k, W, H, guess, mark = 1 }: { s: Story; k: number; W: number; H: number; guess: number | null; mark?: number }) {
  const id = useId()
  const small = W < 560, n = s.flows.vals.length, hist = s.n_hist
  const base = H - (small ? 40 : 56), top = small ? 44 : 72, span = base - top
  const mid = Math.round(H * (small ? 0.36 : 0.43)), bh = small ? 52 : 112

  // the page: nineteen lines of the profit and loss account, as printed
  const sw = Math.min(W, 660), sx = (W - sw) / 2, pad = small ? 14 : 32, fs = small ? 11 : 13.5, row = small ? 22 : clamp((H - 150) / s.sheet.rows.length, 21, 28), head = small ? 66 : 104
  const labelW = small ? 128 : 250, cw = (sw - pad * 2 - labelW) / hist
  const sheetTop = small ? 0 : 16, line = (i: number) => sheetTop + head + row * i

  const frames = useMemo<Box[][]>(() => {
    const box = (x: number, y: number, w: number, h: number, o = 1, so = 1, m = 0): Box => ({ x, y, w, h, o, s: so, m })
    const all = (f: (i: number) => Box) => Array.from({ length: hist + n + 1 }, (_, i) => f(i))
    const T = hist + n, fc = s.revenue.length - hist
    const rx = W / s.revenue.length, rMax = Math.max(...s.revenue), rh = (v: number) => (v / rMax) * span
    const fx = W / n, fMax = Math.max(...s.flows.vals), fh = (v: number) => (v / fMax) * span
    const cum = s.flows.pv.reduce<number[]>((a, v) => [...a, a[a.length - 1] + v], [0]), ev = cum[n] + s.terminal
    const vx = (s.value / (Math.max(s.price, guess ?? 0) * 1.05)) * W
    const flow = (i: number) => i - hist
    const cell = (i: number) => box(sx + pad + labelW + cw * i + 2, line(0) + 1, cw - 4, row * 3 - 2, 1, 1, 1)
    return [
      all((i) => (i < hist ? cell(i) : { ...cell(hist - 1), o: 0 })),
      all((i) => (i < hist + fc ? box(rx * i + rx * 0.17, base - rh(s.revenue[i]), rx * 0.66, rh(s.revenue[i]), 1, i < hist ? 1 : 0) : box(W - rx * 0.4, base, 0, 0, 0, 0))),
      all((i) => (i < hist ? box(-rx, base, rx * 0.4, 0, 0) : i === T ? box(W, mid, 0, 0, 0) : box(fx * flow(i) + fx * 0.15, base - fh(s.flows.vals[flow(i)]), fx * 0.7, fh(s.flows.vals[flow(i)]), 1, flow(i) < s.flows.n_solid ? 1 : 0))),
      all((i) => (i < hist ? box(-rx, base, 0, 0, 0) : i === T ? box(W, mid, 0, bh, 0) : box(fx * flow(i) + fx * 0.15, base - fh(s.flows.pv[flow(i)]), fx * 0.7, fh(s.flows.pv[flow(i)]), 1, flow(i) < s.flows.n_solid ? 1 : 0))),
      all((i) => (i < hist ? box(0, mid, 0, bh, 0) : i === T ? box((cum[n] / ev) * W + 1, mid, (s.terminal / ev) * W - 1, bh, 0.42) : box((cum[flow(i)] / ev) * W, mid, (s.flows.pv[flow(i)] / ev) * W - 1, bh, 1, flow(i) < s.flows.n_solid ? 1 : 0))),
      all((i) => (i < hist ? box(0, mid, 0, bh, 0) : i === T ? box((cum[n] / ev) * vx, mid, (s.terminal / ev) * vx, bh) : box((cum[flow(i)] / ev) * vx, mid, (s.flows.pv[flow(i)] / ev) * vx + 0.6, bh))),
    ]
  }, [s, W, H, guess])   // eslint-disable-line

  const a = Math.min(Math.floor(k), STEPS - 1), b = Math.min(a + 1, STEPS - 1), t = k - a
  const near = (i: number) => clamp(1 - Math.abs(k - i) * 2.6)
  const boxes = frames[a].map((p, i) => { const q = frames[b][i]; const d = clamp(t * 1.35 - (i / frames[a].length) * 0.35); return { x: mix(p.x, q.x, d), y: mix(p.y, q.y, d), w: mix(p.w, q.w, d), h: mix(p.h, q.h, d), o: mix(p.o, q.o, d), s: mix(p.s, q.s, d), m: mix(p.m, q.m, clamp(d * 1.6)) } })
  const paper = clamp(1 - k * 2.2), end = clamp((k - 4.35) / 0.65)
  const max = Math.max(s.price, guess ?? 0) * 1.05, X = (v: number) => (v / max) * W, last = n - 1
  const F = small ? 12 : 15
  const at = (i: number) => frames[2][hist + i], cum = (m: number) => s.flows.pv.slice(0, m).reduce((x, v) => x + v, 0) / s.enterprise * W
  const parts: [string, number, number, number][] = [[`${fy(s.flows.years[0])} to ${fy(s.flows.years[s.flows.n_solid - 1])}`, 0, cum(s.flows.n_solid), s.explicit],
    [`${fy(s.flows.years[s.flows.n_solid])} to ${fy(s.flows.years[last])}`, cum(s.flows.n_solid), cum(n), s.fade], ['Every year after', cum(n), W, s.terminal]]
  return (
    <svg className="stage-art" width={W} height={H} role="img" aria-label={`From the filing to the value: ${s.name}, ${fmt.inr(s.value)} a share against a price of ${fmt.price(s.price)}`}>
      <defs><Hatch id={id} color="var(--cover-ink)" gap={small ? 5 : 7} weight={0.6} /></defs>

      {paper > 0 && <rect x={sx} y={sheetTop + (1 - paper) * 60} width={sw} height={head + row * s.sheet.rows.length + 24} fill="var(--paper)" opacity={paper} rx="2" />}

      {near(3) > 0 && s.flows.vals.map((_, i) => { const g = at(i); return <rect key={i} x={g.x + 0.5} y={g.y} width={g.w - 1} height={g.h} fill="none" stroke="var(--cover-ink-2)" strokeDasharray="2 4" opacity={near(3)} /> })}

      {boxes.map((g, i) => g.o > 0.01 && (g.h > 0.4) && g.w > 0.1 && (
        <g key={i} opacity={g.o}>
          {g.s < 1 && <rect x={g.x} y={g.y} width={g.w} height={g.h} fill={`url(#${id})`} stroke="var(--cover-ink)" strokeWidth="1" opacity={1 - g.s} />}
          {g.s > 0 && <rect x={g.x} y={g.y} width={g.w} height={g.h} style={{ fill: `color-mix(in srgb, var(--mark) ${Math.round(g.m * 100)}%, var(--cover-ink))` }} opacity={g.s * (i < hist && k < 0.5 ? mark : 1)} />}
        </g>))}

      {paper > 0 && <g opacity={paper} transform={`translate(0 ${(1 - paper) * 60})`} fill="var(--ink)" fontSize={fs}>
        <text x={sx + pad} y={sheetTop + (small ? 24 : 42)} fontSize={small ? 15 : 22} fontFamily="var(--serif)">{s.name}, {s.sheet.title.toLowerCase()}</text>
        <text x={sx + pad} y={sheetTop + (small ? 41 : 64)} fontSize={small ? 10.5 : 13} fill="var(--ink-3)">{small ? '₹ crore, as reported' : `${s.sheet.source}. ₹ crore`}</text>
        {s.sheet.cols.map((c, j) => <text key={c} x={sx + pad + labelW + cw * (j + 1) - 6} y={line(0) - 8} textAnchor="end" fill="var(--ink-3)">{c}</text>)}
        {s.sheet.rows.map((r, i) => (
          <g key={r.label} fontWeight={r.total ? 600 : 400}>
            <path d={`M${sx + pad} ${line(i)}H${sx + sw - pad}`} stroke="var(--line)" />
            <text x={sx + pad} y={line(i) + row * 0.68}>{small && r.label.length > 21 ? `${r.label.slice(0, 20)}…` : r.label}</text>
            {r.vals.map((v, j) => <text key={j} x={sx + pad + labelW + cw * (j + 1) - 6} y={line(i) + row * 0.68} textAnchor="end">{fmt.num(v, small ? 0 : 2)}</text>)}
          </g>))}
      </g>}

      <g fill="var(--cover-ink-2)" fontSize={F} textAnchor="middle">
        {near(1) > 0 && <g opacity={near(1)}>
          {s.years.map((y, i) => <text key={y} x={(W / s.years.length) * (i + 0.5)} y={base + (small ? 20 : 28)}>{small ? y % 100 : fy(y)}</text>)}
          {[hist - 1, s.years.length - 1].map((i) => <text key={i} textAnchor="end" x={frames[1][i].x + frames[1][i].w} y={frames[1][i].y - 14} fill="var(--cover-ink)" fontSize={small ? 14 : 19}>₹{fmt.num(s.revenue[i])} cr</text>)}
          <path d={`M${(W / s.years.length) * hist} ${top - 20}V${base + 6}`} stroke="var(--cover-line)" />
        </g>}
        {(near(2) > 0 || near(3) > 0) && <g opacity={Math.max(near(2), near(3))}>{s.flows.years.map((y, i) => (!small || i % 2 === 0) && <text key={y} x={(W / n) * (i + 0.5)} y={base + (small ? 20 : 28)}>{small ? y % 100 : fy(y)}</text>)}</g>}
        {near(2) > 0 && <text opacity={near(2)} x={W} y={at(last).y - 14} textAnchor="end" fill="var(--cover-ink)" fontSize={small ? 14 : 19}>₹{fmt.num(s.flows.vals[last])} cr</text>}
        {near(3) > 0 && <g opacity={near(3)}>{[true, false].map((back) => <text key={String(back)} x={W} y={frames[3][hist + last].y - 16} textAnchor="end" {...(back ? { stroke: 'var(--cover)', strokeWidth: 10, strokeLinejoin: 'round' as const } : {})} fill="var(--cover-ink)" fontSize={small ? 14 : 19}>₹{fmt.num(s.flows.pv[last])} cr today</text>)}</g>}
        {near(4) > 0 && <g opacity={near(4)} textAnchor="start">{parts.map(([lab, x0, x1, v], i) => small ? (
          <g key={lab}><text x="0" y={mid + bh + 34 + i * 26} fill="var(--cover-ink)" fontSize="14">₹{fmt.num(v)} cr</text><text x="110" y={mid + bh + 34 + i * 26}>{lab}</text></g>
        ) : (
          <g key={lab}><path d={`M${x0 + 0.5} ${mid + bh + 10}v8H${x1 - 1}v-8`} stroke="var(--cover-ink-2)" fill="none" /><text x={x0} y={mid + bh + 46} fill="var(--cover-ink)" fontSize="19">₹{fmt.num(v)} cr</text><text x={x0} y={mid + bh + 68}>{lab}</text></g>))}
        </g>}
      </g>

      {end > 0 && <g>
        <rect x={X(s.value)} y={mid + 0.5} width={(X(s.price) - X(s.value)) * end} height={bh - 1} fill={`url(#${id})`} stroke="var(--cover-ink)" />
        <g opacity={end} fill="var(--cover-ink)" textAnchor="end">
          <text x={Math.max(X(s.value), small ? 62 : 150)} y={mid - (small ? 32 : 46)} fontFamily="var(--serif)" fontSize={small ? 34 : 84}>{fmt.inr(s.value)}</text>
          <text x={Math.max(X(s.value), small ? 62 : 150)} y={mid - 14} fontSize={F} fill="var(--cover-ink-2)">our value</text>
          <text x={X(s.price)} y={mid - (small ? 32 : 46)} fontFamily="var(--serif)" fontSize={small ? 34 : 84}>{fmt.price(s.price)}</text>
          <text x={X(s.price)} y={mid - 14} fontSize={F} fill="var(--cover-ink-2)">the price</text>
          {guess != null && <g><path d={`M${X(guess)} ${mid - 6}v${bh + 34}`} stroke="var(--yours)" strokeWidth="4" /><text fill="var(--yours)" x={clamp(X(guess), 90, W)} y={mid + bh + (small ? 48 : 54)} fontSize={small ? 14 : 17}>you said {fmt.inr(guess)}</text></g>}
        </g>
      </g>}
    </svg>
  )
}

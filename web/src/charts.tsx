import { Bar, BarChart, CartesianGrid, Cell, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis, ReferenceLine } from 'recharts'
import { fmt } from './api'

const GRID = '#e2e8f0'
const AX = { fontSize: 12, fill: '#64748b' }
const S1 = '#257de0', S1F = '#a9c9f1', NEUTRAL = '#94a3b8', S2 = '#f47230'

type TipProps = { active?: boolean; payload?: { name?: string; value?: number; color?: string; payload?: Record<string, unknown> }[]; label?: string | number }

function Tip({ active, payload, label, f }: TipProps & { f: (v: number) => string }) {
  if (!active || !payload?.length) return null
  return (
    <div className="tip">
      <div className="t">{label}</div>
      {payload.map((p, i) => (<div key={i}><span style={{ color: p.color }}>■</span> {p.name}: {p.value == null ? '–' : f(p.value)}</div>))}
    </div>
  )
}

/** Revenue bars: actuals dark, forecasts light (one series, two states). */
export function RevenueChart({ years, values, nHist }: { years: number[]; values: number[]; nHist: number }) {
  const data = years.map((y, i) => ({ y: `FY${y % 100}${i < nHist ? 'A' : 'E'}`, v: values[i], f: i >= nHist }))
  return (
    <>
      <div className="legend"><span><i style={{ background: S1 }} />Actual</span><span><i style={{ background: S1F }} />Forecast</span></div>
      <div className="chart" role="img" aria-label="Revenue by year, actual and forecast">
        <ResponsiveContainer>
          <BarChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} barCategoryGap="22%">
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis dataKey="y" tick={AX} tickLine={false} axisLine={{ stroke: GRID }} />
            <YAxis tick={AX} tickLine={false} axisLine={false} width={56} tickFormatter={(v) => fmt.num(v)} />
            <Tooltip cursor={{ fill: '#f1f5f9' }} content={<Tip f={(v) => `₹${fmt.num(v)} cr`} />} />
            <Bar dataKey="v" name="Revenue" radius={[4, 4, 0, 0]}>
              {data.map((d, i) => <Cell key={i} fill={d.f ? S1F : S1} />)}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </>
  )
}

/** EBITDA margin line; the what-if margin path (if any) is drawn dashed. */
export function MarginChart({ years, base, whatif, nHist }: { years: number[]; base: number[]; whatif?: number[]; nHist: number }) {
  const data = years.map((y, i) => ({ y: `FY${y % 100}${i < nHist ? 'A' : 'E'}`, base: base[i] * 100, w: whatif ? whatif[i] * 100 : undefined }))
  const showW = whatif && whatif.some((v, i) => Math.abs(v - base[i]) > 1e-6)
  return (
    <>
      <div className="legend"><span><i style={{ background: S1 }} />Model</span>{showW && <span><i style={{ background: S2 }} />What-if</span>}</div>
      <div className="chart" role="img" aria-label="EBITDA margin by year">
        <ResponsiveContainer>
          <LineChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis dataKey="y" tick={AX} tickLine={false} axisLine={{ stroke: GRID }} />
            <YAxis tick={AX} tickLine={false} axisLine={false} width={40} unit="%" domain={['auto', 'auto']} />
            <Tooltip content={<Tip f={(v) => `${v.toFixed(1)}%`} />} />
            <ReferenceLine x={data[nHist - 1]?.y} stroke={NEUTRAL} strokeDasharray="3 3" />
            <Line dataKey="base" name="Model" stroke={S1} strokeWidth={2} dot={{ r: 3 }} activeDot={{ r: 5 }} />
            {showW && <Line dataKey="w" name="What-if" stroke={S2} strokeWidth={2} strokeDasharray="5 4" dot={false} />}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </>
  )
}

/** Share price vs index, both rebased to 100 one year ago. */
export function PriceChart({ prices, name }: { prices: { date: string; close: number; index: number | null }[]; name: string }) {
  const p0 = prices[0]?.close, i0 = prices.find((p) => p.index)?.index ?? 1
  const data = prices.map((p) => ({ d: p.date, s: (p.close / p0) * 100, n: p.index ? (p.index / i0) * 100 : null }))
  return (
    <>
      <div className="legend"><span><i style={{ background: S1 }} />{name}</span><span><i style={{ background: NEUTRAL }} />Nifty 50</span></div>
      <div className="chart" role="img" aria-label={`${name} share price against the Nifty 50, rebased to 100`}>
        <ResponsiveContainer>
          <LineChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis dataKey="d" tick={AX} tickLine={false} axisLine={{ stroke: GRID }} minTickGap={48}
              tickFormatter={(d: string) => new Date(d).toLocaleDateString('en-IN', { month: 'short', year: '2-digit' })} />
            <YAxis tick={AX} tickLine={false} axisLine={false} width={40} domain={['auto', 'auto']} />
            <Tooltip content={<Tip f={(v) => v.toFixed(1)} />} />
            <ReferenceLine y={100} stroke={NEUTRAL} strokeDasharray="3 3" />
            <Line dataKey="n" name="Nifty 50" stroke={NEUTRAL} strokeWidth={2} dot={false} connectNulls />
            <Line dataKey="s" name={name} stroke={S1} strokeWidth={2} dot={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </>
  )
}

/** Value per share by method, with the market price as a reference line. */
export function ValueBars({ rows, price }: { rows: { name: string; v: number }[]; price: number }) {
  const max = Math.max(price, ...rows.map((r) => r.v)) * 1.1
  return (
    <>
      <div className="legend"><span><i style={{ background: S1 }} />Value per share</span><span><i style={{ background: S2 }} />Market price</span></div>
      <div className="chart" role="img" aria-label="Value per share by scenario against the market price">
        <ResponsiveContainer>
          <BarChart data={rows} layout="vertical" margin={{ top: 24, right: 24, left: 8, bottom: 0 }}>
            <CartesianGrid stroke={GRID} horizontal={false} />
            <XAxis type="number" tick={AX} tickLine={false} axisLine={false} domain={[0, max]} tickFormatter={(v) => fmt.num(v)} />
            <YAxis type="category" dataKey="name" tick={AX} tickLine={false} axisLine={false} width={110} />
            <Tooltip cursor={{ fill: '#f1f5f9' }} content={<Tip f={(v) => fmt.inr(v)} />} />
            <ReferenceLine x={price} stroke={S2} strokeWidth={2} label={{ value: `Price ${fmt.inr(price)}`, position: 'top', fontSize: 12, fill: '#0f172a' }} />
            <Bar dataKey="v" name="Value" fill={S1} radius={[0, 4, 4, 0]} barSize={18} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </>
  )
}

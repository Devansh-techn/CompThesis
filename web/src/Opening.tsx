import { useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode, type RefObject } from 'react'
import { fmt, type Story } from './api'
import { useGuess } from './guess'
import { clamp } from './motion'
import { Hatch } from './rule'
import { useTween } from './ui'

const reveal = (el: HTMLElement | null) => el?.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })

function useSize(ref: RefObject<HTMLElement | null>) {
  const [s, set] = useState({ W: 0, H: 0 })
  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    const ro = new ResizeObserver(() => set({ W: el.clientWidth, H: el.clientHeight }))
    ro.observe(el)
    return () => ro.disconnect()
  }, [ref])
  return s
}

/** The type size at which a line ends exactly at a given width. Measured again once the typeface has arrived. */
function useFit(lines: string[], target: number) {
  const ref = useRef<HTMLSpanElement>(null), [size, set] = useState(0), key = lines.join('|')
  useLayoutEffect(() => {
    let live = true
    const fit = () => { const w = ref.current?.getBoundingClientRect().width; if (live && w && target > 0) set((target / w) * 100) }
    fit()
    void document.fonts.ready.then(fit)
    void document.fonts.load('100px "Tiro Devanagari Hindi"').then(fit)
    return () => { live = false }
  }, [key, target])
  return [ref, size] as const
}

type Scale = { W: number; H: number; max: number; band: number; bh: number; small: boolean; v: number; told: boolean; shown: number }
type Props = { s: Story; g: Scale; size: number; lines: string[]; shut: boolean; look: () => void }

/** Everything on the first screen. It is drawn twice, once on the cloth and once on the paper that slides over it. */
function Face({ s, g, size, lines, shut, look }: Props) {
  const { W, max, band, bh, small, v, told, shown } = g, id = useId()
  const x = (n: number) => (n / max) * W, big = small ? 1000 : 500
  const gx = x(v), px = x(s.price), ox = x(s.value), foot = band + bh, fig = clamp(W * 0.036, 27, 60)
  const ask = small ? 'Drag to your price' : 'Drag this to the price you would pay', label = told || v !== s.price ? `You: ${fmt.inr(v)}` : ask
  const wide = label.length * (small ? 9.2 : 11.6), left = gx - 16 > wide
  return (
    <>
      <svg className="scale" width={W} height={g.H} aria-hidden="true">
        <defs><Hatch id={id} color="var(--cover-ink)" gap={small ? 6 : 9} weight={0.6} /></defs>
        {Array.from({ length: Math.floor(max / big) - 1 }, (_, i) => (i + 1) * big).map((t) => <path key={t} d={`M${x(t)} 0V${band}`} stroke="var(--cover-line)" />)}
        <path className="priced" d={`M${px} 0V${foot}`} stroke="var(--cover-ink)" strokeOpacity={told ? 0.7 : 0} />
        <g className="wipe"><rect x="-1" y={band + 0.5} width={px + 1} height={bh} fill={`url(#${id})`} stroke="var(--cover-ink)" /></g>
        <rect x="0" y={band} width={x(shown)} height={bh + 0.5} fill="var(--solid)" />
        {Array.from({ length: max / 100 + 1 }, (_, i) => i * 100).map((t) => <path key={t} d={`M${x(t)} ${foot + 6}v${t % big ? 5 : 12}`} stroke="var(--cover-ink-2)" />)}
        {Array.from({ length: Math.floor(max / big) + 1 }, (_, i) => i * big).map((t) => <text key={t} x={t === 0 ? (small ? 6 : 12) : t === max ? W - (small ? 6 : 12) : x(t)} y={foot + 38} fontSize={small ? 13 : 15} fill="var(--cover-ink-2)" textAnchor={t === 0 ? 'start' : t === max ? 'end' : 'middle'}>{fmt.num(t)}</text>)}
        <g style={{ opacity: told ? 1 : 0, transition: 'opacity 500ms 700ms var(--ease)' }}>
          <text x={ox - (small ? 10 : 18)} y={band + bh / 2 + fig * 0.18} textAnchor="end" fontSize={fig} fontFamily="var(--serif)" fill="var(--on-solid)">{fmt.inr(s.value)}</text>
          <text x={ox - (small ? 10 : 18)} y={band + bh / 2 + fig * 0.18 + 24} textAnchor="end" fontSize={small ? 13 : 16} fill="var(--on-solid)">our value</text>
          <text x={px + 10} y={band + 22} fontSize={small ? 13 : 16} fill="var(--cover-ink-2)">{small ? 'price' : 'the price'}</text>
        </g>
        <g className="marker">
          <path d={`M${gx} 0V${foot + 6}`} stroke="var(--yours)" strokeWidth={small ? 2 : 2.5} />
          <rect x={gx - 14} y={band + bh / 2 - 24} width="28" height="48" rx="4" fill="var(--yours)" stroke="var(--cloth)" strokeWidth="4" /><path d={`M${gx - 4} ${band + bh / 2 - 9}v18M${gx + 4} ${band + bh / 2 - 9}v18`} stroke="var(--cloth)" strokeWidth="1.5" />
          <text x={left ? gx - 14 : gx + 14} y={band - 20} textAnchor={left ? 'end' : 'start'} fontSize={small ? 18 : 23} fontFamily="var(--serif)" fill="var(--yours)">{label}</text>
        </g>
      </svg>
      <div className="face" style={{ paddingBottom: g.H - band + (small ? 56 : 64) }}>
        <h1 aria-label={`${lines.join(' ')}. What would you pay?`} style={{ fontSize: size || undefined, visibility: size ? 'visible' : 'hidden' }}>
          {lines.map((l) => <span key={l}><i>{l}</i></span>)}{(small ? ['What would', 'you pay?'] : ['What would you pay?']).map((l) => <span key={l} className="q"><i>{l}</i></span>)}
        </h1>
        <div className="gap" />
        <div className="under">
          <p className="lede">CompThesis works out what Indian listed companies are worth from their own annual reports, and shows the working.</p>
          <p className="next">{told ? <button className="textlink" onClick={() => reveal(document.getElementById('story'))}>See how we get to {fmt.inr(s.value)}</button> : !shut && <button className="textlink" onClick={look}>Look around without an account</button>}</p>
        </div>
      </div>
    </>
  )
}

/** The first screen is one price scale, from ₹0 at the left edge of the window. The headline ends at the price it names,
 *  the reader puts their own mark on the scale, and then a sheet of ledger paper slides in as far as our value. */
export function Opening({ s, shut, look, mast }: { s: Story; shut: boolean; look: () => void; mast: ReactNode }) {
  const box = useRef<HTMLDivElement>(null), { W, H } = useSize(box)
  const [saved, save] = useGuess()
  const [v, setV] = useState(saved ?? s.price), [told, setTold] = useState(saved != null), [held, setHeld] = useState(false)
  const small = W < 760, max = Math.ceil((s.price * 1.2) / 500) * 500
  const bh = Math.round(clamp(H * (H < 720 ? 0.17 : 0.21), 84, 230)), band = H - 50 - bh
  const shown = useTween(told ? s.value : 0, 1100)
  const edge = small ? 20 : Math.max(32, (W - 1344) / 2 + 32)
  const lines = small ? [s.name, `trades at ${fmt.price(s.price)}`] : [`${s.name} trades at ${fmt.price(s.price)}`]
  const [probe, fitted] = useFit(lines.slice(-1), (s.price / max) * W - edge - (small ? 8 : 14))
  const size = Math.min(fitted, (band - 302) / (small ? 4.1 : 2.1))      // 302: the masthead, the text below and the marker's label
  const settle = () => { setHeld(false); if (v !== s.price || told) { setTold(true); save(v) } }
  useEffect(() => { if (saved != null) { setV(saved); setTold(true) } }, [saved])
  const face = { s, size, lines, shut, look, g: { W, H, max, band, bh, small, v, told, shown } }
  return (
    <div className={`opening${told ? ' told' : ''}${held ? ' held' : ''}`} ref={box}>
      <span className="probe" ref={probe} aria-hidden="true">{lines[lines.length - 1]}</span>
      {W > 0 && <>
        <Face {...face} />
        <div className="leaf" aria-hidden="true" inert style={{ clipPath: `inset(0 ${Math.max(W - (shown / max) * W, 0)}px 0 0)` }}><Face {...face} />{mast}</div>
        <input className="drag" type="range" min={0} max={max} step={10} value={v} style={{ top: band - 52, height: bh + 100 }} aria-label={`The price you would pay for one share of ${s.name}`} aria-valuetext={fmt.inr(v)}
          onPointerDown={() => setHeld(true)} onChange={(e) => setV(Math.max(10, Number(e.target.value)))} onPointerUp={settle}
          onKeyUp={(e) => { if (e.key.startsWith('Arrow') || e.key.startsWith('Page') || e.key === 'Home' || e.key === 'End') settle() }} />
        <p className="sr" aria-live="polite">{told ? `You said ${fmt.inr(v)}. Our model gets to ${fmt.inr(s.value)}.` : ''}</p>
      </>}
    </div>
  )
}

import { useEffect, useId, useRef, useState, type CSSProperties, type ReactNode } from 'react'
import { useAccount } from './account'
import { fmt, type Landing, type Story } from './api'
import { Field } from './Field'
import { useGuess } from './guess'
import { clamp, smooth, useScroll, useSeen, useStill } from './motion'
import { Hatch } from './rule'
import { STEPS, StoryStage } from './StoryStage'
import { useTween, useWidth } from './ui'

const reveal = (el: HTMLElement | null) => el?.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })

/** The first screen: the market's price on a ruler, and a marker the reader drags to their own. */
function Guess({ s }: { s: Story }) {
  const [ref, W] = useWidth<HTMLDivElement>()
  const [saved, save] = useGuess()
  const [v, setV] = useState(saved ?? s.price)
  const [told, setTold] = useState(saved != null)
  const [held, setHeld] = useState(false)
  const id = useId()
  const small = W < 640, max = Math.ceil((s.price * 1.2) / 500) * 500, x = (n: number) => (n / max) * W
  const h = small ? 60 : 92, top = small ? 50 : 64, ours = useTween(told ? s.value : 0, 900)
  const settle = () => { setHeld(false); if (v !== s.price || told) { setTold(true); save(v) } }
  const tick = small ? 1000 : 500, ticks = Array.from({ length: max / 100 + 1 }, (_, i) => i * 100)
  const gx = x(v), label = v === s.price && !told ? `${fmt.price(s.price)}, the price` : `You: ${fmt.inr(v)}`
  const lw = label.length * (small ? 9 : 11), lx = clamp(gx, lw / 2, W - lw / 2)
  return (
    <div className={`guess${told ? ' told' : ''}${held ? ' held' : ''}`} ref={ref}>
      <div className="guess-line" aria-live="polite">{told ? <p>You said <span className="num">{fmt.inr(v)}</span>. Our model gets to <span className="num">{fmt.inr(s.value)}</span>. <button onClick={() => reveal(document.getElementById('story'))}>See how it gets there</button></p>
        : <p>Drag the marker to the price you would pay for one share.</p>}</div>
      <div className="guess-rule">
        <svg width={W} height={top + h + 44} aria-hidden="true">
          <defs><Hatch id={id} color="var(--cover-ink)" gap={small ? 6 : 8} weight={0.6} /></defs>
          {W > 0 && <>
            <rect className="wipe" x="0.5" y={top + 0.5} width={x(s.price) - 1} height={h - 1} fill={`url(#${id})`} stroke="var(--cover-ink)" />
            <rect x="0" y={top} width={x(ours)} height={h} fill="var(--cover-ink)" />
            {told && x(s.value) > 90 && <text x={x(s.value) - 14} y={top + h / 2 + 6} textAnchor="end" fill="var(--cover)" fontSize={small ? 14 : 17} opacity={clamp(ours / s.value * 3 - 2)}>ours</text>}
            {ticks.map((t) => <g key={t} className="tk" style={{ '--d': `${300 + (t / max) * 700}ms` } as CSSProperties}><path d={`M${x(t)} ${top + h + 7}v${t % tick ? 5 : 11}`} stroke="var(--cover-ink-2)" />{t % tick === 0 && <text x={x(t)} y={top + h + 36} fontSize={small ? 13 : 15} fill="var(--cover-ink-2)" textAnchor={t === 0 ? 'start' : t === max ? 'end' : 'middle'}>{fmt.num(t)}</text>}</g>)}
            {told && <path d={`M${x(s.price)} ${top - 6}v${h + 12}`} stroke="var(--cover-ink)" strokeWidth="1.5" />}
            {told && Math.abs(gx - x(s.price)) > 130 && <text x={Math.min(x(s.price), W - 90)} y={top - 16} fontSize={small ? 13 : 15} fill="var(--cover-ink-2)" textAnchor="middle">price {fmt.price(s.price)}</text>}
            <g className="marker">
              <path d={`M${gx} ${top - 14}V${top + h + 14}`} stroke="var(--cover)" strokeWidth="12" /><path d={`M${gx} ${top - 14}V${top + h + 14}`} stroke="var(--cover-ink)" strokeWidth="4" />
              <rect x={gx - 13} y={top + h / 2 - 21} width="26" height="42" rx="4" fill="var(--cover-ink)" stroke="var(--cover)" strokeWidth="4" /><path d={`M${gx - 3.5} ${top + h / 2 - 8}v16M${gx + 3.5} ${top + h / 2 - 8}v16`} stroke="var(--cover)" strokeWidth="1.5" />
              <text x={lx} y={top - 26} textAnchor="middle" fontSize={small ? 18 : 22} fill="var(--cover-ink)" fontFamily="var(--serif)">{label}</text>
            </g>
          </>}
        </svg>
        <input type="range" min={0} max={max} step={10} value={v} aria-label={`The price you would pay for one share of ${s.name}`} aria-valuetext={fmt.inr(v)}
          onPointerDown={() => setHeld(true)} onChange={(e) => setV(Math.max(10, Number(e.target.value)))} onPointerUp={settle} onKeyUp={(e) => { if (e.key.startsWith('Arrow') || e.key.startsWith('Page') || e.key === 'Home' || e.key === 'End') settle() }} />
      </div>
    </div>
  )
}

type Caption = { title: string; text: ReactNode }
const captions = (s: Story): Caption[] => {
  const n = s.flows.vals.length - 1, y = (i: number) => `FY${s.flows.years[i] % 100}`
  return [
    { title: 'Start with what the company reported', text: `${s.figures} figures from ${s.name}' annual reports, each with the page it came from. ${s.totals === 9 ? 'Nine' : s.totals} totals must agree with the printed ones before anything else runs.` },
    { title: 'Forecast the next five years', text: 'Volume, price, costs, stock and spending each get a figure for every year, with the reason written beside it.' },
    { title: 'Turn profit into cash', text: `What is left after tax, new factories and stock. After FY${s.years[s.years.length - 1] % 100} growth eases off, over ten more years, to a pace the economy itself could match.` },
    { title: 'Bring it back to today', text: `Money later is worth less than money now. At ${fmt.pct(s.coc, 2)} a year, ${y(n)}'s ₹${fmt.num(s.flows.vals[n])} crore shrinks to ₹${fmt.num(s.flows.pv[n])} crore.` },
    { title: 'Add it all up', text: `₹${fmt.num(s.enterprise)} crore for the business. Settle the debt, count the cash, and shareholders are left with ₹${fmt.num(s.equity)} crore.` },
    { title: 'Hold it against the price', text: `That is ${fmt.inr(s.value)} a share on ${fmt.date(s.price_date)}. The hatched part is what the market pays for growth our model does not find.` },
  ]
}

function StorySection({ s }: { s: Story }) {
  const sec = useRef<HTMLElement>(null)
  const [box, W] = useWidth<HTMLDivElement>()
  const [H, setH] = useState(0)
  const still = useStill(), [guess] = useGuess(), p = useScroll(sec), caps = captions(s)
  useEffect(() => { const f = () => setH(box.current?.clientHeight ?? 0); f(); addEventListener('resize', f); return () => removeEventListener('resize', f) }, [box, W])
  if (still) return (
    <section id="story" className="story still cover"><div className="wrap"><h2 className="sr">From the filing to the value</h2>{caps.map((c, i) => <div key={c.title} className="still-step"><div><h3 className="num">{c.title}</h3><p>{c.text}</p></div><div ref={i ? undefined : box}><StoryStage s={s} k={i} W={W || 320} H={i ? 480 : 660} guess={guess} /></div></div>)}</div></section>
  )
  // Each step holds for a while, then changes into the next one.
  const raw = p * (STEPS - 1), i = Math.floor(raw), k = Math.min(i + smooth((raw - i - 0.32) / 0.68), STEPS - 1), on = Math.round(k)
  const go = (n: number) => { const r = sec.current!; scrollTo({ top: r.offsetTop + (n / (STEPS - 1)) * (r.offsetHeight - innerHeight), behavior: 'smooth' }) }
  return (
    <section id="story" className="story cover" ref={sec}>
      <h2 className="sr">From the filing to the value</h2>
      <div className="pin"><div className="wrap">
        <div className="caps">
          <ol>{caps.map((c, n) => { const o = clamp(1 - Math.abs(k - n) * 2.4); return <li key={c.title} style={{ opacity: o, transform: `translateY(${(n - k) * 36}px)`, visibility: o > 0 ? 'visible' : 'hidden' }}><h3 className="num">{c.title}</h3><p>{c.text}</p></li> })}</ol>
          <div className="rail" role="group" aria-label="Steps"><i style={{ transform: `scaleX(${clamp(k / (STEPS - 1))})` }} />{caps.map((c, n) => <button key={c.title} aria-label={`Step ${n + 1}: ${c.title}`} aria-current={on === n ? 'step' : undefined} onClick={() => go(n)} />)}</div>
        </div>
        <div className="art" ref={box}>{W > 0 && H > 0 && <StoryStage s={s} k={k} W={W} H={H} guess={guess} mark={clamp((raw - 0.06) / 0.2)} />}</div>
      </div></div>
    </section>
  )
}

const SHOTS: [string, string, string][] = [
  ['filings', 'Every line, with its page', 'The statements as the company printed them. Follow any figure back to the annual report it came from.'],
  ['forecast', 'Blue figures are yours', 'Type over any of them. The three statements, the cash flows and the value all run again.'],
  ['valuation', 'Every step down to one share', 'Cost of capital, cash flows, debt and cash, laid out in the order they are worked.'],
  ['cases', 'Then try to break it', 'Bear, base and bull cases, tables of every pair of assumptions, and what today\'s price would need to be fair.'],
]

function Reader({ matched, total }: { matched: number; total: number }) {
  const [ref, seen] = useSeen<HTMLDivElement>()
  const [box, W] = useWidth<HTMLDivElement>()
  const small = W < 700, gap = small ? 5 : 8, per = Math.max(Math.floor(W / gap), 1), rows = Math.ceil(total / per), rh = small ? 17 : 26, tall = small ? 11 : 18, miss = Math.floor(total * 0.62)
  let d = ''
  for (let i = 0; i < total; i++) if (i !== miss) d += `M${(i % per) * gap + 1} ${Math.floor(i / per) * rh}v${tall}`
  const n = useTween(seen ? matched : 0, 1600)
  return (
    <div className={`reader${seen ? ' seen' : ''}`} ref={ref}>
      <h2><span className="num">{fmt.num(Math.round(n))}</span> of {fmt.num(total)}</h2>
      <p className="body">We copied {fmt.num(total)} figures from the accounts of two companies over five years, then let the filing reader find the same ones in the PDFs on its own. It missed one, a line that a later report presented differently. Fixed rules do the reading, so it gives the same answer every time.</p>
      <div ref={box}>{W > 0 && <svg width={W} height={rows * rh} aria-hidden="true"><path className="ticks" d={d} stroke="var(--data)" strokeWidth="1.5" /><path className="miss" d={`M${(miss % per) * gap + 1} ${Math.floor(miss / per) * rh - 4}v${tall + 8}`} stroke="var(--neg)" strokeWidth="3" /></svg>}</div>
    </div>
  )
}

function Sheets({ land }: { land: Landing }) {
  const ref = useRef<HTMLDivElement>(null)
  const p = useScroll(ref, false), still = useStill(), o = still ? 1 : smooth((p - 0.1) / 0.5)
  return <div className="fan" ref={ref}>{land.companies.filter((c) => c.cover).slice(0, 3).map((c, i) => <img key={c.id} src={c.cover!} width={840} height={1188} loading="lazy" alt={`First page of the ${c.name} research report`} style={{ transform: `translate(${(i - 1) * 58 * o}%, ${(1 - o) * 24 + Math.abs(i - 1) * 5 * o}%) rotate(${(i - 1) * 5 * o}deg)`, zIndex: i === 1 ? 3 : 1 }} />)}</div>
}

export function LandingPage({ land, error }: { land: Landing | null; error: string | null }) {
  const acc = useAccount(), [guess] = useGuess(), s = land?.story
  const enter = <a className="cta" href="#/sign-up">Create an account</a>
  return (
    <div className="landing">
      <div className="cover opening"><div className="wrap">
        <header className="masthead"><a className="brand" href="#/">CompThesis</a>
          <nav aria-label="Main"><button className="wide" onClick={() => reveal(document.getElementById('story'))}>How it works</button><a href="#/sign-in">Sign in</a><a className="cta small-cta" href="#/sign-up"><span className="wide">Create an account</span><span className="narrow">Join</span></a></nav></header>
        <div className="opening-text">
          <h1>{s ? <><span><i>{s.name} trades at{'\u00a0'}{fmt.price(s.price)}.</i></span> <span><i>What would you pay?</i></span></> : error ? <span><i>What is a company worth?</i></span> : ' '}</h1>
          <p className="lede">CompThesis works out what Indian listed companies are worth from their own annual reports, and leaves every step open for you to check and change.</p>
        </div>
        {s ? <Guess s={s} /> : <div style={{ height: 260 }}>{error && <p className="error" role="alert">The figures did not load ({error}). Reload the page in a minute.</p>}</div>}
      </div></div>
      {s && land && <main>
        <StorySection s={s} />
        <section className="block"><div className="wrap">
          <div className="block-head"><h2>How wrong would we have to be?</h2><p className="body">Each square is one full run of the model. We are at the dot. Darker squares come closer to the {fmt.price(s.price)} price, and only in the hatched corner is it a fair one. Drag the dot there and see what you would have to believe.</p></div>
          <Field s={s} />
        </div></section>
        <section className="block tint"><div className="wrap">
          <div className="block-head"><h2>That was two assumptions. Inside, you can change all of them.</h2></div>
          <ol className="stack">{SHOTS.map(([k, t, d], i) => <li key={k} style={{ '--i': i } as CSSProperties}><div><h3 className="num">{t}</h3><p>{d}</p></div><img src={`${import.meta.env.BASE_URL}shots/${k}.webp`} width={1600} height={1000} loading="lazy" alt={`The ${k === 'cases' ? 'scenarios' : k} page for ${s.name}`} /></li>)}</ol>
        </div></section>
        <section className="block"><div className="wrap"><Reader {...land.reader} /></div></section>
        <section className="cover last"><div className="wrap">
          <Sheets land={land} />
          <div className="last-text">
            <h2>{guess != null ? `You said ${fmt.inr(guess)}. Now build the case for it.` : 'Now build your own case.'}</h2>
            <p className="lede">{land.companies.map((c) => c.name).join(', ').replace(/, ([^,]*)$/, ' and $1')} are ready to open, each with a research report, a one-page summary and an Excel model whose formulas still work.</p>
            <p className="acts">{enter}<a href="#/sign-in">Sign in</a></p>
            {acc.ready && !acc.enabled && <p className="note">This copy has no accounts, so the button takes you straight in.</p>}
          </div>
        </div></section>
      </main>}
      <footer><div className="wrap"><p>For education only, not investment advice. The author is not a SEBI-registered adviser or research analyst.{s && ` Prices are NSE closes on ${fmt.date(s.price_date)}, stored and not live.`} Company names belong to their owners, who have no part in this.</p></div></footer>
    </div>
  )
}

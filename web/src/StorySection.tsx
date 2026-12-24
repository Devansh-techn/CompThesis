import { useEffect, useRef, useState, type ReactNode } from 'react'
import { fmt, R, U, type Story } from './api'
import { clamp, smooth, useScroll, useStill } from './motion'
import { STEPS, StoryStage } from './StoryStage'
import { useWidth } from './ui'

type Caption = { title: string; text: ReactNode }
const captions = (s: Story): Caption[] => {
  const n = s.flows.vals.length - 1, y = (i: number) => `FY${s.flows.years[i] % 100}`
  return [
    { title: 'Start with what the company reported', text: `${s.figures} figures from ${s.name}’ annual reports, each with the page it came from. ${s.totals === 9 ? 'Nine' : s.totals} totals must agree with the printed ones before anything else runs.` },
    { title: 'Forecast the next five years', text: 'Volume, price, costs, stock and spending each get a figure for every year, with the reason written beside it.' },
    { title: 'Turn profit into cash', text: `What is left after tax, new factories and stock. After FY${s.years[s.years.length - 1] % 100} growth eases off, over ten more years, to a pace the economy itself could match.` },
    { title: 'Bring it back to today', text: `Money later is worth less than money now. At ${fmt.pct(s.coc, 2)} a year, ${y(n)}’s ${R()}${fmt.num(s.flows.vals[n])} ${U()} shrinks to ${R()}${fmt.num(s.flows.pv[n])} ${U()}.` },
    { title: 'Add it all up', text: `${R()}${fmt.num(s.enterprise)} ${U()} for the business. Settle the debt, count the cash, and shareholders are left with ${R()}${fmt.num(s.equity)} ${U()}.` },
    { title: 'Hold it against the price', text: `That is ${fmt.inr(s.value)} a share on ${fmt.date(s.price_date)}. The hatched part is what the market pays for growth our model does not find.` },
  ]
}

export function StorySection({ s }: { s: Story }) {
  const sec = useRef<HTMLElement>(null)
  const [box, W] = useWidth<HTMLDivElement>()
  const [H, setH] = useState(0)
  const still = useStill(), p = useScroll(sec), caps = captions(s)
  useEffect(() => { const f = () => setH(box.current?.clientHeight ?? 0); f(); addEventListener('resize', f); return () => removeEventListener('resize', f) }, [box, W])
  if (still) return (
    <section id="story" className="story still cover"><div className="wrap"><h2 className="sr">From the filing to the value</h2>{caps.map((c, i) => <div key={c.title} className="still-step"><div><h3 className="num">{c.title}</h3><p>{c.text}</p></div><div ref={i ? undefined : box}><StoryStage s={s} k={i} W={W || 320} H={i ? 480 : 660} /></div></div>)}</div></section>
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
        <div className="art" ref={box}>{W > 0 && H > 0 && <StoryStage s={s} k={k} W={W} H={H} mark={clamp((raw - 0.06) / 0.2)} />}</div>
      </div></div>
    </section>
  )
}

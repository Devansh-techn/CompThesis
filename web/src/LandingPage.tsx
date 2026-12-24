import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useAccount } from './account'
import { fmt, type Landing, type Story } from './api'
import { Brand } from './brand'
import { Field } from './Field'
import { useGuess } from './guess'
import { clamp, smooth, useScroll, useStill } from './motion'
import { Opening } from './Opening'
import { STEPS, StoryStage } from './StoryStage'
import { useWidth } from './ui'

const reveal = (el: HTMLElement | null) => el?.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })

type Caption = { title: string; text: ReactNode }
const captions = (s: Story): Caption[] => {
  const n = s.flows.vals.length - 1, y = (i: number) => `FY${s.flows.years[i] % 100}`
  return [
    { title: 'Start with what the company reported', text: `${s.figures} figures from ${s.name}’ annual reports, each with the page it came from. ${s.totals === 9 ? 'Nine' : s.totals} totals must agree with the printed ones before anything else runs.` },
    { title: 'Forecast the next five years', text: 'Volume, price, costs, stock and spending each get a figure for every year, with the reason written beside it.' },
    { title: 'Turn profit into cash', text: `What is left after tax, new factories and stock. After FY${s.years[s.years.length - 1] % 100} growth eases off, over ten more years, to a pace the economy itself could match.` },
    { title: 'Bring it back to today', text: `Money later is worth less than money now. At ${fmt.pct(s.coc, 2)} a year, ${y(n)}’s ₹${fmt.num(s.flows.vals[n])} crore shrinks to ₹${fmt.num(s.flows.pv[n])} crore.` },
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

/** A real page of the app with notes, the way a manual would mark it up. x and y are per cent of the picture. */
const NOTES: { x: number; y: number; title: string; text: string }[] = [
  { x: 61.6, y: 3.5, title: 'The models, in the order they run', text: 'From the filing on the left to the checks on the right. Each tab names the sheet of the Excel file that holds the same figures.' },
  { x: 70.6, y: 29.9, title: 'A figure someone changed', text: 'Volume growth for next year, moved from 7.5% to 12%. Any blue figure can be typed over.' },
  { x: 79.8, y: 3.5, title: 'What the change did', text: 'The three statements and the cash flows ran again. The value went from ₹886 to ₹915, and one click puts it back.' },
  { x: 33.4, y: 32.6, title: 'Why we chose ours', text: 'Every assumption opens to show the filing, the result or the source it rests on.' },
]
function Annotated() {
  return (
    <div className="notes">
      <div className="shot" tabIndex={0} role="group" aria-label="Picture of the forecast page, scrolls sideways on a phone"><div><img src={`${import.meta.env.BASE_URL}shots/forecast.webp`} width={1600} height={1000} loading="lazy" alt="The forecast page for Asian Paints, with volume growth for next year changed" />
        {NOTES.map((n, i) => <b key={n.title} style={{ left: `${n.x}%`, top: `${n.y}%` }} aria-hidden="true">{i + 1}</b>)}</div></div>
      <ol>{NOTES.map((n, i) => <li key={n.title}><b aria-hidden="true">{i + 1}</b><div><h3>{n.title}</h3><p>{n.text}</p></div></li>)}</ol>
    </div>
  )
}

function Ticks({ total }: { total: number }) {
  const [box, W] = useWidth<HTMLDivElement>()
  const small = W < 480, gap = small ? 5 : 6, per = Math.max(Math.floor(W / gap), 1), rows = Math.ceil(total / per), rh = small ? 17 : 20, tall = small ? 11 : 13, miss = Math.floor(total * 0.62)
  let d = ''
  for (let i = 0; i < total; i++) if (i !== miss) d += `M${(i % per) * gap + 1} ${Math.floor(i / per) * rh + 4}v${tall}`
  return <div ref={box}>{W > 0 && <svg className="ticks" width={W} height={rows * rh + 6} role="img" aria-label={`${total - 1} of ${total} figures matched`}><path d={d} stroke="var(--data)" strokeWidth="1.5" /><path d={`M${(miss % per) * gap + 1} ${Math.floor(miss / per) * rh}v${tall + 8}`} stroke="var(--neg)" strokeWidth="3" /></svg>}</div>
}

export function LandingPage({ land, error }: { land: Landing | null; error: string | null }) {
  const acc = useAccount(), [guess] = useGuess(), s = land?.story
  const shut = acc.ready && !acc.enabled            // a copy without accounts: nothing to sign in to
  const look = () => { acc.open(); location.hash = '/' }
  const enter = shut ? <button className="cta" onClick={look}>Open CompThesis</button> : <a className="cta" href="#/sign-up">Create an account</a>
  const mast = (
    <div className="wrap"><header className="masthead"><Brand />
      <nav aria-label="Main"><button className="wide" onClick={() => reveal(document.getElementById('story'))}>How it works</button>
        {shut ? <button className="cta small-cta" onClick={look}>Open CompThesis</button> : <><a href="#/sign-in">Sign in</a><a className="cta small-cta" href="#/sign-up"><span className="wide">Create an account</span><span className="narrow">Join</span></a></>}</nav></header></div>
  )
  return (
    <div className="landing">
      <div className="cover front">
        {mast}
        {s ? <Opening s={s} shut={shut} look={look} mast={mast} /> : <div className="wrap waiting">{error && <><h1>What is a company worth?</h1><p className="error" role="alert">The figures did not load ({error}). Reload the page in a minute.</p></>}</div>}
      </div>
      {s && land && <main>
        <StorySection s={s} />
        <section className="block map-block"><div className="wrap"><Field s={s}>
          <h2>How wrong would we have to be?</h2>
          <p className="body">Each square is one full run of the model. We are at the dot. Darker squares come closer to {fmt.price(s.price)}, and only in the hatched corner is that a fair price. Drag the dot there and read off what you would have to believe.</p>
        </Field></div></section>
        <section className="block tint"><div className="wrap">
          <h2>Inside, every assumption is open like that</h2>
          <Annotated />
        </div></section>
        <section className="block"><div className="wrap trust">
          <h2>How far to trust it</h2>
          <div>
            <h3>Reading the filings</h3>
            <p className="body">We copied {fmt.num(land.reader.total)} figures by hand from five years of accounts at two companies, then had the filing reader find the same ones in the PDFs. It got {fmt.num(land.reader.matched)}. The red mark is the miss, a line a later report presented differently.</p>
            <Ticks total={land.reader.total} />
          </div>
          <div>
            <h3>What it does not do yet</h3>
            <ul className="risks">
              <li>It covers {['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine'][land.companies.length] ?? land.companies.length} companies: {land.companies.map((c) => c.name).join(', ').replace(/, ([^,]*)$/, ' and $1')}.</li>
              <li>Prices are closing prices from {fmt.date(s.price_date)}. They do not update by themselves.</li>
              <li>Pidilite has not been compared with its rivals.</li>
              <li>No outside auditor has gone over the models.</li>
              <li>The forecasts are our judgement. That is why you can change them.</li>
            </ul>
          </div>
        </div></section>
        <section className="cover last"><div className="wrap">
          <div className="last-text">
            <h2>{guess != null ? <>You said <span className="yours">{fmt.inr(guess)}</span>. Build the case for it.</> : 'Build your own case.'}</h2>
            <p className="lede">Each company comes with a research report, a one-page summary and an Excel model with its formulas intact.</p>
            <p className="acts">{enter}{!shut && <button className="textlink" onClick={look}>Look around without an account</button>}</p>
          </div>
          <div className="papers">{land.companies.filter((c) => c.cover).slice(0, 3).map((c) => <img key={c.id} src={c.cover!} width={840} height={1188} loading="lazy" alt={`First page of the ${c.name} research report`} />)}</div>
        </div></section>
      </main>}
      <footer><div className="wrap"><p>Made by <a href="https://devansh-techn.github.io">Devansh Singh</a>, Mumbai. For education only, not investment advice. The author is not a SEBI-registered adviser or research analyst.{s && ` Prices are NSE closes on ${fmt.date(s.price_date)}, stored and not live.`} Company names belong to their owners, who have no part in this.</p></div></footer>
    </div>
  )
}

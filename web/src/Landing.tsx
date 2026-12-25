import { useEffect, useMemo, useRef, useState, type MouseEvent } from 'react'
import { useAccount } from './account'
import { fmt } from './api'
import { Brand } from './brand'
import { Finder, useUniverse } from './Finder'
import { openScene, ROOMS, SCENE, type Room, type Scene } from './landing/scene'
import close from './landing/rooms.webp'
import still from './landing/still.webp'
import './landing.css'

const clamp = (x: number, a = 0, b = 1) => Math.max(a, Math.min(b, x))
const ease = (x: number) => { const t = clamp(x); return t * t * (3 - 2 * t) }
const mix = (a: number, b: number, k: number) => a + (b - a) * k
const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches
/** Words above the picture. Not for a phone on its side, which has room for both. The same line is in landing.css. */
const phone = (w: number) => w <= 820 && !(innerHeight <= 460 && w >= 560)

/* ---------------------------------------------------------------- the words */
const SUM: { room: Room; text: string; says: string }[] = [
  { room: 'sales', text: 'sales', says: 'What the company sells, business by business.' },
  { room: 'costs', text: '− costs', says: 'Materials, people, power and rent.' },
  { room: 'tax', text: '− tax', says: 'What the government takes.' },
  { room: 'plants', text: '− new plants', says: 'What it must put back in to grow.' },
  { room: 'cash', text: '= cash', says: 'What is left each year, brought back to today’s money.' },
  { room: 'debt', text: '− debt', says: 'What it owes, taken off.' },
  { room: 'price', text: '= a price', says: 'What remains for one share. This one comes with its working.' }]
const SAYS: Record<Room, string> = { ...Object.fromEntries(SUM.map((x) => [x.room, x.says])), files: 'The filings that every number comes from.' } as Record<Room, string>
const LIT: Room[] = ['sales', 'costs', 'tax', 'plants', 'files', 'cash', 'debt', 'price']      // the order the lamps come on

type Stop = keyof typeof SCENE.close.rooms
const WALK: { at: Stop; head: string; text: string; sum: string[] }[] = [
  { at: 'all', head: 'Now go in.', text: 'The price is only the label. Seven stops, and you come out knowing how it was made.', sum: [] },
  { at: 'sales', head: 'Start with what it sold.', text: 'Up to five years of accounts, copied line by line from what the company filed.', sum: ['sales'] },
  { at: 'costs', head: 'Take off what it costs.', text: 'Costs and tax, year by year. Reported years and forecast years sit side by side and never look the same.', sum: ['costs', 'tax'] },
  { at: 'files', head: 'Check the source.', text: 'Every year of accounts links to the filing it came from. If a total in that filing does not add up, you are told.', sum: [] },
  { at: 'plants', head: 'Leave enough to grow.', text: 'New plants and more stock are paid for first. Only then does anything count as cash.', sum: ['plants'] },
  { at: 'cash', head: 'Count what is left.', text: 'Money that comes later is worth less today, so each year of cash is brought back to today’s money.', sum: ['cash'] },
  { at: 'debt', head: 'Settle what it owes.', text: 'Debt comes off, and money already in the bank goes back on. What remains is shared out between the shares.', sum: ['debt'] },
  { at: 'price', head: 'Come out with a price.', text: 'If you changed anything on the way, it is your price. The market’s own price sits next to it, with what you would have to believe for it to be right.', sum: ['price'] }]
const reached = SUM.map((s) => WALK.findIndex((w) => w.sum.includes(s.room)))

/* ---------------------------------------------------------------- the tag, and the saying it turns into */
/** A lamp that has just been switched on takes a moment to settle. */
const flick = (t: number) => (t <= 0 ? 0 : t < 60 ? 0.75 : t < 130 ? 0.12 : t < 210 ? 0.95 : t < 270 ? 0.45 : 1)

function Hero({ onOpen, members }: { onOpen: () => void; members: boolean }) {
  const track = useRef<HTMLDivElement>(null), pin = useRef<HTMLDivElement>(null), canvas = useRef<HTMLCanvasElement>(null), copy = useRef<HTMLDivElement>(null), sum = useRef<HTMLDivElement>(null)
  const one = useRef<HTMLDivElement>(null), two = useRef<HTMLDivElement>(null), at = useRef<Room | null>(null)
  const [room, setRoom] = useState<Room | null>(null), [lit, setLit] = useState(0), [flat, setFlat] = useState(false)
  const pick = (r: Room | null) => { if (at.current !== r) { at.current = r; setRoom(r) } }
  useEffect(() => {
    const T = track.current!, P = pin.current!, C = canvas.current!, quiet = calm()
    let scene: Scene | null = null, alive = true, raf = 0, seen = true, t0 = 0, last = 0, angle = 0, speed = quiet ? 0 : 0.055, push = 0, dropped = quiet, px = 0, py = 0, sx = 0, sy = 0, shown = 0, wide = 0, high = 0, rope = 0, fine = 1, slow = 0, smooth = 0, tries = 0
    const w: number[] = ROOMS.map(() => 0)
    const size = () => {
      if (!copy.current || !sum.current) return      // the landing page has already gone
      const W = P.clientWidth, H = P.clientHeight, ar = SCENE.w / SCENE.h, m = phone(W), lo = copy.current!.offsetTop + copy.current!.offsetHeight, hi = sum.current!.offsetTop
      const ch = m ? Math.max(200, Math.min((hi - lo - 6) / 0.9, (W / ar) * 1.16)) : Math.min(H * 1.06, (W * 0.6) / ar), cw = ch * ar, d = Math.max(Math.min(devicePixelRatio || 1, 0.8), Math.min(devicePixelRatio || 1, 1.75) * fine)
      const rest = m ? hi - ch * 0.985 : H - ch * 0.992, tall = !m && rest > 0      // a tall window: hang it lower, on a longer string
      const top = tall ? (scene ? Math.max(0, (H - ch) / 2 - 14) : 0) : rest
      wide = cw; high = ch; rope = tall && scene ? top : 0
      Object.assign(C.style, { left: `${m ? W * 0.5 - cw * SCENE.hang : Math.min(W - cw * 0.84, W * 0.742 - cw * SCENE.hang)}px`, top: `${top - rope}px`, width: `${cw}px`, height: `${ch + rope}px`, transformOrigin: `${SCENE.hang * 100}% ${rope - ch * (m ? 0.1 : 0.3)}px` })
      scene?.size(Math.round(cw * d), Math.round((ch + rope) * d), rope / ch)
    }
    const since = (t: number) => t - t0
    const frame = (t: number) => {
      if (!alive || !pin.current) return
      raf = requestAnimationFrame(frame)
      if (!seen) { last = t; return }
      if (!t0) t0 = t
      const gap = t - last || 16, dt = Math.min(50, gap), e = 1 - Math.exp(-Math.min(200, gap) / 170), step = dt / 16.7
      // a slow machine gets a smaller picture before it gets a jerky one
      slow = gap < 400 ? slow * 0.95 + gap * 0.05 : slow
      if (scene && slow > 34 && since(t) > 2500 && C.width > wide * 0.85) { fine *= 0.75; slow = 16; smooth = 0; size() }
      // a hidden window looks slow too, so once it runs smoothly for a while the detail comes back step by step; six steps at most, so it never seesaws
      smooth = slow < 20 ? smooth + gap : 0
      if (scene && smooth > 3000 && fine < 1 && tries < 6) { fine = Math.min(1, fine / 0.75); tries++; smooth = 0; size() }
      last = t
      const s = clamp(-T.getBoundingClientRect().top / (T.offsetHeight - innerHeight)), night = ease((s - 0.06) / 0.2), gone = ease((s - 0.3) / 0.12)
      P.style.setProperty('--n', night.toFixed(3))
      let on = 0
      LIT.forEach((r, i) => {
        const k = quiet ? 1 : flick(since(t) - (1500 + i * 300)), j = ROOMS.indexOf(r)
        if (k > 0) on = i + 1
        const goal = k * (at.current ? (at.current === r ? 1.45 : 0.3) : 1) * (1 - gone)
        w[j] = k > 0 && k < 1 ? goal : w[j] + (goal - w[j]) * e
      })
      if (on !== shown) { shown = on; setLit(on) }
      sx += (px - sx) * e * 0.7; sy += (py - sy) * e * 0.7
      // it is let down on its string, then swings to rest; the pointer nudges it
      const q = quiet ? 1 : clamp(since(t) / 950), dy = -1.12 * (1 - q) ** 3 * (high + rope)
      if (q >= 0.86) dropped = true
      if (dropped && !quiet) { speed += (-angle * 0.0042 + push * 0.01) * step; push *= 0.6; speed *= 0.984 ** step; angle = clamp(angle + speed * step, -1.5, 1.5) }
      C.style.opacity = String(1 - gone); C.style.transform = `translateY(${dy.toFixed(1)}px) rotate(${angle.toFixed(3)}deg) scale(${1 + gone * 0.06})`
      const hide = 1 - ease((s - 0.05) / 0.1)
      for (const x of [copy.current!, sum.current!]) { x.style.opacity = String(hide); x.style.visibility = hide < 0.02 ? 'hidden' : '' }
      const a = ease((s - 0.38) / 0.08) * (1 - ease((s - 0.6) / 0.07)), b = ease((s - 0.67) / 0.08)
      one.current!.style.opacity = String(a); one.current!.style.transform = `translateY(${(1 - ease((s - 0.38) / 0.08)) * 26 - ease((s - 0.6) / 0.07) * 26}px)`
      two.current!.style.opacity = String(b); two.current!.style.transform = `translateY(${(1 - b) * 26}px)`; two.current!.style.setProperty('--fill', `${0.0105 + ease((s - 0.72) / 0.18) * 0.0375}em`)
      if (gone < 1) scene?.draw({ rooms: w, night, lean: quiet ? [0, 0] : [-sx * 0.0085, -sy * 0.006], fall: [0.05 - angle * 0.006, 0.026], gears: quiet ? 0 : Math.floor(t / 85) % 12, belt: quiet ? 0 : Math.floor(t / 70) % 16 })
    }
    const move = (e: PointerEvent) => {
      px = (e.clientX / innerWidth) * 2 - 1; py = (e.clientY / innerHeight) * 2 - 1; push += clamp(e.movementX || 0, -40, 40) * 0.0045
      if (e.target !== C) return
      const m = SCENE.map, k = Number(m.d[Math.floor(((e.offsetY - rope) / high) * m.h) * m.w + Math.floor((e.offsetX / wide) * m.w)])
      pick(k < 8 ? ROOMS[k] : null)
    }
    const leave = () => pick(null)
    const io = new IntersectionObserver(([x]) => { seen = x.isIntersecting })
    io.observe(T); P.addEventListener('pointermove', move); C.addEventListener('pointerleave', leave); addEventListener('resize', size)
    size(); void document.fonts.ready.then(() => alive && size())
    const lost = () => setFlat(true)
    C.addEventListener('webglcontextlost', lost)
    openScene(C, () => alive).then((x) => { if (!alive) { x?.free(); return } if (!x) setFlat(true); scene = x; size(); raf = requestAnimationFrame(frame) }).catch(() => { if (alive) { setFlat(true); raf = requestAnimationFrame(frame) } })
    return () => { alive = false; cancelAnimationFrame(raf); io.disconnect(); P.removeEventListener('pointermove', move); C.removeEventListener('pointerleave', leave); removeEventListener('resize', size); C.removeEventListener('webglcontextlost', lost); scene?.free() }
  }, [])
  const jump = (id: string) => (e: MouseEvent) => { e.preventDefault(); document.getElementById(id)?.scrollIntoView({ behavior: calm() ? 'auto' : 'smooth' }) }
  const on = LIT.slice(0, lit)
  return (
    <div className="l-track" ref={track}><div className="l-pin" ref={pin}>
      <header><Brand /><nav aria-label="On this page"><a href="#rooms" onClick={jump('rooms')}>Inside</a><a href="#models" onClick={jump('models')}>Models</a><a href="#try" onClick={jump('try')}>Try it</a><a href="#answers" onClick={jump('answers')}>Questions</a>{members && <a className="l-in" href="#/sign-in">Sign in</a>}</nav></header>
      <canvas ref={canvas} role="img" aria-label="A price tag hanging on a string. It is also a building with its front taken off, and each room is one step of a valuation." style={flat ? { background: `url(${still}) 0 0 / 100% 100%` } : undefined} />
      <div className="l-copy" ref={copy}>
        <h1><span><i>Look <b>inside</b></i></span><span><i>the price.</i></span></h1>
        <p className="l-sub">CompThesis works out what a company could be worth from its own filings, room by room. Walk through it, and change anything.</p>
        <div className="l-find"><Finder big prices={false} hint="Name or symbol" button="Open CompThesis" onOpen={onOpen} /></div>
        <p className="l-free">{members ? 'Free. You can look around without an account.' : 'Free. No account needed.'}</p>
      </div>
      <div className="l-foot" ref={sum}><p aria-live="polite">{room ? SAYS[room] : ''}</p>
        <div className="l-sum" role="group" aria-label="The working">{SUM.map((x) => <button key={x.room} className={`${on.includes(x.room) ? 'on' : ''}${room === x.room ? ' at' : ''}`} onPointerEnter={() => pick(x.room)} onPointerLeave={() => pick(null)} onFocus={() => pick(x.room)} onBlur={() => pick(null)} onClick={() => pick(x.room)}>{x.text}</button>)}</div></div>
      <div className="l-line" ref={one}><p>Anyone can name a price.</p></div>
      <div className="l-line l-two" ref={two}><p>Few can show the working.</p></div>
    </div></div>
  )
}

/* ---------------------------------------------------------------- the walk through the rooms */
const RM = SCENE.close.rooms, RW = SCENE.close.w, RH = SCENE.close.h
type Look = { l: number; cx: number; cy: number; x: number; y: number }
function look(q: number[], W: number, H: number): Look {
  const m = phone(W), w = (q[2] - q[0]) * RW, h = (q[3] - q[1]) * RH
  return { l: Math.log(m ? Math.min((W * 0.96) / w, (H * 0.5) / h) : Math.min((W * 0.56) / w, (H * 0.74) / h)), cx: ((q[0] + q[2]) / 2) * RW, cy: ((q[1] + q[3]) / 2) * RH, x: m ? W * 0.5 : W * 0.685, y: m ? H * 0.31 : H * 0.475 }
}

function Walk() {
  const box = useRef<HTMLElement>(null), stage = useRef<HTMLDivElement>(null), lens = useRef<HTMLDivElement>(null), spot = useRef<HTMLDivElement>(null)
  const [cur, setCur] = useState(0), [near, setNear] = useState(false)
  useEffect(() => {
    let raf = 0, seen = false, was = -1
    const stops = [...stage.current!.querySelectorAll<HTMLElement>('.l-stop')], n = WALK.length
    const go = () => {
      raf = 0
      if (!seen || !box.current) return
      const b = box.current!.getBoundingClientRect(), W = stage.current!.clientWidth, H = stage.current!.clientHeight
      const p = clamp(-b.top / (box.current!.offsetHeight - H)) * (n - 1), i = Math.min(n - 1, Math.floor(p + 1e-6)), f = p - i, k = ease((f - 0.34) / 0.5)
      const a = RM[WALK[i].at], c = RM[WALK[Math.min(n - 1, i + 1)].at], q = a.map((v, j) => mix(v, c[j], k)), A = look(a, W, H), B = look(c, W, H), back = Math.sin(Math.PI * k) * (i ? 0.34 : 0)      // step back a little between rooms
      const z = Math.exp(mix(A.l, B.l, k) - back)
      lens.current!.style.transform = `translate3d(${A.x - mix(A.cx, B.cx, k) * z}px, ${A.y - mix(A.cy, B.cy, k) * z}px, 0) scale(${z})`
      Object.assign(spot.current!.style, { left: `${q[0] * 100}%`, top: `${q[1] * 100}%`, width: `${(q[2] - q[0]) * 100}%`, height: `${(q[3] - q[1]) * 100}%`, opacity: String(i ? 1 : k) })
      stops.forEach((s, j) => {
        const o = j === i ? 1 - ease((f - 0.36) / 0.15) : j === i + 1 ? ease((f - 0.52) / 0.2) : 0
        s.style.opacity = String(o); s.style.visibility = o > 0.01 ? 'visible' : 'hidden'; s.style.transform = `translateY(${(j === i ? -22 : 22) * (1 - o)}px)`
      })
      const at = k > 0.5 ? Math.min(n - 1, i + 1) : i
      if (at !== was) { was = at; setCur(at) }
    }
    const ask = () => { raf ||= requestAnimationFrame(go) }
    const io = new IntersectionObserver(([x]) => { seen = x.isIntersecting; if (seen) { setNear(true); ask() } }, { rootMargin: '60% 0px' })
    io.observe(box.current!); addEventListener('scroll', ask, { passive: true }); addEventListener('resize', ask)
    return () => { cancelAnimationFrame(raf); io.disconnect(); removeEventListener('scroll', ask); removeEventListener('resize', ask) }
  }, [])
  return (
    <section className="l-walk" id="rooms" ref={box} aria-label="The rooms, one by one"><div className="l-stage" ref={stage}>
      <div className="l-lens" ref={lens} style={{ width: RW, height: RH }}>{near && <img src={close} width={RW} height={RH} alt="Inside the price tag: lamplit rooms for sales, costs, tax, new plants, cash and debt, a library of filings, and a lit door at the bottom." />}<div className="l-spot" ref={spot} /></div>
      <div className="l-veil" />
      {WALK.map((s) => <div className="l-stop" key={s.at}><h2>{s.head}</h2><p>{s.text}</p></div>)}
      <div className="l-sum" aria-hidden="true">{SUM.map((x, i) => <span key={x.room} className={`${reached[i] <= cur ? 'on' : ''}${reached[i] === cur ? ' at' : ''}`}>{x.text}</span>)}</div>
    </div></section>
  )
}

/* ---------------------------------------------------------------- what is built for each company */
const MODELS: [string, string, string][] = [
  ['Filings', 'filings', 'Up to five years of accounts, line by line, each with its source.'],
  ['Ratio analysis', 'analysis', 'Margins, returns, debt and working capital, year by year.'],
  ['Three-statement model', 'statements', 'Income statement, balance sheet and cash flow, five years ahead, in balance every year.'],
  ['DCF valuation', 'valuation', 'Cost of capital, three stages of cash flow and a terminal value, down to one share.'],
  ['Scenarios and sensitivity', 'cases', 'Bear, base and bull, and which assumption moves the answer most.'],
  ['Reverse DCF', 'cases', 'The growth that today’s price is already counting on.'],
  ['Comparable companies', 'peers', 'What rivals trade at, and what that would make this one worth.'],
  ['Excel model and report', '', 'A workbook with its formulas live, and a research report where we studied the company by hand.']]

function Models() {
  return (
    <section className="l-models" id="models"><div className="l-in">
      <h2>The full model is behind every price.</h2><p className="l-lede">What an analyst builds in a spreadsheet, built already, and open to change. Pick a part to see it for Asian Paints.</p>
      <ul>{MODELS.map(([name, tab, says]) => <li key={name}><a href={`#/company/asian_paints${tab && `/${tab}`}`}><strong>{name}</strong><span>{says}</span></a></li>)}</ul>
    </div></section>
  )
}

/* ---------------------------------------------------------------- a made-up company to play with */
type Knobs = { g: number; m: number; w: number }
const BASE: Knobs = { g: 10, m: 12, w: 11.5 }
/** Five years at the chosen growth, ten slowing to 4%, then 4% for ever. New sales need money: a quarter of profit earned on it. */
export function madeUp({ g, m, w }: Knobs) {
  const ask = w / 100, slow = 0.04, earns = 0.25, pv: number[] = []
  let sales = 100, after = 0
  for (let y = 1; y <= 15; y++) {
    const up = y <= 5 ? g / 100 : g / 100 + ((slow - g / 100) * (y - 5)) / 10
    sales *= 1 + up
    const profit = (sales * m) / 100
    pv.push((profit * (1 - Math.min(0.95, up / earns))) / (1 + ask) ** y)
    if (y === 15) after = (profit * (1 + slow) * (1 - slow / earns)) / (ask - slow) / (1 + ask) ** 15
  }
  return { pv, after, all: pv.reduce((a, b) => a + b, 0) + after }
}
const FIRST = madeUp(BASE), TOP = Math.max(...FIRST.pv) * 3.1, WIDE = 4.4
const KNOBS: { k: keyof Knobs; label: string; min: number; max: number; step: number; show: (v: number) => string }[] = [
  { k: 'g', label: 'Sales grow each year by', min: 2, max: 18, step: 0.5, show: (v) => `${v}%` },
  { k: 'm', label: 'Profit kept from every 100 of sales', min: 4, max: 24, step: 0.5, show: String },
  { k: 'w', label: 'Return its owners ask for', min: 8, max: 16, step: 0.25, show: (v) => `${v}%` }]

function Try() {
  const [v, setV] = useState(BASE), r = useMemo(() => madeUp(v), [v])
  const same = KNOBS.every(({ k }) => v[k] === BASE[k]), d = r.all / FIRST.all - 1, n = Math.round(Math.abs(d) * 100), tall = Math.max(1, (Math.max(...r.pv) / TOP) * 1.02, (r.after / (TOP * WIDE)) * 1.02)
  return (
    <section className="l-try" id="try"><div className="l-in">
      <h2>Change one thing.</h2><p className="l-lede">This is a made-up company, and the sum runs here on the page. Move a tag and see how much of the answer was resting on it.</p>
      <div className="l-grid">
        <div>{KNOBS.map(({ k, label, min, max, step, show }) => <div className="l-knob" key={k}><label htmlFor={`k-${k}`}>{label}<output>{show(v[k])}</output></label>
          <input id={`k-${k}`} type="range" min={min} max={max} step={step} value={v[k]} style={{ '--p': `${((v[k] - min) / (max - min)) * 100}%` } as React.CSSProperties} aria-valuetext={show(v[k])} onChange={(e) => setV({ ...v, [k]: parseFloat(e.target.value) })} /></div>)}
          <button className="l-back" disabled={same} onClick={() => setV(BASE)}>Put it back</button></div>
        <div><p className="l-says-so" aria-live="polite">{same ? `${Math.round((r.after / r.all) * 100)}% of what it is worth comes after year 15.` : n < 1 ? 'Worth about the same as before.' : d >= 1 ? `Worth ${(1 + d).toFixed(1)} times what it was.` : `Worth ${n}% ${d > 0 ? 'more' : 'less'} than before.`}</p>
          <div className="l-bars" aria-hidden="true">{r.pv.map((p, i) => <i key={i} style={{ transform: `scaleY(${Math.max(0.004, p / TOP / tall)})` }} />)}<i className="l-rest" style={{ height: `${Math.max(1, (r.after / (TOP * WIDE) / tall) * 100)}%` }} /></div>
          <div className="l-axis"><span>Cash of the next 15 years, in today’s money</span><span>Everything after</span></div></div>
      </div>
    </div></section>
  )
}

/* ---------------------------------------------------------------- questions, the way in, the foot of the page */
function Answers({ members }: { members: boolean }) {
  const [u] = useUniverse(), india = u?.rows.filter((r) => r.cc !== 'US').length, usa = u?.rows.filter((r) => r.cc === 'US').length
  const all = fmt.num(india ?? 2663), us = fmt.num(usa ?? 700), built = fmt.num(u?.models ?? 2647)
  const qa = [['Which companies can I open?', `All ${all} on the main board of India’s National Stock Exchange, and the ${us} largest companies on Nasdaq and the New York Stock Exchange. ${built} of them have a full model. The rest show why there is no model yet.`],
    ['Does AI make up the numbers?', 'No. Every figure comes from a filing, from a market price, or from a formula you can read. AI never sets an assumption or a value.'],
    ['What can I change?', 'Any assumption: growth, costs, tax, the cost of capital and more. The whole model works itself out again, and our figures stay on the page beside yours.'],
    ['Can I take a model with me?', `Yes, as an Excel workbook with its formulas live, so you can trace every cell, and as a PDF summary.${members ? ' Downloads need a free account.' : ''}`],
    ['Is it free?', members ? 'Yes. You can look around without an account.' : 'Yes, and you do not need an account.'],
    ['Should I buy a share because of it?', 'No. It shows you the working. The judgement is yours, and the rules behind the models are strict and can be wrong. It is for education, not investment advice.']]
  return <section className="l-ask" id="answers"><div className="l-in"><h2>Straight answers.</h2><dl>{qa.map(([q, a]) => <div key={q}><dt>{q}</dt><dd>{a}</dd></div>)}</dl></div></section>
}

function Door({ onOpen }: { onOpen: () => void }) {
  const box = useRef<HTMLElement>(null), img = useRef<HTMLImageElement>(null)
  useEffect(() => {
    let raf = 0
    const go = () => {
      raf = 0
      if (!box.current) return
      const b = box.current.getBoundingClientRect(), W = box.current.clientWidth, H = innerHeight, m = phone(W), q = RM.price
      if (b.top > H || b.bottom < 0) return
      const z = ((m ? W : W * 0.62) / ((q[2] - q[0]) * RW)) * mix(0.86, 1.06, calm() ? 0.7 : clamp(1 - b.top / H)), cx = (q[0] * 0.62 + q[2] * 0.38) * RW, cy = (q[1] * 0.45 + q[3] * 0.55) * RH
      img.current!.style.width = `${RW * z}px`; img.current!.style.transform = `translate(${(m ? W * 0.5 : W * 0.72) - cx * z}px, ${(m ? H * 0.26 : H * 0.6) - cy * z}px)`
    }
    const ask = () => { raf ||= requestAnimationFrame(go) }
    ask(); addEventListener('scroll', ask, { passive: true }); addEventListener('resize', ask)
    return () => { cancelAnimationFrame(raf); removeEventListener('scroll', ask); removeEventListener('resize', ask) }
  }, [])
  return (
    <section className="l-door" ref={box}><div className="l-view"><img ref={img} src={close} alt="" loading="lazy" /></div><div className="l-veil" />
      <div className="l-in"><div className="l-go"><h2>The door is open.</h2><p>Pick a company and walk through its price, one room at a time.</p>
        <div className="l-find"><Finder big prices={false} hint="Name or symbol" button="Open CompThesis" onOpen={onOpen} /></div>
        <p className="l-names">Try<a href="#/company/asian_paints">Asian Paints</a><a href="#/company/hdfc_bank">HDFC Bank</a><a href="#/company/coalindia">Coal India</a></p></div></div>
    </section>
  )
}

/** The front page: a price tag you can look inside, and three ways in. It names companies but never a price or a value. */
export function Landing() {
  const acc = useAccount(), members = acc.ready && acc.enabled      // a copy without accounts has nothing to sign in to
  const enter = () => { if (members) location.hash = '/sign-up'; else { acc.open(); location.hash = '/' } }
  return (
    <div className="land">
      <main><Hero onOpen={enter} members={members} /><Walk /><Models /><Try /><Answers members={members} /><Door onOpen={enter} /></main>
      <footer><div className="l-in"><Brand /><button onClick={enter}>Companies</button><a href="#/models">Models</a><span>Made by <a href="https://devansh-techn.github.io">Devansh Singh</a>, Mumbai</span>
        <p>For education only, not investment advice. The author is not a SEBI-registered adviser or research analyst.</p></div></footer>
    </div>
  )
}

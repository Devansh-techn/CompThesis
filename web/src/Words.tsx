import { useEffect, useRef, useState } from 'react'
import { useAccount } from './account'
import { Brand } from './brand'

const WIDE = [['Anyone can', 'name a price.'], ['Few can show', 'the working.']]
const TALL = [['Anyone', 'can name', 'a price.'], ['Few can', 'show the', 'working.']]

/** The saying. A price anyone can name stays hollow; the sentence about the working fills in, line by line, until it is solid. */
export function Saying({ tall = false, as: Tag = 'h1' }: { tall?: boolean; as?: 'h1' | 'p' }) {
  const ref = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches || !matchMedia('(hover: hover)').matches) return
    let id = 0
    const on = (e: PointerEvent) => { cancelAnimationFrame(id); id = requestAnimationFrame(() => { ref.current?.style.setProperty('--slide', `${((e.clientX + e.clientY) / 9).toFixed(1)}px`) }) }
    addEventListener('pointermove', on)
    return () => { cancelAnimationFrame(id); removeEventListener('pointermove', on) }
  }, [])
  return (
    <Tag className="saying" ref={ref}>
      <span className="sr">Anyone can name a price. Few can show the working.</span>
      {(tall ? TALL : WIDE).map((lines, k) => <span key={k} className={k ? 'solid' : 'hollow'} aria-hidden="true">{lines.map((l, i) => <i key={l} style={{ animationDelay: `${350 + i * 260}ms` }}>{l}</i>)}</span>)}
    </Tag>
  )
}

/** The front page: words and a way in. */
export function Words() {
  const acc = useAccount(), shut = acc.ready && !acc.enabled      // a copy without accounts has nothing to sign in to
  const [tall, setTall] = useState(() => innerWidth < 700 && innerHeight > innerWidth)
  useEffect(() => { const f = () => setTall(innerWidth < 700 && innerHeight > innerWidth); addEventListener('resize', f); return () => removeEventListener('resize', f) }, [])
  return (
    <div className="words">
      <header className="masthead wrap"><Brand />{!shut && acc.ready && <nav aria-label="Main"><a href="#/sign-in">Sign in</a></nav>}</header>
      <main className="wrap">
        <Saying tall={tall} />
        {shut ? <button className="cta" onClick={() => { acc.open(); location.hash = '/' }}>Open CompThesis</button> : <a className="cta" href="#/sign-up">Create an account</a>}
      </main>
    </div>
  )
}

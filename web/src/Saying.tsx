import { useEffect, useRef } from 'react'

const LINES = [['Anyone can', 'name a price.'], ['Few can show', 'the working.']]

/** The saying. A price anyone can name stays hollow; the sentence about the working fills in, line by line, until it is solid. */
export function Saying() {
  const ref = useRef<HTMLParagraphElement>(null)
  useEffect(() => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches || !matchMedia('(hover: hover)').matches) return
    let id = 0
    const on = (e: PointerEvent) => { cancelAnimationFrame(id); id = requestAnimationFrame(() => { ref.current?.style.setProperty('--slide', `${((e.clientX + e.clientY) / 9).toFixed(1)}px`) }) }
    addEventListener('pointermove', on)
    return () => { cancelAnimationFrame(id); removeEventListener('pointermove', on) }
  }, [])
  return (
    <p className="saying" ref={ref}>
      <span className="sr">Anyone can name a price. Few can show the working.</span>
      {LINES.map((lines, k) => <span key={k} className={k ? 'solid' : 'hollow'} aria-hidden="true">{lines.map((l, i) => <i key={l} style={{ animationDelay: `${350 + i * 260}ms` }}>{l}</i>)}</span>)}
    </p>
  )
}

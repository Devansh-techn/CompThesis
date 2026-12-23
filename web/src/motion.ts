import { useEffect, useRef, useState, type RefObject } from 'react'

export const clamp = (v: number, a = 0, b = 1) => Math.min(b, Math.max(a, v))
export const mix = (a: number, b: number, t: number) => a + (b - a) * t
export const smooth = (t: number) => { const x = clamp(t); return x * x * (3 - 2 * x) }

export function useStill() {
  const q = '(prefers-reduced-motion: reduce)'
  const [still, set] = useState(() => matchMedia(q).matches)
  useEffect(() => { const m = matchMedia(q), on = () => set(m.matches); m.addEventListener('change', on); return () => m.removeEventListener('change', on) }, [])
  return still
}

/** How far a section has scrolled, 0 to 1, eased a little so a mouse wheel does not make it jump.
 *  pinned: from its top reaching the top of the window to its end reaching the bottom. Otherwise: while it crosses the window. */
export function useScroll(ref: RefObject<HTMLElement | null>, pinned = true) {
  const [p, setP] = useState(0)
  useEffect(() => {
    let now = -1, id = 0
    const target = () => {
      const r = ref.current?.getBoundingClientRect()
      if (!r) return 0
      return clamp(pinned ? -r.top / Math.max(r.height - innerHeight, 1) : (innerHeight - r.top) / (innerHeight + r.height))
    }
    const step = () => {
      const t = target()
      now = now < 0 ? t : now + (t - now) * 0.2
      if (Math.abs(t - now) < 0.0004) now = t
      setP(now)
      id = now === t ? 0 : requestAnimationFrame(step)
    }
    const kick = () => { if (!id) id = requestAnimationFrame(step) }
    kick()
    addEventListener('scroll', kick, { passive: true }); addEventListener('resize', kick)
    return () => { removeEventListener('scroll', kick); removeEventListener('resize', kick); cancelAnimationFrame(id) }
  }, [ref, pinned])
  return p
}

/** True once the element has come into view, and stays true. */
export function useSeen<T extends HTMLElement>(margin = '0px 0px -20% 0px') {
  const ref = useRef<T>(null)
  const [seen, set] = useState(false)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { set(true); io.disconnect() } }, { rootMargin: margin })
    io.observe(el)
    return () => io.disconnect()
  }, [margin])
  return [ref, seen] as const
}

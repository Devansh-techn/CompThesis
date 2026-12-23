import { useEffect, useState } from 'react'

/** The reader's own guess, kept while they move around the page and into the sign-in. */
const KEY = 'ct-guess', EVENT = 'ct-guess'
const read = () => { try { const v = Number(sessionStorage.getItem(KEY)); return v > 0 ? v : null } catch { return null } }
export function useGuess() {
  const [g, setG] = useState<number | null>(read)
  useEffect(() => {
    const on = () => setG(read())
    window.addEventListener(EVENT, on)
    return () => window.removeEventListener(EVENT, on)
  }, [])
  const save = (v: number) => { try { sessionStorage.setItem(KEY, String(v)) } catch { /* private window */ } setG(v); window.dispatchEvent(new Event(EVENT)) }
  return [g, save] as const
}

import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent } from 'react'
import { api, fmt, type Row1, type Universe, tally } from './api'
import { Search } from './icons'

const plain = (s: string) => s.toLowerCase().replace(/&/g, 'and').replace(/[^a-z0-9 ]/g, '')
type Entry = { r: Row1; sym: string; name: string }

/** The list of every company, fetched once and shared by the page and the search box. */
let once: Promise<Universe> | null = null
export function useUniverse() {
  const [u, setU] = useState<Universe | null>(null), [err, setErr] = useState<string | null>(null)
  useEffect(() => { once ??= api.universe(); once.then(setU).catch((e: Error) => { once = null; setErr(e.message) }) }, [])
  return [u, err] as const
}

/** Symbol first, then the start of the name, then the start of any word in it, then anywhere. Larger companies break ties. */
function best(all: Entry[], text: string, n = 8): Row1[] {
  const q = plain(text).trim(), tight = q.replace(/ /g, '')
  if (!q) return []
  const score = (e: Entry) => e.sym === tight ? 0 : e.name.startsWith(q) ? 1 : e.sym.startsWith(tight) ? 2 : e.name.includes(` ${q}`) ? 3 : q.length > 2 && (e.name.includes(q) || e.name.replace(/ /g, '').includes(tight)) ? 4 : 9
  return all.map((e, i) => ({ e, i, s: score(e) })).filter((x) => x.s < 9).sort((a, b) => a.s - b.s || a.i - b.i).slice(0, n).map((x) => x.e.r)
}

type FinderProps = { big?: boolean; prices?: boolean; hint?: string; button?: string; onOpen?: () => void }
/** The search box. With a button, what was typed opens that company; an empty box goes in by the front door. */
export function Finder({ big = false, prices = true, hint, button, onOpen }: FinderProps) {
  const [u, err] = useUniverse()
  const [text, setText] = useState(''), [open, setOpen] = useState(false), [at, setAt] = useState(0)
  const id = useId(), box = useRef<HTMLDivElement>(null)
  const all = useMemo(() => (u?.rows ?? []).map((r) => ({ r, sym: plain(r.sym).replace(/ /g, ''), name: plain(r.name) })), [u])
  const hits = useMemo(() => best(all, text), [all, text])
  useEffect(() => setAt(0), [text])
  useEffect(() => { box.current?.querySelector('[aria-selected=true]')?.scrollIntoView({ block: 'nearest' }) }, [at])
  useEffect(() => {
    const shut = (e: Event) => { if (e.type === 'hashchange') { setText(''); setOpen(false) } else if (!box.current?.contains(e.target as Node)) setOpen(false) }
    addEventListener('pointerdown', shut); addEventListener('hashchange', shut)
    return () => { removeEventListener('pointerdown', shut); removeEventListener('hashchange', shut) }
  }, [])
  const go = (r?: Row1) => { if (r) { tally('search', r.id); location.hash = `/company/${r.id}` } }
  const key = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); setOpen(true); setAt((i) => (hits.length ? (i + (e.key === 'ArrowDown' ? 1 : hits.length - 1)) % hits.length : 0)) }
    else if (e.key === 'Enter') { e.preventDefault(); if (text.trim()) go(hits[at]); else onOpen?.() }
    else if (e.key === 'Escape') { if (open && text) { setOpen(false) } else setText('') }
  }
  const show = open && !!text.trim()
  return (
    <div className={`finder${big ? ' big' : ''}`} ref={box}>
      <Search />
      <input type="search" role="combobox" aria-label="Find a company" aria-expanded={show} aria-controls={`${id}-l`} aria-autocomplete="list" aria-activedescendant={show && hits[at] ? `${id}-${at}` : undefined}
        placeholder={hint ?? (big ? 'Name, NSE symbol or US ticker' : 'Find a company')} value={text} autoComplete="off" spellCheck={false} onChange={(e) => { setText(e.target.value); setOpen(true) }} onFocus={() => setOpen(true)} onKeyDown={key} />
      {button && <button className="cta" type="button" onClick={() => { if (hits.length) go(hits[at]); else if (text.trim()) setOpen(true); else onOpen?.() }}>{button}</button>}
      {show && <div className="hits">
        <ul id={`${id}-l`} role="listbox" aria-label="Companies">{hits.map((r, i) => (
          <li key={r.id} id={`${id}-${i}`} role="option" aria-selected={i === at}><a href={`#/company/${r.id}`} tabIndex={-1} onClick={() => tally('search', r.id)} onPointerMove={() => setAt(i)}><span>{r.name}<small>{r.sym}{r.cc === 'US' ? ', US' : ''}{r.ind ? `, ${r.ind}` : ''}</small></span><span className="num">{!prices || r.price == null ? '' : fmt.price(r.price, r.cc)}</span></a></li>))}</ul>
        {!hits.length && <p role="status">{err ? `The list did not load (${err}). Reload the page.` : !u ? 'Loading the list' : 'No company matches. Covered: the NSE’s main board and the largest Nasdaq and NYSE companies. Companies listed only on the BSE or the SME board are not.'}</p>}
      </div>}
    </div>
  )
}

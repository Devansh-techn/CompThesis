import { useEffect, useRef, useState } from 'react'
import { api, fmt, type CompanyListItem, type Features } from './api'
import { BankView } from './BankView'
import { CompanyView } from './CompanyView'
import { ExtractView } from './ExtractView'
import { Home } from './Home'
import { Chevron } from './icons'

type View = { kind: 'home' } | { kind: 'company'; id: string } | { kind: 'extract' }

function parse(hash: string): View {
  const h = hash.replace(/^#\/?/, '')
  if (h.startsWith('company/')) return { kind: 'company', id: h.slice(8) }
  if (h === 'extract') return { kind: 'extract' }
  return { kind: 'home' }
}

export function Masthead({ list, view, features }: { list: CompanyListItem[] | null; view: View; features: Features | null }) {
  const menu = useRef<HTMLDetailsElement>(null)
  useEffect(() => {
    const close = (e: Event) => { if (menu.current && (e.type === 'hashchange' || (e instanceof KeyboardEvent ? e.key === 'Escape' : !menu.current.contains(e.target as Node)))) menu.current.open = false }
    const ev = ['hashchange', 'pointerdown', 'keydown'] as const
    ev.forEach((x) => window.addEventListener(x, close))
    return () => ev.forEach((x) => window.removeEventListener(x, close))
  }, [])
  return (
    <header className="masthead">
      <a className="brand" href="#/">CompThesis</a>
      <nav aria-label="Main">
        <details className="menu" ref={menu}>
          <summary>Companies<Chevron /></summary>
          <div className="menu-list">
            {list?.filter((c) => !c.error).map((c) => (
              <a key={c.id} href={`#/company/${c.id}`} aria-current={view.kind === 'company' && view.id === c.id ? 'page' : undefined}>{c.short_name ?? c.name}<span className={`rate-${c.rating}`}>{fmt.rating(c.rating ?? '')}</span></a>
            ))}
          </div>
        </details>
        {features?.extract && <a href="#/extract" aria-current={view.kind === 'extract' ? 'page' : undefined}>Read a filing</a>}
      </nav>
    </header>
  )
}

export default function App() {
  const [view, setView] = useState<View>(parse(location.hash))
  const [list, setList] = useState<CompanyListItem[] | null>(null)
  const [features, setFeatures] = useState<Features | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => {
    const on = () => setView(parse(location.hash))
    window.addEventListener('hashchange', on)
    api.companies().then(setList).catch((e: Error) => setErr(e.message))
    api.features().then(setFeatures).catch(() => {})
    return () => window.removeEventListener('hashchange', on)
  }, [])
  const co = view.kind === 'company' ? list?.find((c) => c.id === view.id) : undefined
  useEffect(() => {
    window.scrollTo(0, 0)
    document.title = co ? `${co.short_name ?? co.name}: ${fmt.inr(co.value_per_share)} against ${fmt.price(co.price)}, CompThesis` : view.kind === 'extract' ? 'Read a filing, CompThesis' : 'CompThesis: what Indian companies are worth, from their filings'
  }, [view, co])
  const top = <Masthead list={list} view={view} features={features} />
  const others = list?.filter((c) => !c.error && c.id !== co?.id) ?? []
  return (
    <>
      {err ? (
        <div className="cover wait"><div className="wrap">{top}<p className="error" role="alert">The server did not answer ({err}). If you run CompThesis yourself, start it with: uvicorn api.app:app. Otherwise wait a minute and reload the page.</p></div></div>
      ) : view.kind === 'home' ? <Home top={top} list={list} />
        : view.kind === 'extract' ? <ExtractView top={top} enabled={features?.extract ?? null} />
          : !list ? <div className="cover wait"><div className="wrap">{top}</div></div>
            : !co || co.error ? <div className="cover wait"><div className="wrap">{top}<p className="error" role="alert">{co?.error ? `This company's model did not load: ${co.error}` : 'There is no company at this address. Pick one from the Companies menu.'}</p></div></div>
              : co.engine === 'bank' ? <BankView key={co.id} id={co.id} co={co} top={top} /> : <CompanyView key={co.id} id={co.id} co={co} top={top} localAi={!!features?.local_ai} />}
      <footer><div className="wrap">
        {co && others.length > 0 && <p style={{ marginBottom: 16, color: 'var(--ink)' }}>Read next: {others.map((c, i) => <span key={c.id}>{i > 0 && ' or '}<a href={`#/company/${c.id}`}>{c.short_name ?? c.name}</a></span>)}</p>}
        <p>For education only, not investment advice. The author is not a SEBI-registered adviser or research analyst.</p>
      </div></footer>
    </>
  )
}

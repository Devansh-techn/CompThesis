import { useEffect, useRef, useState } from 'react'
import { api, fmt, type CompanyListItem, type Features } from './api'
import { CompanyPage, isTab, TABS } from './CompanyPage'
import { ExtractView } from './ExtractView'
import { Home } from './Home'
import { Chevron } from './icons'
import { ModelsPage } from './ModelsPage'
import type { Tab } from './api'

type View = { kind: 'home' } | { kind: 'company'; id: string; tab: Tab } | { kind: 'models'; at?: string } | { kind: 'extract' }

function parse(hash: string): View {
  const h = hash.replace(/^#\/?/, '')
  const [page, a, b = 'overview'] = h.split('/')
  if (page === 'company' && a) return { kind: 'company', id: a, tab: isTab(b) ? b : 'overview' }
  if (page === 'models') return { kind: 'models', at: a }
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
        <a href="#/models" aria-current={view.kind === 'models' ? 'page' : undefined}>Models</a>
        {features?.extract && <a className="wide" href="#/extract" aria-current={view.kind === 'extract' ? 'page' : undefined}>Read a filing</a>}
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
    const part = view.kind === 'models' && view.at ? document.getElementById(view.at) : null
    if (part) part.scrollIntoView(); else window.scrollTo(0, 0)
  }, [view])
  useEffect(() => {
    const tab = view.kind === 'company' && view.tab !== 'overview' ? ` ${TABS.find(([k]) => k === view.tab)![1].toLowerCase()}` : ''
    document.title = co ? `${co.short_name ?? co.name}${tab}: ${fmt.inr(co.value)} against ${fmt.price(co.price)}, CompThesis`
      : view.kind === 'extract' ? 'Read a filing, CompThesis' : view.kind === 'models' ? 'The models, CompThesis' : 'CompThesis: valuation models for Indian companies, from their filings'
  }, [view, co])
  const top = <Masthead list={list} view={view} features={features} />
  const others = list?.filter((c) => !c.error && c.id !== co?.id) ?? []
  return (
    <>
      {err ? (
        <div className="cover wait"><div className="wrap">{top}<p className="error" role="alert">The server did not answer ({err}). If you run CompThesis yourself, start it with: uvicorn api.app:app. Otherwise wait a minute and reload the page.</p></div></div>
      ) : view.kind === 'home' ? <Home top={top} list={list} />
        : view.kind === 'models' ? <ModelsPage top={top} list={list} extract={!!features?.extract} />
        : view.kind === 'extract' ? <ExtractView top={top} enabled={features?.extract ?? null} />
          : !list ? <div className="cover wait"><div className="wrap">{top}</div></div>
            : !co || co.error ? <div className="cover wait"><div className="wrap">{top}<p className="error" role="alert">{co?.error ? `This company's model did not load: ${co.error}` : 'There is no company at this address. Pick one from the Companies menu.'}</p></div></div>
              : <CompanyPage key={co.id} id={co.id} tab={view.tab} co={co} top={top} localAi={!!features?.local_ai} />}
      <footer><div className="wrap">
        {co && others.length > 0 && <p style={{ marginBottom: 16, color: 'var(--ink)' }}>Read next: {others.map((c, i) => <span key={c.id}>{i > 0 && ' or '}<a href={`#/company/${c.id}`}>{c.short_name ?? c.name}</a></span>)}</p>}
        {features?.extract && <p><a href="#/extract">Read a filing</a> of your own</p>}
        <p>For education only, not investment advice. The author is not a SEBI-registered adviser or research analyst.</p>
      </div></footer>
    </>
  )
}

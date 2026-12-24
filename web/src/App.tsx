import { useEffect, useRef, useState } from 'react'
import { api, fmt, type Accounts, type CompanyListItem, type Features, type Landing } from './api'
import { AccountProvider, useAccount } from './account'
import { Brand } from './brand'
import { AccountPage, type Mode } from './AccountPage'
import { CompanyPage, isTab, TABS } from './CompanyPage'
import { ExtractView } from './ExtractView'
import { Home } from './Home'
import { Chevron } from './icons'
import { LandingPage } from './LandingPage'
import { ModelsPage } from './ModelsPage'
import type { Tab } from './api'

type View = { kind: 'home' } | { kind: 'company'; id: string; tab: Tab } | { kind: 'models'; at?: string } | { kind: 'extract' } | { kind: 'account'; mode: Mode }

function parse(hash: string): View {
  const h = hash.replace(/^#\/?/, '')
  const [page, a, b = 'overview'] = h.split('/')
  if (page === 'company' && a) return { kind: 'company', id: a, tab: isTab(b) ? b : 'overview' }
  if (page === 'models') return { kind: 'models', at: a }
  if (h === 'extract') return { kind: 'extract' }
  if (h === 'sign-in' || h === 'sign-up' || h === 'forgot' || h === 'reset') return { kind: 'account', mode: h }
  return { kind: 'home' }
}

/** One menu that closes on Escape, on a click elsewhere and when the page changes. */
function useMenu() {
  const menu = useRef<HTMLDetailsElement>(null)
  useEffect(() => {
    const close = (e: Event) => { if (menu.current && (e.type === 'hashchange' || (e instanceof KeyboardEvent ? e.key === 'Escape' : !menu.current.contains(e.target as Node)))) menu.current.open = false }
    const ev = ['hashchange', 'pointerdown', 'keydown'] as const
    ev.forEach((x) => window.addEventListener(x, close))
    return () => ev.forEach((x) => window.removeEventListener(x, close))
  }, [])
  return menu
}

function Me() {
  const acc = useAccount(), menu = useMenu(), p = acc.person
  if (!p) return null
  const out = () => { void acc.signOut().then(() => { location.hash = '/' }) }
  if (p.guest) return acc.enabled ? <a href="#/sign-in">Sign in</a> : <button onClick={out}>Leave</button>
  return (
    <details className="menu me" ref={menu}>
      <summary aria-label={`Account: ${p.name ?? p.email}`}>{(p.name ?? p.email ?? '').split(/[ @]/)[0]}<Chevron /></summary>
      <div className="menu-list"><p>{p.email}</p><button onClick={out}>Sign out</button></div>
    </details>
  )
}

export function Masthead({ list, view, features }: { list: CompanyListItem[] | null; view: View; features: Features | null }) {
  const menu = useMenu()
  return (
    <header className="masthead">
      <Brand />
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
        <Me />
      </nav>
    </header>
  )
}

export default function App() {
  const [boot, setBoot] = useState<{ features: Features; accounts: Accounts | null } | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => { api.health().then(setBoot).catch((e: Error) => setErr(e.message)) }, [])
  return <AccountProvider accounts={err ? null : boot ? boot.accounts : undefined}><Pages features={boot?.features ?? null} down={err} /></AccountProvider>
}

/** Anyone sees the landing page. Everything else asks for a sign-in first, then carries on to the page that was wanted. */
function Pages({ features, down }: { features: Features | null; down: string | null }) {
  const acc = useAccount()
  const [view, setView] = useState<View>(parse(location.hash))
  const [land, setLand] = useState<Landing | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const next = useRef('/')
  useEffect(() => {
    const on = () => { const v = parse(location.hash); if (v.kind !== 'account') next.current = location.hash.replace(/^#/, '') || '/'; setView(v) }
    window.addEventListener('hashchange', on)
    api.landing().then(setLand).catch((e: Error) => setErr(e.message))
    return () => window.removeEventListener('hashchange', on)
  }, [])
  useEffect(() => { if (acc.recovery) location.hash = '/reset' }, [acc.recovery])
  const inside = !!acc.person, member = inside && !acc.person?.guest, guarded = view.kind === 'company' || view.kind === 'models' || view.kind === 'extract'
  useEffect(() => {
    if (!acc.ready) return
    if (!inside && guarded && !acc.enabled) { acc.open(); return }     // nothing to sign in to: a shared link opens straight away
    if (!inside && guarded) { next.current = location.hash.replace(/^#/, ''); location.replace('#/sign-in') }
    if (member && view.kind === 'account' && view.mode !== 'reset') location.replace(`#${next.current}`)
  }, [acc, inside, member, guarded, view])
  const account = view.kind === 'account' && !(member && view.mode !== 'reset') ? view.mode : null
  useEffect(() => {
    if (inside && !account) return
    scrollTo(0, 0)
    document.title = account ? `${{ 'sign-in': 'Sign in', 'sign-up': 'Create an account', forgot: 'Reset your password', reset: 'Choose a new password' }[account]}, CompThesis` : 'CompThesis: what Indian companies are worth, worked out in the open'
  }, [inside, account])

  if (!acc.ready && (guarded || view.kind === 'account')) return <div className="cover wait" aria-busy="true"><div className="wrap" /></div>
  if (account) return <AccountPage key={account} mode={account} land={land} next={next.current} />
  if (!inside) return <LandingPage land={land} error={err ?? down} />
  return <Inside view={view} features={features} />
}

function Inside({ view, features }: { view: View; features: Features | null }) {
  const acc = useAccount()
  const [list, setList] = useState<CompanyListItem[] | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => { api.companies().then(setList).catch((e: Error) => setErr(e.message)) }, [])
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
        <div className="cover wait"><div className="wrap">{top}<p className="error" role="alert">The server did not answer ({err}). {/^(localhost|127\.)/.test(location.hostname) ? 'Start it with: uvicorn api.app:app' : 'Wait a minute, then reload the page.'}</p></div></div>
      ) : view.kind === 'home' ? <Home top={top} list={list} />
        : view.kind === 'models' ? <ModelsPage top={top} list={list} extract={!!features?.extract} />
        : view.kind === 'extract' ? <ExtractView top={top} enabled={features?.extract ?? null} />
          : !list ? <div className="cover wait"><div className="wrap">{top}</div></div>
            : !co || co.error ? <div className="cover wait"><div className="wrap">{top}<p className="error" role="alert">{co?.error ? `This company’s model did not load: ${co.error}` : 'There is no company at this address. Pick one from the Companies menu.'}</p></div></div>
              : view.kind === 'company' && <CompanyPage key={co.id} id={co.id} tab={view.tab} co={co} top={top} localAi={!!features?.local_ai && !(acc.enabled && acc.person?.guest)} />}
      <footer><div className="wrap">
        {co && others.length > 0 && <p style={{ marginBottom: 16, color: 'var(--ink)' }}>Read next: {others.map((c, i) => <span key={c.id}>{i > 0 && ' or '}<a href={`#/company/${c.id}`}>{c.short_name ?? c.name}</a></span>)}</p>}
        {features?.extract && <p><a href="#/extract">Read a filing</a> of your own</p>}
        <p>Made by <a href="https://devansh-techn.github.io">Devansh Singh</a>, Mumbai.</p>
        <p>For education only, not investment advice. The author is not a SEBI-registered adviser or research analyst.</p>
      </div></footer>
    </>
  )
}

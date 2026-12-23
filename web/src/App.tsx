import { useEffect, useState } from 'react'
import { api, fmt, type CompanyListItem } from './api'
import { BankView } from './BankView'
import { CompanyView } from './CompanyView'
import { ExtractView } from './ExtractView'
import { Logo } from './icons'

type View = { kind: 'home' } | { kind: 'company'; id: string } | { kind: 'extract' }

function parse(hash: string): View {
  const h = hash.replace(/^#\/?/, '')
  if (h.startsWith('company/')) return { kind: 'company', id: h.slice(8) }
  if (h === 'extract') return { kind: 'extract' }
  return { kind: 'home' }
}

function Home({ list }: { list: CompanyListItem[] | null }) {
  const dates = [...new Set((list ?? []).map((c) => c.price_date).filter(Boolean) as string[])]
  return (
    <>
      <div className="header"><div><h1>What are these companies worth?</h1>
        <p className="subtitle intro">CompThesis values Indian listed companies from their annual reports. Each one has a financial model you can change, an Excel workbook with live formulas, and a research report.</p></div></div>
      <section className="card" aria-labelledby="cov">
        <div className="card-head"><h2 id="cov">Companies covered</h2>{dates.length === 1 && <span className="meta">NSE closing prices, {fmt.date(dates[0])}</span>}</div>
        {!list ? <div className="skeleton" style={{ height: 120 }} /> : (
          <div className="table-wrap">
            <table className="co-table">
              <thead><tr><th scope="col">Company</th><th scope="col">Price</th><th scope="col">Fair value</th><th scope="col">Rating</th><th scope="col">Upside</th><th scope="col">Method</th></tr></thead>
              <tbody>
                {list.map((c) => c.error ? (
                  <tr key={c.id}><td>{c.id}</td><td colSpan={5} className="l neg">Project failed to load: {c.error}</td></tr>
                ) : (
                  <tr key={c.id} className="co-row" onClick={() => (location.hash = `#/company/${c.id}`)}>
                    <td><a href={`#/company/${c.id}`}>{c.name}</a> <span className="src">{c.ticker}</span></td>
                    <td>{fmt.inr(c.price, 2)}</td><td>{fmt.inr(c.value_per_share)}</td>
                    <td><span className={`badge ${c.rating}`}>{c.rating}</span></td>
                    <td className={(c.upside ?? 0) < 0 ? 'neg' : 'pos'}>{fmt.pct(c.upside)}</td>
                    <td>{c.method}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="src">BUY at 15% or more above the price, SELL at 10% or more below, HOLD in between.</p>
      </section>
      <div className="grid" style={{ marginTop: 16 }}>
        <section className="card span-6" aria-labelledby="how"><h2 id="how">How a value is worked out</h2>
          <ol className="steps">
            <li><strong>Read the filings.</strong> Statements are copied line by line from the annual reports and must add up to the reported totals.</li>
            <li><strong>Forecast five years.</strong> Each assumption, such as growth or margins, is written down with its reason.</li>
            <li><strong>Value the business.</strong> Industrial companies use a three-stage discounted cash flow. Banks use residual income: book value plus profit above the cost of equity.</li>
            <li><strong>Test the answer.</strong> Sensitivity tables, model checks and what today's price would need to be true.</li>
          </ol>
        </section>
        <section className="card span-6" aria-labelledby="src"><h2 id="src">Where the numbers come from</h2>
          <dl className="origins">
            <dt>Past financials</dt><dd>Company annual reports. The latest quarter comes from company presentations or press coverage, as cited in each report</dd>
            <dt>Share prices</dt><dd>Yahoo Finance (NSE closes), stored on the date shown, not live</dd>
            <dt>Peers and shareholding</dt><dd>Company filings where available, otherwise data sites named on each report's sources page</dd>
            <dt>Forecasts and fair values</dt><dd>CompThesis estimates. They change with the assumptions, so try the what-if sliders on any company page</dd>
          </dl>
        </section>
      </div>
      <p className="src" style={{ marginTop: 16 }}>Educational use only; not investment advice. The author is not a SEBI-registered adviser or research analyst.</p>
    </>
  )
}

export default function App() {
  const [view, setView] = useState<View>(parse(location.hash))
  const [list, setList] = useState<CompanyListItem[] | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => {
    const on = () => setView(parse(location.hash))
    window.addEventListener('hashchange', on)
    api.companies().then(setList).catch((e: Error) => setErr(e.message))
    return () => window.removeEventListener('hashchange', on)
  }, [])
  useEffect(() => { window.scrollTo(0, 0) }, [view])
  const current = (v: View) => (JSON.stringify(v) === JSON.stringify(view) ? 'page' : undefined)
  return (
    <>
      <header className="topbar">
        <a className="brand" href="#/" style={{ color: '#fff', textDecoration: 'none' }}><Logo />CompThesis</a>
        <nav className="nav" aria-label="Main">
          <button aria-current={current({ kind: 'home' })} onClick={() => (location.hash = '#/')}>Companies</button>
          {list?.filter((c) => !c.error).map((c) => (
            <button key={c.id} aria-current={current({ kind: 'company', id: c.id })} onClick={() => (location.hash = `#/company/${c.id}`)}>{c.ticker}</button>
          ))}
          <button aria-current={current({ kind: 'extract' })} onClick={() => (location.hash = '#/extract')}>Extract from PDF</button>
        </nav>
        <span className="spacer" />
        <span className="note">Educational use · not investment advice</span>
      </header>
      <main>
        {err && <div className="error" role="alert">Cannot reach the API ({err}). Start it with: uvicorn api.app:app</div>}
        {view.kind === 'home' && <Home list={list} />}
        {view.kind === 'company' && (list?.find((c) => c.id === view.id)?.engine === 'bank' ? <BankView id={view.id} /> : list ? <CompanyView id={view.id} /> : null)}
        {view.kind === 'extract' && <ExtractView />}
      </main>
    </>
  )
}

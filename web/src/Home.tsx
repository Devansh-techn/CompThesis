import { useState, type ReactNode } from 'react'
import { fmt, type CompanyListItem } from './api'
import { covMax, CoverageRule, Key } from './rule'
import { Chain, Section } from './ui'

export function Home({ top, list }: { top: ReactNode; list: CompanyListItem[] | null }) {
  const ok = (list ?? []).filter((c) => !c.error)
  const dates = [...new Set(ok.map((c) => c.price_date).filter(Boolean) as string[])]
  const [pick, setPick] = useState<string | null>(null)
  const max = covMax(ok)
  const co = ok.find((c) => c.id === pick) ?? ok[0]
  return (
    <>
      <div className="cover"><div className="wrap">
        {top}
        <div className="hero">
          <div className="hero-text">
            <h1>From the annual report to a value, with every step open</h1>
            <p className="lede">CompThesis runs the models an equity analyst runs on Indian listed companies: statements, ratios, forecasts, cash flows, scenarios and rivals. Change any assumption and the whole chain runs again.</p>
          </div>
          <div className="sheets">
            {ok.filter((c) => c.cover).slice(0, 3).map((c) => (
              <a key={c.id} href={c.report ?? undefined} download><img src={c.cover!} width={840} height={1188} alt={`First page of the ${c.short_name} research report`} /></a>
            ))}
          </div>
        </div>
      </div></div>
      <main className="wrap">
        <Section id="chain" title="One chain of models" note={<>Each asks one question and passes its answer on. These are the live answers for the company you pick. <a href="#/models">What each model does</a></>}
          aside={<div className="pick" role="group" aria-label="Show answers for">{ok.map((c) => <button key={c.id} aria-pressed={c.id === co?.id} onClick={() => setPick(c.id)}>{c.short_name ?? c.name}</button>)}</div>}>
          {co ? <>
            <Chain links={co.chain ?? []} id={co.id} />
            <a className="sum" href={`#/company/${co.id}`}>
              <span><strong className="num">{fmt.inr(co.value)}</strong> against a price of {fmt.price(co.price)}</span><span className={`num rate-${co.rating}`}>{fmt.rating(co.rating ?? '')}</span>
              <CoverageRule price={co.price!} value={co.value!} name={co.short_name ?? co.name ?? ''} max={Math.max(1, co.value! / co.price!)} />
            </a>
          </> : <div style={{ height: 860 }} aria-busy={!list} />}
        </Section>
        <div className="cov-head">
          <h2>Our value as a share of today's price</h2>
          <Key items={[['solid', 'What our model supports'], ['hatch', 'What the price asks beyond it'], ['line', 'Low to high case']]} />
        </div>
        <div className="cov">
          <div className="cov-axis" aria-hidden="true">{[0, 0.25, 0.5, 0.75, 1].map((t) => <span key={t} style={{ left: `${(t / max) * 100}%` }}>{t === 1 ? 'Price, 100%' : fmt.pct(t, 0)}</span>)}</div>
          {!list && <div style={{ gridColumn: '1 / -1', height: 336 }} aria-busy="true" />}
          {list?.map((c) => c.error ? <p key={c.id} className="error" style={{ gridColumn: '1 / -1' }}>{c.id} did not load: {c.error}</p> : (
            <a key={c.id} className="cov-row" href={`#/company/${c.id}`}>
              <span><span className="cov-name">{c.short_name ?? c.name}</span><span className="cov-sub">{c.sector}. {c.method}</span></span>
              <CoverageRule price={c.price!} value={c.value!} low={c.low} high={c.high} name={c.short_name ?? c.name ?? ''} max={max} />
              <span className="cov-fig">
                <span className="num">{fmt.inr(c.value)}</span><span className={`num rate rate-${c.rating}`}>{fmt.rating(c.rating ?? '')}</span>
                <span>of {fmt.price(c.price)}</span><span>{fmt.pct(c.upside)}</span>
              </span>
            </a>))}
        </div>
        <p className="note" style={{ padding: '20px 0 72px' }}>
          {dates.length === 1 && `NSE closing prices on ${fmt.date(dates[0])}, stored and not live. `}Buy means our value is at least 15% above the price, Sell at least 10% below, Hold in between. The low and high cases are the bear and bull scenarios; for banks, a cost of equity one point higher and lower.
        </p>
        <Section id="from" title="Where the numbers come from">
          <dl className="origins">
            <div><dt>Past financials</dt><dd>Company annual reports. The latest quarter comes from company presentations or press coverage, as cited in each report</dd></div>
            <div><dt>Share prices</dt><dd>Yahoo Finance, NSE closes</dd></div>
            <div><dt>Peers and shareholding</dt><dd>Company filings where available, otherwise data sites named in each report's sources</dd></div>
            <div><dt>Forecasts and values</dt><dd>Our own estimates. They move with the assumptions, which is why the assumptions are yours to change</dd></div>
          </dl>
        </Section>
      </main>
    </>
  )
}

import type { ReactNode } from 'react'
import { fmt, type CompanyListItem } from './api'
import { COV_MAX, CoverageRule, Key } from './rule'
import { Section } from './ui'

export function Home({ top, list }: { top: ReactNode; list: CompanyListItem[] | null }) {
  const ok = (list ?? []).filter((c) => !c.error)
  const dates = [...new Set(ok.map((c) => c.price_date).filter(Boolean) as string[])]
  return (
    <>
      <div className="cover"><div className="wrap">
        {top}
        <div className="hero">
          <div className="hero-text">
            <h1>What the market pays, and what the filings support</h1>
            <p className="lede">CompThesis builds a full valuation of Indian listed companies from their annual reports, then measures the gap to the share price. Every model is open: change an assumption and the value moves.</p>
          </div>
          <div className="sheets">
            {ok.filter((c) => c.cover).slice(0, 3).map((c) => (
              <a key={c.id} href={c.report ?? undefined} download><img src={c.cover!} width={840} height={1188} alt={`First page of the ${c.short_name} research report`} /></a>
            ))}
          </div>
        </div>
      </div></div>
      <main className="wrap">
        <div className="cov-head">
          <h2>Our value as a share of today's price</h2>
          <Key items={[['solid', 'What our model supports'], ['hatch', 'What the price asks beyond it'], ['line', 'Low to high case']]} />
        </div>
        <div className="cov">
          <div className="cov-axis" aria-hidden="true">{[0, 0.25, 0.5, 0.75, 1].map((t) => <span key={t} style={{ left: `${(t / COV_MAX) * 100}%` }}>{t === 1 ? 'Price, 100%' : fmt.pct(t, 0)}</span>)}</div>
          {!list && <div style={{ gridColumn: '1 / -1', height: 336 }} aria-busy="true" />}
          {list?.map((c) => c.error ? <p key={c.id} className="error" style={{ gridColumn: '1 / -1' }}>{c.id} did not load: {c.error}</p> : (
            <a key={c.id} className="cov-row" href={`#/company/${c.id}`}>
              <span><span className="cov-name">{c.short_name ?? c.name}</span><span className="cov-sub">{c.sector}. {c.method}</span></span>
              <CoverageRule price={c.price!} value={c.value_per_share!} low={c.low} high={c.high} name={c.short_name ?? c.name ?? ''} />
              <span className="cov-fig">
                <span className="num">{fmt.inr(c.value_per_share)}</span><span className={`num rate rate-${c.rating}`}>{fmt.rating(c.rating ?? '')}</span>
                <span>of {fmt.price(c.price)}</span><span>{fmt.pct(c.upside)}</span>
              </span>
            </a>))}
        </div>
        <p className="note" style={{ padding: '20px 0 72px' }}>
          {dates.length === 1 && `NSE closing prices on ${fmt.date(dates[0])}, stored and not live. `}Buy means our value is at least 15% above the price, Sell at least 10% below, Hold in between. The low and high cases are the bear and bull scenarios; for banks, a cost of equity one point higher and lower.
        </p>
        <Section id="how" title="How a value is worked out" note="The same four steps for every company, and each report shows its own.">
          <ol className="steps">
            <li><h3>Read the filings</h3><p>Statements are copied line by line from the annual reports. They have to add up to the reported totals or the model stops.</p></li>
            <li><h3>Forecast five years</h3><p>Growth, margins and the rest are set year by year, each with its reason written beside it.</p></li>
            <li><h3>Value the business</h3><p>Industrial companies on the cash they generate, over three stages of growth. Banks on book value plus the profit they earn above their cost of equity.</p></li>
            <li><h3>Argue with the answer</h3><p>Sensitivity tables, model checks, and a plain statement of what would have to be true for today's price to be fair.</p></li>
          </ol>
        </Section>
        <Section id="from" title="Where the numbers come from">
          <dl className="origins">
            <dt>Past financials</dt><dd>Company annual reports. The latest quarter comes from company presentations or press coverage, as cited in each report</dd>
            <dt>Share prices</dt><dd>Yahoo Finance, NSE closes</dd>
            <dt>Peers and shareholding</dt><dd>Company filings where available, otherwise data sites named in each report's sources</dd>
            <dt>Forecasts and values</dt><dd>Our own estimates. They move with the assumptions, which is why the assumptions are yours to change</dd>
          </dl>
        </Section>
      </main>
    </>
  )
}

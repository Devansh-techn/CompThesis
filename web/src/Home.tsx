import { useMemo, useState, type ReactNode } from 'react'
import { fmt, unit, type CompanyListItem, type Row1 } from './api'
import { Finder, useUniverse } from './Finder'
import { covMax, CoverageRule, Key } from './rule'
import { Section } from './ui'

type Sort = 'mcap' | 'name' | 'low' | 'high' | 'need'
const SORTS: [Sort, string][] = [['mcap', 'Largest first'], ['name', 'By name'], ['high', 'Highest value for the price, largest 750'], ['low', 'Lowest value for the price, largest 750'], ['need', 'Least growth needed, largest 750']]
const ratio = (r: Row1) => (r.value && r.price ? r.value / r.price : null)
const by: Record<Sort, (a: Row1, b: Row1) => number> = {
  mcap: (a, b) => (b.mcap ?? 0) - (a.mcap ?? 0), name: (a, b) => a.name.localeCompare(b.name),
  high: (a, b) => (ratio(b) ?? -1) - (ratio(a) ?? -1), low: (a, b) => (ratio(a) ?? 1e9) - (ratio(b) ?? 1e9), need: (a, b) => (a.need ?? 1e9) - (b.need ?? 1e9),
}

function Everyone({ full }: { full: string[] }) {
  const [u, err] = useUniverse()
  // Ranked by value, the smallest companies crowd the top with the least reliable figures, so those orders keep to the 750 the NSE classifies.
  const [cc, setCc] = useState<'IN' | 'US'>('IN'), [ind, setInd] = useState(''), [sort, setSort] = useState<Sort>('mcap'), [n, setN] = useState(30)
  const here = useMemo(() => (u?.rows ?? []).filter((r) => (r.cc ?? 'IN') === cc), [u, cc])
  const inds = useMemo(() => [...new Set(here.map((r) => r.ind).filter(Boolean) as string[])].sort(), [here])
  const rows = useMemo(() => here.filter((r) => (ind ? r.ind === ind : sort === 'mcap' || sort === 'name' || !!r.ind)).sort(by[sort]), [here, ind, sort])
  const us = cc === 'US', mid = us ? u?.middle_us : u?.middle
  const pick = <T extends string>(set: (v: T) => void) => (e: { target: { value: string } }) => { set(e.target.value as T); setN(30) }
  return (
    <Section id="all" title={us ? 'The largest US companies' : 'Every company on the main board'} note={u ? <>{fmt.num(here.filter((r) => r.value).length)} of {fmt.num(here.length)} have a value today. The rest say why not on their own page.</> : undefined}
      aside={<div className="sift">
        <label>Market<select value={cc} onChange={(e) => { setCc(e.target.value as 'IN' | 'US'); setInd(''); setN(30) }}><option value="IN">India, NSE</option><option value="US">United States, Nasdaq and NYSE</option></select></label>
        <label>Industry<select value={ind} onChange={pick(setInd)}><option value="">All, with the unclassified</option>{inds.map((x) => <option key={x}>{x}</option>)}</select></label>
        <label>Order<select value={sort} onChange={pick<Sort>(setSort)}>{SORTS.map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>
      </div>}>
      {err ? <p className="error" role="alert">The list did not load ({err}). Reload the page.</p> : !u ? <div style={{ height: 1200 }} aria-busy="true" /> : <>
        {mid != null && <p className="body">One set of rules, run on what each company filed. Nobody has reviewed these models, so they carry no rating. The rules are strict: for the company in the middle they find {fmt.pct(mid, 0)} of its price. A company far from that is worth a closer look, not a purchase.</p>}
        <div className="scroll" tabIndex={0} role="group" aria-label="Table, scrolls sideways"><table className="all">
          <caption className="sr">{us ? 'The largest companies on Nasdaq and the NYSE' : 'Companies on the NSE main board'}</caption>
          <thead><tr><th scope="col">Company</th><th scope="col" className="t">Industry</th><th scope="col">Market value, {unit(cc)}</th><th scope="col">Price</th><th scope="col">Value by rule</th><th scope="col">Value ÷ price</th><th scope="col">Growth the price needs</th></tr></thead>
          <tbody>{rows.slice(0, n).map((r) => <tr key={r.id}>
            <th scope="row"><a href={`#/company/${r.id}`}>{r.name}</a><small>{r.sym}{full.includes(r.id) ? ', researched by hand' : ''}</small></th>
            <td className="t">{r.ind ?? ''}</td><td>{fmt.num(r.mcap, 0, cc)}</td><td>{fmt.price(r.price, cc)}</td><td>{r.value != null ? fmt.inr(r.value, r.value < 100 ? 2 : 0, cc) : r.floor != null ? <span className="floor" title="Net worth a share: the earnings rules give no value">{fmt.inr(r.floor, r.floor < 100 ? 2 : 0, cc)}<small> book</small></span> : <span className="none">none</span>}</td><td>{fmt.pct(ratio(r), 0)}</td><td>{r.need == null ? '–' : `${fmt.pct(r.need, 0)} a year`}</td></tr>)}</tbody>
        </table></div>
        {rows.length > n && <p><button className="btn" onClick={() => setN(n + 100)}>Show {Math.min(100, rows.length - n)} more of {fmt.num(rows.length - n)}</button></p>}
        {us ? <p className="note">Prices from Yahoo Finance, updated after every weekday close; figures from each company’s 10-K reports to the SEC. Where the earnings rules give no value, the list shows net worth a share, marked book. Industries are the SEC’s codes. Banks, insurers, REITs and other financial companies are valued on net worth and the return on it, for common shareholders. Growth needed is yearly, for ten years, with margins as they are.</p> : u.date && <p className="note">NSE closing prices on {fmt.date(u.date)}, updated after every weekday close. Where the earnings rules give no value, the list shows net worth a share, marked book. Industries are the NSE’s own, which it gives for its 750 largest companies. Growth needed is yearly, for ten years, with margins as they are.</p>}
      </>}
    </Section>
  )
}

export function Home({ top, list }: { top: ReactNode; list: CompanyListItem[] | null }) {
  const ok = (list ?? []).filter((c) => !c.error), max = covMax(ok)
  return (
    <>
      <div className="cover find"><div className="wrap">
        {top}
        <h1>Which company?</h1>
        <Finder big />
        <p>Any company on the NSE’s main board, and the largest on Nasdaq and the NYSE. Its filings, the model built from them, and every figure in it yours to change.</p>
      </div></div>
      <main className="wrap">
        <Section id="hand" title="Researched by hand" note="Annual reports read, sales built up business by business, rivals compared, and a report written." aside={<Key items={[['solid', 'Our value'], ['hatch', 'What the price asks beyond it'], ['line', 'Low to high case']]} />}>
          <div className="cov">
            {!list && <div style={{ gridColumn: '1 / -1', height: 388 }} aria-busy="true" />}
            {list?.map((c) => c.error ? <p key={c.id} className="error" style={{ gridColumn: '1 / -1' }}>{c.id} did not load: {c.error}</p> : (
              <a key={c.id} className="cov-row" href={`#/company/${c.id}`}>
                <span><span className="cov-name">{c.short_name ?? c.name}</span><span className="cov-sub">{c.sector}</span></span>
                <CoverageRule price={c.price!} value={c.value!} low={c.low!} high={c.high!} name={c.short_name ?? c.name ?? ''} max={max} tall />
                <span className="cov-fig">
                  <span className="num">{fmt.inr(c.value)}</span><span className={`num rate rate-${c.rating}`}>{fmt.rating(c.rating)}</span>
                  <span>of {fmt.price(c.price)}</span><span>{fmt.pct(c.upside)}</span>
                </span>
              </a>))}
          </div>
        </Section>
        <Everyone full={ok.map((c) => c.id)} />
        <Section id="from" title="Where the numbers come from">
          <dl className="origins">
            <div><dt>Results</dt><dd>What each Indian company filed with the NSE, line by line, in the exchange’s own form, and each US company’s 10-K reports to the SEC. For the three researched by hand, their annual reports</dd></div>
            <div><dt>Prices, shares, dividends</dt><dd>The NSE’s daily files. For US companies and the three researched by hand, Yahoo Finance, with shares from the SEC</dd></div>
            <div><dt>Values</dt><dd>Worked out here. They move with the assumptions, which is why the assumptions are yours to change</dd></div>
            <div><dt>Not covered</dt><dd>Companies listed only on the BSE, the NSE’s board for small companies, and smaller US companies</dd></div>
          </dl>
        </Section>
      </main>
    </>
  )
}

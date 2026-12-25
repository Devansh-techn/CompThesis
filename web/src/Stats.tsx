import { useEffect, useState, type ReactNode } from 'react'
import { fmt } from './api'

type Counts = { since?: string; totals?: Record<string, number>; by_day?: { day: string; open: number; download: number }[]; top?: { company: string; opens: number; downloads: number }[]; error?: string }

/** How the site is used, with no accounts: company pages opened, companies picked from search, files downloaded. */
export function Stats({ top }: { top: ReactNode }) {
  const [days, setDays] = useState(30), [c, setC] = useState<Counts | null>(null)
  useEffect(() => { setC(null); fetch(`/api/stats?days=${days}`).then((r) => r.json()).then(setC).catch(() => setC({ error: 'not reachable' })) }, [days])
  const t = c?.totals ?? {}, rows = c?.by_day ?? [], peak = Math.max(1, ...rows.map((r) => r.open + r.download))
  return (
    <div className="cover"><div className="wrap">{top}
      <section className="stats">
        <h1>Use of the site</h1>
        <label>Over the last <select value={days} onChange={(e) => setDays(+e.target.value)}>{[1, 7, 30, 90, 365].map((d) => <option key={d} value={d}>{d === 1 ? 'day' : `${d} days`}</option>)}</select></label>
        {!c ? <p aria-busy="true">Counting…</p> : c.error ? <p className="error" role="alert">The counts could not be read ({c.error}).</p> : <>
          <dl className="tally">
            <div><dt>Company pages opened</dt><dd className="num">{fmt.num(t.open ?? 0)}</dd></div>
            <div><dt>Picked from search</dt><dd className="num">{fmt.num(t.search ?? 0)}</dd></div>
            <div><dt>Files downloaded</dt><dd className="num">{fmt.num(t.download ?? 0)}</dd></div>
          </dl>
          {rows.length > 0 && <figure className="days" aria-label="Pages opened and files downloaded, by day">
            {rows.map((r) => <div key={r.day} title={`${fmt.date(r.day)}: ${r.open} opened, ${r.download} downloaded`}>
              <span style={{ height: `${(r.open / peak) * 100}%` }} className="o" /><span style={{ height: `${(r.download / peak) * 100}%` }} className="d" /></div>)}
          </figure>}
          {!!c.top?.length && <table className="data"><caption>Most opened companies</caption>
            <thead><tr><th scope="col">Company</th><th scope="col">Opened</th><th scope="col">Downloads</th></tr></thead>
            <tbody>{c.top.map((r) => <tr key={r.company}><th scope="row"><a href={`#/company/${r.company}`}>{r.company}</a></th><td className="num">{fmt.num(r.opens)}</td><td className="num">{fmt.num(r.downloads)}</td></tr>)}</tbody></table>}
          <p className="note">Counted with no accounts and nothing about the reader: only which company, and whether its page was opened, picked from search or a file downloaded.</p>
        </>}
      </section>
    </div></div>
  )
}

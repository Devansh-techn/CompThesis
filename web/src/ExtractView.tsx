import { useState, type ReactNode } from 'react'
import { useAccount } from './account'
import { api, fmt, type Extraction } from './api'
import { Check, Flag, Page } from './icons'
import { Section } from './ui'

const TITLES: Record<string, string> = { balance_sheet: 'Balance sheet', profit_and_loss: 'Profit and loss', cash_flow: 'Cash flow' }
const words = (k: string) => k.replace(/_/g, ' ').replace(/^./, (x) => x.toUpperCase())

export function ExtractView({ top, enabled }: { top: ReactNode; enabled: boolean | null }) {
  const [res, setRes] = useState<Extraction | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const [over, setOver] = useState(false)
  const [name, setName] = useState('')
  const run = (f?: File) => {
    if (!f) return
    setName(f.name); setBusy(true); setErr(null); setRes(null)
    api.extract(f).then(setRes).catch((e: Error) => setErr(e.message)).finally(() => setBusy(false))
  }
  const acc = useAccount(), guest = acc.enabled && !!acc.person?.guest
  const passed = res ? res.checks.filter((c) => c.ok).length : 0
  return (
    <>
      <div className="cover"><div className="wrap">
        {top}
        <div className="title"><div><h1>Read the statements out of an annual report</h1>
          <p className="sub">Give it a PDF and it finds the balance sheet, profit and loss and cash flow, reads two years of every line, and checks that they add up. Fixed rules, no AI.</p></div></div>
        {enabled && guest ? (
          <div className="gate"><p>Reading a filing of your own needs an account. It is free.</p><a className="cta" href="#/sign-up">Create an account</a></div>
        ) : enabled ? (
          <div className={`drop${over ? ' over' : ''}`} onDragOver={(e) => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)}
            onDrop={(e) => { e.preventDefault(); setOver(false); run(e.dataTransfer.files[0]) }}>
            <Page />
            <div aria-live="polite"><strong>{busy ? `Reading ${name}` : 'Drop a PDF here, or choose one'}</strong>
              <span>{busy ? 'A full annual report takes 10 to 30 seconds' : 'Up to 80 MB. Scanned pages cannot be read'}</span></div>
            <input type="file" accept="application/pdf" onChange={(e) => run(e.target.files?.[0])} aria-label="Choose a PDF to read" />
          </div>
        ) : enabled === null ? <div style={{ height: 154 }} /> : <p style={{ padding: '8px 0 56px', color: 'var(--cover-ink-2)' }}>Uploads are switched off on the public site. Run CompThesis on your own computer to use this page.</p>}
        {err && <p className="error" role="alert" style={{ marginBottom: 40 }}>{name} could not be read: {err}</p>}
      </div></div>
      <main className="wrap">
        {!res ? !busy && enabled && (
          <Section id="about" title="What you get back">
            <dl className="origins">
              <div><dt>Every line with its page</dt><dd>The label as the company printed it, the page it came from, and both years in ₹ crore</dd></div>
              <div><dt>13 checks</dt><dd>Totals, profit arithmetic and the cash movement all have to agree before you trust it</dd></div>
              <div><dt>What it leaves out</dt><dd>Figures that only appear in the notes, such as overdrafts netted against cash. Add those by hand</dd></div>
            </dl>
          </Section>
        ) : <>
          <Section id="xc" title={`${passed} of ${res.checks.length} checks passed`} note={`${name}. FY${res.years[0]} and FY${res.years[1]}, read in ${res.unit.replace('→', 'converted to')}.`}>
            <ul className="checks">{res.checks.map((c) => <li key={c.label} className={c.ok ? 'ok' : 'flag'}>{c.ok ? <Check /> : <Flag />}<div>{c.label}<span className="sr">{c.ok ? ', passed' : ', failed'}</span><span>{c.detail}</span></div></li>)}</ul>
          </Section>
          {Object.entries(res.statements).map(([kind, rows]) => (
            <Section key={kind} id={`x-${kind}`} title={TITLES[kind]} note={`Page ${res.pages[kind].join(', ')}. ${res.unmatched[kind] ? `${res.unmatched[kind]} other lines, such as subtotals, were read but not used.` : ''}`}>
              <div className="scroll" tabIndex={0} role="group" aria-label="Table, scrolls sideways"><table>
                <thead><tr><th scope="col">Line</th><th scope="col" className="t">As printed</th><th scope="col">Page</th><th scope="col">FY{res.years[0] % 100}</th><th scope="col">FY{res.years[1] % 100}</th></tr></thead>
                <tbody>{rows.map((r) => <tr key={r.key}><td>{words(r.key)}</td><td className="t">{r.label}</td><td>{r.page}</td><td>{fmt.num(r.current, 2)}</td><td>{fmt.num(r.prior, 2)}</td></tr>)}</tbody>
              </table></div>
            </Section>))}
        </>}
      </main>
    </>
  )
}

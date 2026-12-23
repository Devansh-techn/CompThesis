import { useRef, useState } from 'react'
import { api, fmt, type Extraction } from './api'
import { Check, Cross, Upload } from './icons'

const TITLES: Record<string, string> = { balance_sheet: 'Balance sheet', profit_and_loss: 'Profit and loss', cash_flow: 'Cash flow' }

export function ExtractView() {
  const [res, setRes] = useState<Extraction | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const [over, setOver] = useState(false)
  const [name, setName] = useState('')
  const input = useRef<HTMLInputElement>(null)
  const run = (f?: File) => {
    if (!f) return
    setName(f.name); setBusy(true); setErr(null); setRes(null)
    api.extract(f).then(setRes).catch((e: Error) => setErr(e.message)).finally(() => setBusy(false))
  }
  const passed = res ? res.checks.filter((c) => c.ok).length : 0
  return (
    <>
      <div className="header"><div><div className="kicker">Annual-report extraction</div><h1>Read statements from a PDF</h1>
        <div className="subtitle">Upload a consolidated-statements PDF or a full annual report. Rule-based, no AI: every value shows the page and label it came from.</div></div></div>
      <label className={`drop${over ? ' over' : ''}`} onDragOver={(e) => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); run(e.dataTransfer.files[0]) }}>
        <Upload />
        <strong>{busy ? `Reading ${name}…` : 'Drop a PDF here, or choose a file'}</strong>
        <span className="src">Text-layer PDFs only (no scans). Up to 80 MB. Large annual reports take 10–30 seconds.</span>
        <input ref={input} type="file" accept="application/pdf" style={{ position: 'absolute', width: 1, height: 1, opacity: 0 }}
          onChange={(e) => run(e.target.files?.[0])} aria-label="Choose a PDF to extract" />
      </label>
      {err && <div className="error" role="alert">Extraction failed: {err}</div>}
      {res && (
        <div className="grid" style={{ marginTop: 16 }}>
          <section className="card span-5" aria-labelledby="xc">
            <div className="card-head"><h2 id="xc">Checks</h2><span className="meta">{passed}/{res.checks.length} passed</span></div>
            <p className="src" style={{ marginTop: 0 }}>{name} · FY{res.years[0]} and FY{res.years[1]} · unit {res.unit} ·
              pages BS {res.pages.balance_sheet.join(', ')}, P&amp;L {res.pages.profit_and_loss.join(', ')}, CF {res.pages.cash_flow.join(', ')}</p>
            <ul className="checks">{res.checks.map((c) => (
              <li key={c.label} className={c.ok ? 'ok' : 'fail'}>{c.ok ? <Check /> : <Cross />}<div><div>{c.label}</div><div className="detail">{c.detail}</div></div></li>))}
            </ul>
            <p className="src">Lines read but not mapped (subtotals, OCI, notes): {Object.entries(res.unmatched).map(([k, n]) => `${TITLES[k]} ${n}`).join(' · ')}.
              Note-level items such as overdrafts netted in cash are added by hand.</p>
          </section>
          {Object.entries(res.statements).map(([kind, rows]) => (
            <section key={kind} className={`card ${kind === 'balance_sheet' ? 'span-7' : 'span-6'}`} aria-labelledby={`x-${kind}`}>
              <div className="card-head"><h2 id={`x-${kind}`}>{TITLES[kind]}</h2><span className="meta">₹ crore</span></div>
              <div className="table-wrap" style={{ maxHeight: 520, overflowY: 'auto' }}>
                <table>
                  <thead><tr><th scope="col">Key</th><th scope="col">Label in the filing</th><th scope="col">Page</th><th scope="col">FY{res.years[0]}</th><th scope="col">FY{res.years[1]}</th></tr></thead>
                  <tbody>{rows.map((r) => (
                    <tr key={r.key}><td>{r.key}</td><td className="l">{r.label}</td><td>{r.page}</td><td>{fmt.num(r.current, 2)}</td><td>{fmt.num(r.prior, 2)}</td></tr>))}
                  </tbody>
                </table>
              </div>
            </section>
          ))}
        </div>
      )}
    </>
  )
}

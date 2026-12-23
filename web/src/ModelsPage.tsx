import type { ReactNode } from 'react'
import type { CompanyListItem } from './api'
import { MODELS, type ModelInfo } from './models'
import { Section } from './ui'

const STAGES: [string, string[]][] = [
  ['Read', ['reader', 'reported']], ['Understand', ['ratios']], ['Forecast', ['drivers', 'statements']], ['Value', ['capital', 'dcf', 'ri']], ['Question', ['cases', 'reverse', 'peers']], ['Check', ['checks']],
]
const only: Record<string, string> = { dcf: 'Industrial companies', ri: 'Banks' }
const jump = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })

function Live({ m, list }: { m: ModelInfo; list: CompanyListItem[] }) {
  const rows = list.map((c) => ({ c, l: c.chain?.find((x) => m.match.includes(x.name)) })).filter((x) => x.l)
  if (!rows.length) return null
  return <div><h3>What it says today</h3><ul className="says">{rows.map(({ c, l }) => <li key={c.id}>{l!.sheet ? <a href={`#/company/${c.id}/${l!.tab}`}>{c.short_name ?? c.name}</a> : <span>{c.short_name ?? c.name}</span>}<span>{l!.out}</span></li>)}</ul></div>
}

export function ModelsPage({ top, list, extract }: { top: ReactNode; list: CompanyListItem[] | null; extract: boolean }) {
  const ok = (list ?? []).filter((c) => !c.error)
  return (
    <>
      <div className="cover"><div className="wrap">
        {top}
        <div className="title"><div><h1>The models behind every value</h1>
          <p className="sub">Each one answers a single question and hands its answer to the next. All of them are ordinary arithmetic you can follow, with no AI in the calculations.</p></div></div>
        <div className="map">{STAGES.map(([s, ids]) => (
          <div key={s}><span className="num">{s}</span>{ids.map((id) => {
            const m = MODELS.find((x) => x.id === id)!
            return <button key={id} onClick={() => { history.replaceState(null, '', `#/models/${id}`); jump(id) }}>{m.name}{only[id] && <small>{only[id]}</small>}</button>
          })}</div>))}
        </div>
      </div></div>
      <main className="wrap">
        {MODELS.map((m) => (
          <Section key={m.id} id={m.id} title={m.name} note={only[m.id] ? `${only[m.id]} only` : m.bank ? `For a bank: ${m.bank.charAt(0).toLowerCase()}${m.bank.slice(1)}` : undefined}>
            <p className="lead does">{m.does}</p>
            {(m.formula || m.bankFormula) && <div className="formulas">{m.formula?.map((f, i) => <p key={i}>{f}</p>)}{m.bankFormula?.map((f, i) => <p key={`b${i}`}><span>For a bank</span>{f}</p>)}</div>}
            <dl className="origins"><div><dt>What goes in</dt><dd>{m.goes}</dd></div><div><dt>Where it stops</dt><dd>{m.stops}</dd></div></dl>
            {m.tab === 'extract' ? (extract ? <p className="body"><a href="#/extract">Try it on a PDF</a></p> : null) : <Live m={m} list={ok} />}
          </Section>))}
        <Section id="ai" title="Where AI is used" note="Only on your own computer, and only for wording.">
          <p className="body">A free model running on your machine can reword the list of unusual movements. Its text is thrown away if it holds any figure that is not already in the findings. It never sets an assumption, a value or a rating.</p>
        </Section>
      </main>
    </>
  )
}

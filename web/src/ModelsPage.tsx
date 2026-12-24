import { useEffect, useState, type ReactNode } from 'react'
import { api, fmt, type CompanyListItem, type Landing } from './api'
import { Field } from './Field'
import { MODELS, type ModelInfo } from './models'
import { StorySection } from './StorySection'
import { Section } from './ui'

const STAGES: [string, string[]][] = [
  ['Read', ['reader', 'reported']], ['Understand', ['ratios']], ['Forecast', ['drivers', 'statements']], ['Value', ['capital', 'dcf', 'ri']], ['Question', ['cases', 'reverse', 'peers']], ['Check', ['checks']],
]
const only: Record<string, string> = { dcf: 'Industrial companies', ri: 'Banks, lenders and insurers' }
const jump = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })

function Live({ m, list }: { m: ModelInfo; list: CompanyListItem[] }) {
  const rows = list.map((c) => ({ c, l: c.chain?.find((x) => m.match.includes(x.name)) })).filter((x) => x.l)
  if (!rows.length) return null
  return <div><h3>What it says today</h3><ul className="says">{rows.map(({ c, l }) => <li key={c.id}>{l!.sheet ? <a href={`#/company/${c.id}/${l!.tab}`}>{c.short_name ?? c.name}</a> : <span>{c.short_name ?? c.name}</span>}<span>{l!.out}</span></li>)}</ul></div>
}

export function ModelsPage({ top, list, extract }: { top: ReactNode; list: CompanyListItem[] | null; extract: boolean }) {
  const ok = (list ?? []).filter((c) => !c.error)
  const [land, setLand] = useState<Landing | null>(null)
  useEffect(() => { api.landing().then(setLand).catch(() => { /* the page reads without the worked example */ }) }, [])
  const s = land?.story
  return (
    <>
      <div className="cover"><div className="wrap">
        {top}
        <div className="title"><div><h1>The models behind every value</h1>
          <p className="sub">Each one answers a single question and hands its answer to the next. All of them are ordinary arithmetic you can follow, with no AI in the calculations. {s && <a href="#/models/story" onClick={(e) => { e.preventDefault(); jump('story') }}>Watch one run, start to end</a>}</p></div></div>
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
            {m.id === 'reverse' && s && <Field s={s}>
              <h3>How wrong would we have to be about {s.name}?</h3>
              <p className="body">Each square is one full run of the model. We are at the dot. Darker squares come closer to {fmt.price(s.price)}, and only in the hatched corner is that a fair price. Drag the dot there and read off what you would have to believe.</p>
            </Field>}
          </Section>))}
        <Section id="rules" title="Models built by rule" note="For every company nobody here has read up on.">
          <p className="lead does">The same models, with the judgement replaced by one fixed set of rules. Two companies can be compared because both went through the same ones.</p>
          <ul className="risks">
            <li>Sales growth starts between the average of the years on file and the last one, from 0% to 20%, and moves halfway to 8%. It is never more than the company’s own profit can pay for.</li>
            <li>Costs, working capital and the plant each rupee of sales needs move from last year’s level to the average of the last three.</li>
            <li>Tax moves to 25.2%, the rate most Indian companies now pay.</li>
            <li>Beta is measured over two years of weekly prices against the Nifty 50, then moved a third of the way to 1.</li>
            <li>Growth for ever is 5% at most. New money earns halfway between what the business earns now and what it costs, 20% at most.</li>
            <li>For banks, lenders and insurers, the return on net worth starts at its recent average and settles halfway between that and what shareholders ask for.</li>
          </ul>
          <p className="body">Each rule writes the figures it used beside the assumption it sets, and every assumption can be changed. The rules cannot read a report, know a manager or see a new factory coming, so these models carry no rating.</p>
        </Section>
        <Section id="ai" title="Where AI is used" note="Only on your own computer, and only for wording.">
          <p className="body">A free model running on your machine can reword the list of unusual movements. Its text is thrown away if it holds any figure that is not already in the findings. It never sets an assumption, a value or a rating.</p>
        </Section>
      </main>
      {s && <StorySection s={s} />}
    </>
  )
}

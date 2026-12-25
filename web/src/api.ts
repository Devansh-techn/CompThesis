export type Tab = 'overview' | 'filings' | 'analysis' | 'forecast' | 'statements' | 'valuation' | 'cases' | 'peers' | 'checks'
export type Link = { tab: Tab; name: string; q: string; out: string; sheet: string | null }
/** Value, rating and range are missing when a model built by rule finds no value, and it never has a rating. */
export type Result = { value: number | null; fye: number | null; price: number | null; upside: number | null; rating: string | null; low: number | null; high: number | null; range_label: string; weighted: number | null; exit: number | null }

export type CompanyListItem = Partial<Result> & {
  id: string; error?: string; engine?: string; name?: string; ticker?: string; method?: string; price_date?: string | null
  short_name?: string | null; subtitle?: string | null; sector?: string | null; cover?: string | null; report?: string | null; chain?: Link[]; auto?: boolean
}

export type Row = { label: string; vals: (number | null)[]; f?: string; s?: 'total' | 'memo' | 'check'; note?: string; feeds?: string | null; id?: string }
export type Grid2 = { title: string; cols: string[]; fc: number | null; rows: Row[]; fs?: string[]; sources?: { year: number; text: string; url: string | null; fix?: boolean }[] }
export type Driver = { key: string; label: string; f: string; step?: number; hist: (number | null)[]; vals: number[]; model: number[]; note: string; locked?: boolean }
export type Input = { key: string; label: string; f: string; step: number; val: number; model: number; note: string }
export type Line = { label: string; v: number; f: string; total?: boolean; note?: string }
export type Heat = { id: string; title: string; corner: string; cf: string; rf: string; cols: number[]; rows: number[]; grid: (number | null)[][]; note?: string }
export type Lever = { key: string; target: 'lever' | 'input'; label: string; value: number; model: number; min: number; max: number; step: number; show: string; help: string }
export type Check = { group: string; label: string; ok: boolean; level: string; detail: string }
export type Prices = { date: string; close: number; index: number | null }[]
export type Implied = { label: string; low: number; mid: number; high: number }

/** The company in one minute: yearly series, every ₹100, and plain questions. Reported figures only, so it never moves with a case. */
export type Mini = { key: string; title: string; years: number[]; vals: (number | null)[]; f: string; kind: 'bars' | 'line'; line: string; other?: (number | null)[]; names?: [string, string]; breaks?: number[]; why?: string }
export type Hundred = { year: number; first: number | null; parts: { key: string; label: string; now: number; then: number | null }[]; profit: number; profit_then: number | null; from_sales: number; word: string }
export type Ask = { group: string; q: string; short: string; ok: boolean; a: string; rule: string }
export type GlanceT = { minute: Mini[]; hundred: Hundred | null; health: Ask[]; mix: { label: string; share: number }[]; mix_year: number }
export type OutlookRow = { label: string; vals: (number | null)[]; steps: { n: number; year: number; v: number | null; change: number | null }[]; ahead: number | null; past: { n: number; g: number }[] }
/** A share is worth `held + each × N` if the whole business is sold in `year` for N times that year's profit. */
export type Sale = { year: number; profit: number; held: number; each: number; own: number; need: number | null; now: number | null; kind: 'firm' | 'equity' }

export type Model = {
  id: string; engine: 'fcff' | 'bank' | 'equity' | 'none'; name: string; ticker: string; method: string; years: number[]; n_hist: number
  result: Result; statements: Grid2[]; drivers: { title: string; rows: Driver[] }[]; segments: Grid2 | null; ratios: Grid2[]
  charts: { title: string; kind: 'bars' | 'line'; vals: (number | null)[]; f: string }[]
  coc: Line[]; schedule: Grid2[]; terminal: Line[]; bridge: { label: string; v: number; total: boolean }[]
  flows: { years: number[]; vals: number[]; pv: number[]; n_solid: number } | null
  inputs: Input[]; fixed: Line[]; needs: { v: number; f: string; what: string; against: string }[]; grids: Heat[]
  scenarios: { name: string; p: number; growth: number; cogs: number; wacc: number; g: number; value: number; upside: number }[] | null
  multiples: Grid2 | null; subs?: Grid2
  peers: { cols: string[]; fs: string[]; rows: Row[]; implied: Implied[]; note: string; sources: { name: string; url: string | null; note: string }[] } | null
  checks: Check[]; chain: Link[]; limits: string[]; warnings: string[]; levers: Lever[]
  sale: Sale | null; outlook: { years: number[]; n_hist: number; rows: OutlookRow[] } | null
  auto?: boolean; reason?: string | null; floor?: { value: number; equity: number; fy: string; note: string } | null; elsewhere?: { text: string; url: string }[]; caveats?: string[]; place?: { below: number; middle: number; n: number } | null
}

/** The published model carries everything that does not change with the reader's assumptions as well. */
export type Published = Model & {
  reported: Grid2[]; reported_basis: string; segment_source: string | null
  flags: { items: { year: number; area: string; severity: string; text: string }[]; text: string } | null
  files: Record<string, string | null>; price_date: string | null; glance: GlanceT | null
  market: { meta?: { fifty_two_week_high?: number | null; fifty_two_week_low?: number | null }; prices?: Prices; source?: string; index?: string }
  content: { headline?: string; subtitle?: string; sector?: string; short_name?: string; thesis?: { title: string; text: string }[]
    risks_upside?: string[]; risks_downside?: string[]; monitorables?: string[]; error?: string }
}

export type Case = { levers: Record<string, number>; drivers: Record<string, number[]>; inputs: Record<string, number> }
export const NO_CASE: Case = { levers: {}, drivers: {}, inputs: {} }
export type Features = { extract: boolean; local_ai: boolean }
export type Accounts = { url: string; key: string }

export type Story = {
  id: string; name: string; price: number; value: number; price_date: string; years: number[]; n_hist: number; figures: number; totals: number; revenue: number[]; coc: number
  sheet: { title: string; cols: string[]; rows: { label: string; vals: (number | null)[]; total: boolean }[]; source: string }
  flows: { years: number[]; vals: number[]; pv: number[]; n_solid: number }; explicit: number; fade: number; terminal: number; enterprise: number; equity: number
  field: { growth: number[]; capital: number[]; values: number[][] }
}
export type Landing = { story: Story; companies: { id: string; name: string; price: number; value: number; method: string; cover: string | null }[]; reader: { matched: number; total: number } }

/** One company in the list of all of them. `need` is the yearly growth, for ten years, that would make the price fair. */
export type Row1 = { id: string; cc?: 'IN' | 'US'; date?: string | null; floor?: number | null; sym: string; name: string; ind: string | null; kind: string | null; price: number | null; value: number | null; mcap: number | null; need: number | null }
export type Universe = { rows: Row1[]; date: string | null; full: string[]; middle: number | null; middle_us?: number | null; models: number }

export type Extraction = {
  years: number[]; unit: string; pages: Record<string, string[]>
  checks: { label: string; ok: boolean; detail: string }[]
  statements: Record<string, { key: string; label: string; page: string; current: number; prior: number }[]>
  unmatched: Record<string, number>
}

/** Text from the models is typed with straight apostrophes; print the proper one. */
const tidy = (_: string, v: unknown) => typeof v === 'string' ? v.replace(/(\w)'(?=\w)|(s)'(?= )/g, '$1$2’') : v

async function j<T>(r: Response): Promise<T> {
  if (!r.ok) {
    if (r.status === 401 && !r.url.endsWith('/api/session')) window.dispatchEvent(new Event('ct-signed-out'))
    let msg = `${r.status} ${r.statusText}`
    try { const b = await r.json(); if (b.detail) msg = typeof b.detail === 'string' ? b.detail : JSON.stringify(b.detail) } catch { /* not JSON */ }
    throw new Error(msg)
  }
  return JSON.parse(await r.text(), tidy) as T
}

export const api = {
  universe: () => fetch('/api/universe').then(j<{ cols: string[]; rows: unknown[][]; date: string | null; full: string[]; middle: number | null; middle_us?: number | null; models: number }>).then((u): Universe => ({ ...u, rows: u.rows.map((r) => Object.fromEntries(u.cols.map((c, i) => [c, r[i]])) as Row1) })),
  companies: () => fetch('/api/companies').then(j<CompanyListItem[]>),
  company: (id: string) => fetch(`/api/companies/${id}`).then(j<Published>),
  run: (id: string, c: Case, signal?: AbortSignal) =>
    fetch(`/api/companies/${id}/case`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(c), signal }).then(j<Model>),
  health: () => fetch('/api/health').then(j<{ features: Features; accounts: Accounts | null }>),
  landing: () => fetch('/api/landing').then(j<Landing>),
  openSession: (token: string) => fetch('/api/session', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ token }) }).then(j<{ email: string | null; name: string | null }>),
  closeSession: () => fetch('/api/session', { method: 'DELETE' }).then(() => undefined),
  commentary: (id: string) => fetch(`/api/companies/${id}/commentary`).then(j<{ text: string; source: string; note?: string }>),
  extract: (file: File) => {
    const fd = new FormData(); fd.append('file', file)
    return fetch('/api/extract', { method: 'POST', body: fd }).then(j<Extraction>)
  },
}

const minus = (t: string) => t.replace('-', '\u2212')
/** The market the page is showing. Indian companies read in rupees and crore with Indian grouping, US ones in dollars and millions. */
type Mk = { s: string; u: string; l: string; cc: 'IN' | 'US' }
const MARKETS: Record<'IN' | 'US', Mk> = { IN: { s: '₹', u: 'crore', l: 'en-IN', cc: 'IN' }, US: { s: '$', u: 'million', l: 'en-US', cc: 'US' } }
let CUR: Mk = MARKETS.IN
/** Set by the company page before it draws, so every figure under it speaks the company's currency. */
export function setMarket(cc?: string | null) { CUR = MARKETS[cc === 'US' ? 'US' : 'IN'] }
export const market = () => CUR
/** "₹ crore" or "$ million". */
export const unit = (cc?: string | null) => { const m = cc ? MARKETS[cc === 'US' ? 'US' : 'IN'] : CUR; return `${m.s}\u00a0${m.u}` }
const mk = (cc?: string | null) => (cc ? MARKETS[cc === 'US' ? 'US' : 'IN'] : CUR)
const loc = (x: number, d: number, cc?: string | null) => x.toLocaleString(mk(cc).l, { minimumFractionDigits: d, maximumFractionDigits: d })

export const fmt = {
  pct: (x: number | null | undefined, d = 1) => (x == null || Number.isNaN(x) ? '–' : minus(`${(x * 100).toFixed(d)}%`)),
  pp: (x: number, d = 1) => (Math.abs(x) < 1e-9 ? 'as set' : `${x > 0 ? '+' : '\u2212'}${Math.abs(x * 100).toFixed(d)} pts`),
  /** Money a share: whole units from 100 up, with paise or cents below that. */
  inr: (x: number | null | undefined, d = x != null && x !== 0 && Math.abs(x) < 100 ? 2 : 0, cc?: string | null) => (x == null ? '–' : `${x < 0 ? '\u2212' : ''}${mk(cc).s}${loc(Math.abs(x), d, cc)}`),
  /** Prices keep their paise when they have any. */
  price: (x: number | null | undefined, cc?: string | null) => (x == null ? '–' : `${mk(cc).s}${loc(x, Number.isInteger(x) ? 0 : 2, cc)}`),
  num: (x: number | null | undefined, d = 0, cc?: string | null) => (x == null ? '–' : minus(loc(Math.abs(x) < 0.5 * 10 ** -d ? 0 : x, d, cc))),
  date: (s: string) => new Date(`${s}T00:00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }),
  rating: (r: string | null | undefined) => (r ? r.charAt(0) + r.slice(1).toLowerCase() : ''),
  /** Format codes shared with the server: n0 p1 x2 d0 r0 y0 pp. */
  by: (f: string | undefined, x: number | null | undefined): string => {
    if (x == null) return '–'
    const k = (f ?? 'n0')[0], d = Number((f ?? 'n0')[1])
    if (f === 'pp') return Math.abs(x) < 1e-9 ? 'none' : fmt.pp(x)
    return k === 'p' ? fmt.pct(x, d) : k === 'x' ? minus(`${x.toFixed(d)}x`) : k === 'r' ? fmt.inr(x, d) : k === 'y' ? `${x}` : fmt.num(x, d)
  },
}

/** The currency sign of the page's market. */
export const R = () => CUR.s
/** The unit of the page's market: crore or million. */
export const U = () => CUR.u

/** Counts a company page opened or picked from search. Sends only the kind and the company; never waits, never fails. */
export function tally(kind: 'open' | 'search', company: string) {
  try {
    if (navigator.webdriver) return       // test runs and other automated browsers are not readers
    const body = JSON.stringify({ kind, company })
    if (!navigator.sendBeacon?.('/api/count', new Blob([body], { type: 'application/json' }))) fetch('/api/count', { method: 'POST', body, headers: { 'Content-Type': 'application/json' }, keepalive: true }).catch(() => {})
  } catch { /* counting is never worth an error */ }
}

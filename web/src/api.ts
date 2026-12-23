export type CompanyListItem = {
  id: string; name?: string; ticker?: string; price?: number; value_per_share?: number
  upside?: number; rating?: string; weighted?: number | null; error?: string; engine?: string
  method?: string; price_date?: string | null; low?: number; high?: number
  short_name?: string | null; subtitle?: string | null; sector?: string | null; cover?: string | null; report?: string | null
}

export type Features = { extract: boolean; local_ai: boolean }

export type Content = { headline?: string; subtitle?: string; sector?: string; short_name?: string; thesis?: { title: string; text: string }[]
  risks_upside?: string[]; risks_downside?: string[]; error?: string }

export type Prices = { date: string; close: number; index: number | null }[]

export type Valuation = {
  value_per_share: number; value_per_share_fye: number; price: number; upside: number; rating: string
  wacc: number; ke: number; terminal_growth: number; ronic: number | null; beta: number
  risk_free_rate: number; equity_risk_premium: number
  enterprise_value: number; equity_value: number; pv_explicit: number; pv_fade: number; pv_terminal: number
  bridge: Record<string, number>; beyond_forecast_share: number; terminal_only_share: number | null
  shares: number; warnings: string[]
}

export type Company = {
  id: string; name: string; ticker: string; unit: string; currency: string
  years: number[]; n_hist: number
  financials: Record<string, number[]>; ratios: Record<string, (number | null)[]>
  valuation: Valuation
  scenarios: { name: string; probability: number; growth_delta: number; cogs_delta: number; wacc_delta: number
    tg_delta: number; value_per_share: number; upside: number }[]
  weighted: number
  implied: { wacc: number | null; terminal_growth: number | null; revenue_cagr_10y: number | null }
  sensitivity: { waccs: number[]; gs: number[]; grid: (number | null)[][] }
  drivers: Record<string, number[]>; driver_notes: Record<string, string>
  segments: null | { names: string[]; history: Record<string, Record<string, number>>; forecast: Record<string, number[]>;
    growth: Record<string, number[]> }
  checks: { validation: string[]; tieout_failures: string[] }
  market: { meta?: { fifty_two_week_high?: number; fifty_two_week_low?: number; source?: string; shareholding?: Record<string, number | string> };
    prices?: Prices }
  content: Content
  files: Record<string, string | null>
}

export type Overrides = { growth_delta: number; cogs_delta: number; wacc_delta: number; terminal_growth: number; ronic: number; fade_years: number }

export type Bank = {
  id: string; name: string; ticker: string; hist_years: number[]; years: number[]
  history: Record<string, (number | null)[]>; forecast: Record<string, number[]>
  drivers: Record<string, number[]>; driver_notes: Record<string, string>
  valuation: { value_per_share: number; value_per_share_fye: number; price: number; upside: number; rating: string; ke: number
    terminal_growth: number; long_run_roe: number; beta: number; risk_free_rate: number; bv0: number; pv_ri: number; pv_terminal_premium: number
    bank_equity_value: number; subsidiaries_value: number; holdco_discount: number; equity_value: number
    subsidiaries: { name: string; stake: number; value: number; basis: string; attributable: number; after_discount: number }[]
    pb_at_price: number; justified_pb: number; implied_long_run_roe: number | null; implied_ke: number | null; warnings: string[] }
  sensitivity: { ke: number[]; roe_lr: number[]; grid: number[][] }
  market: { meta?: { fifty_two_week_high?: number; fifty_two_week_low?: number }; prices?: Prices }
  files: Record<string, string | null>; content: Content
  peers?: { subject: string; basis: string; median: Record<string, number>; implied: { pb: { mid: number }; pe: { mid: number } }
    rows: { ticker: string; name: string; mcap: number; pb: number; pe: number; roe: number; gnpa: number; beta: number; ke_capm: number; ke_implied: number }[] } | null
}

export type BankOverrides = { ke_delta: number; long_run_roe: number; terminal_growth: number; growth_delta: number; nim_delta: number; credit_cost_delta: number }
export type BankWhatIf = { value_per_share: number; upside: number; rating: string; ke: number; justified_pb: number; roe_last: number; pat_last: number; warnings: string[] }

export type Extraction = {
  years: number[]; unit: string; pages: Record<string, string[]>
  checks: { label: string; ok: boolean; detail: string }[]
  statements: Record<string, { key: string; label: string; page: string; current: number; prior: number }[]>
  unmatched: Record<string, number>
}

async function j<T>(r: Response): Promise<T> {
  if (!r.ok) {
    let msg = `${r.status} ${r.statusText}`
    try { const b = await r.json(); if (b.detail) msg = typeof b.detail === 'string' ? b.detail : JSON.stringify(b.detail) } catch { /* not JSON */ }
    throw new Error(msg)
  }
  return r.json() as Promise<T>
}

export type Flags = {
  flags: { year: number; area: string; severity: 'watch' | 'notable'; text: string }[]
  commentary: { text: string; source: string; note?: string; rejected_numbers?: string[] }
}

export const api = {
  flags: (id: string, ai = false) => fetch(`/api/companies/${id}/flags?ai=${ai}`).then(j<Flags>),
  companies: () => fetch('/api/companies').then(j<CompanyListItem[]>),
  company: (id: string) => fetch(`/api/companies/${id}`).then(j<Company>),
  bank: (id: string) => fetch(`/api/companies/${id}`).then(j<Bank>),
  features: () => fetch('/api/health').then(j<{ features: Features }>).then((h) => h.features),
  revalue: (id: string, o: Overrides, signal?: AbortSignal) =>
    fetch(`/api/companies/${id}/revalue`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(o), signal })
      .then(j<{ valuation: Valuation; revenue: number[]; ebitda_margin: number[] }>),
  revalueBank: (id: string, o: BankOverrides, signal?: AbortSignal) =>
    fetch(`/api/companies/${id}/revalue-bank`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(o), signal })
      .then(j<BankWhatIf>),
  extract: (file: File) => {
    const fd = new FormData(); fd.append('file', file)
    return fetch('/api/extract', { method: 'POST', body: fd }).then(j<Extraction>)
  },
}

const minus = (t: string) => t.replace('-', '\u2212')

export const fmt = {
  pct: (x: number | null | undefined, d = 1) => (x == null || Number.isNaN(x) ? '–' : minus(`${(x * 100).toFixed(d)}%`)),
  pp: (x: number, d = 1) => (Math.abs(x) < 1e-9 ? 'as modelled' : `${x > 0 ? '+' : '\u2212'}${Math.abs(x * 100).toFixed(d)} pts`),
  inr: (x: number | null | undefined, d = 0) => (x == null ? '–' : minus(`₹${x.toLocaleString('en-IN', { minimumFractionDigits: d, maximumFractionDigits: d })}`)),
  /** Prices keep their paise when they have any. */
  price: (x: number | null | undefined) => (x == null ? '–' : `₹${x.toLocaleString('en-IN', Number.isInteger(x) ? {} : { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`),
  num: (x: number | null | undefined, d = 0) => (x == null ? '–' : minus(x.toLocaleString('en-IN', { minimumFractionDigits: d, maximumFractionDigits: d }))),
  date: (s: string) => new Date(`${s}T00:00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }),
  rating: (r: string) => r.charAt(0) + r.slice(1).toLowerCase(),
}

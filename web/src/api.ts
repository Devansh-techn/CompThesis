export type CompanyListItem = {
  id: string; name?: string; ticker?: string; price?: number; value_per_share?: number
  upside?: number; rating?: string; weighted?: number | null; error?: string; engine?: string
  method?: string; price_date?: string | null
}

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
    prices?: { date: string; close: number; index: number | null }[] }
  content: { headline?: string; subtitle?: string; sector?: string; thesis?: { title: string; text: string }[]
    risks_upside?: string[]; risks_downside?: string[]; error?: string }
  files: Record<string, string | null>
}

export type Overrides = { growth_delta: number; cogs_delta: number; wacc_delta: number; terminal_growth: number; ronic: number; fade_years: number }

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

export const fmt = {
  pct: (x: number | null | undefined, d = 1) => (x == null || Number.isNaN(x) ? '–' : `${(x * 100).toFixed(d)}%`),
  pp: (x: number, d = 1) => `${x >= 0 ? '+' : ''}${(x * 100).toFixed(d)}pp`,
  inr: (x: number | null | undefined, d = 0) => (x == null ? '–' : `₹${x.toLocaleString('en-IN', { minimumFractionDigits: d, maximumFractionDigits: d })}`),
  date: (s: string) => new Date(`${s}T00:00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }),
  num: (x: number | null | undefined, d = 0) => (x == null ? '–' : x.toLocaleString('en-IN', { minimumFractionDigits: d, maximumFractionDigits: d })),
  mult: (x: number | null | undefined) => (x == null ? '–' : `${x.toFixed(1)}x`),
}

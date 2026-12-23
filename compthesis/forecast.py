"""Integrated three-statement forecast.

Mechanics (all per forecast year t, prev = year t-1):
  revenue_t      = revenue_{t-1} * (1 + growth_t)
  cogs, sga      = revenue_t * pct
  depreciation_t = dep_rate_t * net_ppe_{t-1}
  other_income_t = cash_yield_t * (cash_{t-1} + investments_{t-1})   (opening balances: no circularity)
  interest_t     = interest_rate_t * total_debt_{t-1}  (incl. lease liabilities; opening balance)
  share_of_associates held at the last actual value; associate dividends = share * associates_payout
  (cash, in other investing); investments_in_associates grows by share - dividends; the share itself is
  non-cash so it is deducted from CFO. Exceptional items forecast at zero. Goodwill held flat.
  NCI share of profit = NI * last actual NCI/NI ratio; NCI balance grows by that share * (1 - payout).
  investments, lease liabilities, other non-current items and minority interest held flat.
  tax_t          = max(0, PBT_t) * tax_rate_t
  receivables    = revenue * days / 365 ; inventory, payables = cogs * days / 365
  other CA / CL  = revenue * pct
  capex_t        = revenue_t * capex_pct_t ; net_ppe_t = net_ppe_{t-1} + capex_t - depreciation_t
  CFO_t          = NI_t + depreciation_t - share_of_associates_t - change in NWC_t
  dividends_t    = max(0, NI_t) * payout_t
  long_term_debt = prev + net_borrowing_t ; short_term_debt held flat
  equity_t       = equity_{t-1} + NI_t - dividends_t
  cash_t         = cash_{t-1} + net cash flow_t      <- cash comes from the cash flow statement,
                                                        NOT a balance sheet plug, so the balance
                                                        check is a genuine integrity test.
"""
from __future__ import annotations

from typing import Dict, List

from .ratios import hist_driver_series
from .schema import DAYS, DRIVER_KEYS, Drivers, Financials, add_derived

import statistics


def forecast(hist: Financials, drivers: Drivers) -> Financials:
    """Return a Financials with the historical actuals followed by ``drivers.horizon`` forecast years."""
    H = drivers.horizon
    h = hist.r
    r: Dict[str, List[float]] = {k: list(v) for k, v in h.items() if k in _input_keys()}

    cash = h["cash"][-1]
    ppe = h["net_ppe"][-1]
    debt = h["total_debt"][-1]
    st = h["short_term_debt"][-1]
    lt = h["long_term_debt"][-1]
    equity = h["equity"][-1]
    nwc = h["nwc"][-1]
    revenue = h["revenue"][-1]
    onca = h["other_noncurrent_assets"][-1]
    oncl = h["other_noncurrent_liabilities"][-1]
    invest = h["investments"][-1]
    assoc_bal = h["investments_in_associates"][-1]
    assoc_share = h["share_of_associates"][-1]
    leases = h["lease_liabilities"][-1]
    nci = h["minority_interest"][-1]
    goodwill = h["goodwill"][-1]
    nci_ratio = (h["nci_share_of_profit"][-1] / h["net_income"][-1]) if h["net_income"][-1] > 0 else 0.0

    for t in range(H):
        d = {k: drivers[k][t] for k in DRIVER_KEYS}
        revenue = revenue * (1 + d["revenue_growth"])
        cogs = revenue * d["cogs_pct"]
        sga = revenue * d["sga_pct"]
        ebitda = revenue - cogs - sga
        dep = d["dep_rate"] * ppe
        ebit = ebitda - dep
        other_income = d["cash_yield"] * (cash + invest)
        interest = d["interest_rate"] * debt
        pbt = ebit + other_income - interest + assoc_share
        tax = max(0.0, pbt) * d["tax_rate"]
        ni = pbt - tax

        rec = revenue * d["receivable_days"] / DAYS
        inv = cogs * d["inventory_days"] / DAYS
        pay = cogs * d["payable_days"] / DAYS
        oca = revenue * d["other_ca_pct"]
        ocl = revenue * d["other_cl_pct"]
        new_nwc = rec + inv + oca - pay - ocl

        capex = revenue * d["capex_pct"]
        ppe = ppe + capex - dep
        cfo = ni + dep - assoc_share - (new_nwc - nwc)
        assoc_div = assoc_share * d["associates_payout"]
        assoc_bal = assoc_bal + assoc_share - assoc_div
        nci_profit = ni * nci_ratio
        div = max(0.0, ni) * d["payout"]
        nb = d["net_borrowing"]
        net_cf = cfo - capex + assoc_div + nb - div
        nci = nci + nci_profit * (1 - d["payout"])
        cash = cash + net_cf
        lt = lt + nb
        debt = st + lt + leases
        equity = equity + ni - div
        nwc = new_nwc

        row = {
            "revenue": revenue, "cogs": cogs, "sga": sga, "depreciation": dep,
            "other_income": other_income, "interest_expense": interest, "tax_expense": tax,
            "share_of_associates": assoc_share, "exceptional_items": 0.0, "nci_share_of_profit": nci_profit,
            "goodwill": goodwill, "associate_dividends": assoc_div,
            "cash": cash, "investments": invest, "investments_in_associates": assoc_bal,
            "lease_liabilities": leases, "minority_interest": nci, "receivables": rec, "inventory": inv, "other_current_assets": oca,
            "net_ppe": ppe, "other_noncurrent_assets": onca,
            "payables": pay, "other_current_liabilities": ocl, "short_term_debt": st,
            "long_term_debt": lt, "other_noncurrent_liabilities": oncl, "equity": equity,
            "cfo": cfo, "capex": capex, "other_investing": assoc_div, "net_borrowings": nb,
            "dividends_paid": div, "other_financing": 0.0,
        }
        for k, v in row.items():
            r[k].append(v)

    add_derived(r)
    last = hist.years[-1]
    years = list(hist.years) + [last + i + 1 for i in range(H)]
    return Financials(years=years, r=r, n_hist=hist.n_hist, drivers=drivers)


def _input_keys():
    from .schema import INPUT_ITEMS
    return set(INPUT_ITEMS)


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def default_drivers(hist: Financials, horizon: int = 5, lookback: int = 3) -> Drivers:
    """Mechanical starting-point drivers from recent history. The analyst MUST review these.

    * growth: historical revenue CAGR, clamped to [3%, 20%], fading linearly to min(start, 8%) by the last year
    * margins / days / ratios: average of the last ``lookback`` years of actuals
    * tax rate: average effective rate clamped to [15%, 35%]
    * net borrowing: 0 (debt held flat); payout: average clamped to [0, 100%]
    """
    s = hist_driver_series(hist)

    def avg(key: str, default: float = 0.0) -> float:
        vals = [v for v in s[key][-lookback:] if v is not None]
        return statistics.fmean(vals) if vals else default

    n = hist.n_hist
    rev = hist["revenue"]
    cagr = (rev[-1] / rev[0]) ** (1.0 / (n - 1)) - 1.0 if n > 1 else 0.10
    g0 = _clamp(cagr, 0.03, 0.20)
    g_end = min(g0, 0.08)
    growth = [g0 + (g_end - g0) * (t / (horizon - 1) if horizon > 1 else 0.0) for t in range(horizon)]

    v: Dict[str, List[float]] = {"revenue_growth": growth}
    for key in DRIVER_KEYS:
        if key == "revenue_growth":
            continue
        if key == "net_borrowing":
            val = 0.0
        elif key == "associates_payout":
            val = _clamp(avg(key, 0.0), 0.0, 1.0)
        elif key == "tax_rate":
            val = _clamp(avg(key, 0.25), 0.15, 0.35)
        elif key == "payout":
            val = _clamp(avg(key, 0.0), 0.0, 1.0)
        else:
            val = avg(key)
        v[key] = [val] * horizon
    return Drivers(v)

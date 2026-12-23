"""Historical driver series and financial ratios. Works on actual or forecast columns."""
from __future__ import annotations

from typing import Dict, List, Optional

from .schema import DAYS, Financials

Series = List[Optional[float]]


def _div(a: float, b: float) -> Optional[float]:
    return a / b if b else None


def hist_driver_series(fin: Financials) -> Dict[str, Series]:
    """Implied value of each forecast driver for every column (None where a prior year is needed)."""
    r = fin.r
    n = fin.n
    out: Dict[str, Series] = {k: [None] * n for k in (
        "revenue_growth", "cogs_pct", "sga_pct", "dep_rate", "capex_pct", "receivable_days",
        "inventory_days", "payable_days", "other_ca_pct", "other_cl_pct", "tax_rate",
        "interest_rate", "cash_yield", "payout", "net_borrowing", "associates_payout")}
    for i in range(n):
        out["cogs_pct"][i] = _div(r["cogs"][i], r["revenue"][i])
        out["sga_pct"][i] = _div(r["sga"][i], r["revenue"][i])
        out["capex_pct"][i] = _div(r["capex"][i], r["revenue"][i])
        out["receivable_days"][i] = _div(r["receivables"][i] * DAYS, r["revenue"][i])
        out["inventory_days"][i] = _div(r["inventory"][i] * DAYS, r["cogs"][i])
        out["payable_days"][i] = _div(r["payables"][i] * DAYS, r["cogs"][i])
        out["other_ca_pct"][i] = _div(r["other_current_assets"][i], r["revenue"][i])
        out["other_cl_pct"][i] = _div(r["other_current_liabilities"][i], r["revenue"][i])
        out["tax_rate"][i] = _div(r["tax_expense"][i], r["pbt"][i]) if r["pbt"][i] > 0 else None
        out["payout"][i] = _div(r["dividends_paid"][i], r["net_income"][i]) if r["net_income"][i] > 0 else None
        out["net_borrowing"][i] = r["net_borrowings"][i]
        out["associates_payout"][i] = (_div(r["associate_dividends"][i], r["share_of_associates"][i])
                                       if r["share_of_associates"][i] > 0 else None)
        if i > 0:
            out["revenue_growth"][i] = r["revenue"][i] / r["revenue"][i - 1] - 1.0
            out["dep_rate"][i] = _div(r["depreciation"][i], r["net_ppe"][i - 1])
            out["interest_rate"][i] = _div(r["interest_expense"][i], r["total_debt"][i - 1])
            out["cash_yield"][i] = _div(r["other_income"][i], r["cash"][i - 1] + r["investments"][i - 1])
    return out


def ratios(fin: Financials) -> Dict[str, Series]:
    """Standard ratio set for every column. Average-balance ratios are None in the first column."""
    r = fin.r
    n = fin.n
    out: Dict[str, Series] = {k: [None] * n for k in (
        "revenue_growth", "gross_margin", "ebitda_margin", "ebit_margin", "net_margin",
        "roe", "roce", "roa", "current_ratio", "quick_ratio", "debt_to_equity",
        "net_debt_to_ebitda", "interest_coverage", "asset_turnover",
        "receivable_days", "inventory_days", "payable_days", "cash_conversion_cycle", "fcf_margin")}
    for i in range(n):
        rev = r["revenue"][i]
        cur_assets = r["cash"][i] + r["receivables"][i] + r["inventory"][i] + r["other_current_assets"][i]
        cur_liab = r["payables"][i] + r["other_current_liabilities"][i] + r["short_term_debt"][i]
        out["gross_margin"][i] = _div(rev - r["cogs"][i], rev)
        out["ebitda_margin"][i] = _div(r["ebitda"][i], rev)
        out["ebit_margin"][i] = _div(r["ebit"][i], rev)
        out["net_margin"][i] = _div(r["net_income"][i], rev)
        out["current_ratio"][i] = _div(cur_assets, cur_liab)
        out["quick_ratio"][i] = _div(cur_assets - r["inventory"][i], cur_liab)
        out["debt_to_equity"][i] = _div(r["total_debt"][i], r["equity"][i])
        out["net_debt_to_ebitda"][i] = _div(r["total_debt"][i] - r["cash"][i] - r["investments"][i], r["ebitda"][i])
        out["interest_coverage"][i] = _div(r["ebit"][i], r["interest_expense"][i])
        out["roce"][i] = _div(r["ebit"][i], r["equity"][i] + r["total_debt"][i])
        out["receivable_days"][i] = _div(r["receivables"][i] * DAYS, rev)
        out["inventory_days"][i] = _div(r["inventory"][i] * DAYS, r["cogs"][i])
        out["payable_days"][i] = _div(r["payables"][i] * DAYS, r["cogs"][i])
        if out["receivable_days"][i] is not None and out["inventory_days"][i] is not None and out["payable_days"][i] is not None:
            out["cash_conversion_cycle"][i] = (
                out["receivable_days"][i] + out["inventory_days"][i] - out["payable_days"][i])
        if i > 0:
            out["revenue_growth"][i] = rev / r["revenue"][i - 1] - 1.0
            avg_eq = (r["equity"][i] + r["equity"][i - 1]) / 2.0
            avg_ta = (r["total_assets"][i] + r["total_assets"][i - 1]) / 2.0
            out["roe"][i] = _div(r["net_income"][i], avg_eq)
            out["roa"][i] = _div(r["net_income"][i], avg_ta)
            out["asset_turnover"][i] = _div(rev, avg_ta)
            fcf = r["cfo"][i] - r["capex"][i]
            out["fcf_margin"][i] = _div(fcf, rev)
    return out

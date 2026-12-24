"""Valuation cross-checks: what the market price implies, multiple-based checks, operating sensitivity."""
from __future__ import annotations

from typing import Dict, List, Optional

from .forecast import forecast
from .schema import Drivers, Financials, ValuationInputs
from .valuation import DCFResult, Scenario, apply_scenario, run_dcf

EXIT_STEP = 0.10          # exit-multiple grid step (+/- 10%, 20% around the base multiple)
OP_GRID_STEP = 0.01       # growth / COGS grid step (1 pp)


def bridge_adjustment(res: DCFResult) -> float:
    """EV minus this = equity value at the valuation date (associates at the value used in the base run)."""
    return res.net_debt - res.investments_in_associates + res.minority_interest + res.other_debt_like


def market_ev(res: DCFResult) -> float:
    return res.price * res.shares + bridge_adjustment(res)


def implied_terminal_growth(fin: Financials, vi: ValuationInputs, wacc_delta: float = 0.0) -> Optional[float]:
    """Terminal growth that makes DCF value per share = price (bisection on the full model; WACC and the
    associates value held, so the answer reflects the operating business only)."""
    import dataclasses
    base = run_dcf(fin, vi, wacc_delta)
    vi = dataclasses.replace(vi, associates_value_override=base.investments_in_associates)
    hi_g = min(base.wacc, base.ke) - 1e-4
    f = lambda gg: run_dcf(fin, vi, wacc_delta, gg - vi.terminal_growth).value_per_share - vi.price
    lo = -0.05
    try:
        if f(lo) > 0 or f(hi_g) < 0:
            return None
    except ValueError:
        return None
    for _ in range(200):
        mid = (lo + hi_g) / 2
        if f(mid) < 0:
            lo = mid
        else:
            hi_g = mid
    return (lo + hi_g) / 2


def implied_wacc(fin: Financials, vi: ValuationInputs, tg_delta: float = 0.0) -> Optional[float]:
    """WACC that makes DCF value per share = price (bisection, terminal growth, cost of equity and
    associates value held)."""
    import dataclasses
    base = run_dcf(fin, vi, 0.0, tg_delta)
    vi = dataclasses.replace(vi, associates_value_override=base.investments_in_associates)
    g = base.terminal_growth
    lo, hi = g + 1e-4 - base.wacc, 0.50 - base.wacc
    f = lambda d: run_dcf(fin, vi, d, tg_delta).value_per_share - vi.price
    if f(lo) < 0 or f(hi) > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        if f(mid) > 0:
            lo = mid
        else:
            hi = mid
    return base.wacc + (lo + hi) / 2


def wacc_exit_grid(fin: Financials, vi: ValuationInputs, res: DCFResult) -> Dict:
    """Value per share using an exit EV/EBITDA multiple instead of Gordon growth. Rows = multiple, cols = WACC."""
    if not vi.exit_multiple:
        return {}
    N = fin.n_forecast
    ebitda_n = fin["ebitda"][-1]
    shift = 0.5 if vi.mid_year else 0.0
    mults = [vi.exit_multiple * (1 + (k - 2) * EXIT_STEP) for k in range(5)]
    waccs = res.sensitivity_waccs
    roll = (1 + res.ke) ** vi.roll_forward_years
    grid = []
    for m in mults:
        row = []
        for w in waccs:
            pv = sum(f / (1 + w) ** (k + 1 - shift) for k, f in enumerate(res.fcff))
            ev = pv + ebitda_n * m / (1 + w) ** N
            row.append((ev - bridge_adjustment(res)) / vi.shares * roll - vi.dividends_since_valuation_date)
        grid.append(row)
    return {"multiples": mults, "waccs": waccs, "grid": grid}


def operating_grid(hist: Financials, drivers: Drivers, vi: ValuationInputs, wacc_delta: float = 0.0) -> Dict:
    """Value per share for revenue-growth deltas (cols) x COGS % deltas (rows), full model re-run each cell."""
    g_d = [(k - 2) * OP_GRID_STEP for k in range(5)]
    c_d = [(k - 2) * OP_GRID_STEP for k in range(5)]
    grid = []
    for cd in c_d:
        row = []
        for gd in g_d:
            fin = forecast(hist, apply_scenario(drivers, Scenario("grid", gd, cd)))
            row.append(run_dcf(fin, vi, wacc_delta).value_per_share)
        grid.append(row)
    return {"growth_deltas": g_d, "cogs_deltas": c_d, "grid": grid}


def implied_growth_cagr(hist: Financials, drivers: Drivers, vi: ValuationInputs, years: int = 10,
                        wacc_delta: float = 0.0) -> Optional[float]:
    """Constant revenue growth for ``years`` (margins/ratios held at the final driver values) that justifies the price."""
    def val(g):
        v = {k: [x[-1]] * years for k, x in drivers.values.items()}
        v["revenue_growth"] = [g] * years
        return run_dcf(forecast(hist, Drivers(v)), vi, wacc_delta).value_per_share
    lo, hi = -0.05, 0.60
    if val(lo) > vi.price or val(hi) < vi.price:
        return None
    for _ in range(100):
        mid = (lo + hi) / 2
        if val(mid) < vi.price:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def multiples(fin: Financials, res: DCFResult) -> Dict[str, float]:
    H = fin.n_hist
    mev = market_ev(res)
    dcf_ev = res.enterprise_value
    over = lambda x, y: x / y if y else None
    out = {
        "market_ev": mev,
        "ev_ebitda_trailing": over(mev, fin["ebitda"][H - 1]),
        "ev_ebitda_forward": over(mev, fin["ebitda"][H]),
        "pe_trailing": over(res.price * res.shares, fin["net_income_owners"][H - 1]),
        "pe_forward": over(res.price * res.shares, fin["net_income_owners"][H]),
        "dcf_ev_ebitda_trailing": over(dcf_ev, fin["ebitda"][H - 1]),
        "dcf_ev_ebitda_forward": over(dcf_ev, fin["ebitda"][H]),
    }
    return out

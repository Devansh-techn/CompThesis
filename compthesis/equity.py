"""Residual income on owners' equity, for any lender or insurer.

For these companies borrowing is raw material, not funding, so free cash flow and a cost of capital mean little. What
every one of them reports is net worth, profit and dividends, and that is enough:

    value = net worth today + the worth today of every future year's profit above what shareholders ask for

Three stages, as in the DCF: five years in which the return on equity moves from today's level towards its long-run
level, ten in which growth settles as well, then a steady state valued at (ROE - Ke) / (Ke - g). Net worth grows by
profit less dividends, so growth, return and payout can never contradict each other.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

N, FADE = 5, 10
STEP_KE, STEP_ROE = 0.005, 0.015


class EquityError(ValueError):
    pass


@dataclass
class EquityInputs:
    risk_free_rate: float
    beta: float
    equity_risk_premium: float
    terminal_growth: float
    long_run_roe: float
    price: float
    shares: float
    roll_forward_years: float = 0.0
    dividends_since_valuation_date: float = 0.0

    @property
    def ke(self) -> float:
        return self.risk_free_rate + self.beta * self.equity_risk_premium


@dataclass
class EquityResult:
    ke: float
    years: List[int]
    rows: Dict[str, List[float]]       # five forecast years: open, pat, dividends, close, roe, growth, ri, pv
    fade: Dict[str, List[float]]
    bv0: float
    pv_ri: float
    pv_fade: float
    pv_terminal: float
    justified_pb: float
    equity_value: float
    value_fye: float
    value: float
    warnings: List[str] = field(default_factory=list)


def run(bv0: float, last_year: int, drivers: Dict[str, List[float]], vi: EquityInputs, ke_delta: float = 0.0) -> EquityResult:
    ke, g, lr = vi.ke + ke_delta, vi.terminal_growth, vi.long_run_roe
    if ke <= g:
        raise EquityError(f"The cost of equity ({ke:.2%}) must exceed growth for ever ({g:.2%})")
    if bv0 <= 0:
        raise EquityError("Net worth is negative, so a return on it means nothing")
    r: Dict[str, List[float]] = {k: [] for k in ("open", "pat", "dividends", "close", "roe", "growth", "ri", "pv")}
    bv = bv0
    for t in range(N):
        roe, pay = drivers["roe"][t], drivers["payout"][t]
        pat = roe * bv
        div = max(pat, 0.0) * pay
        ri = pat - ke * bv
        for k, v in (("open", bv), ("pat", pat), ("dividends", div), ("close", bv + pat - div), ("roe", roe), ("growth", (pat - div) / bv), ("ri", ri), ("pv", ri / (1 + ke) ** (t + 1))):
            r[k].append(v)
        bv += pat - div
    f: Dict[str, List[float]] = {k: [] for k in ("open", "roe", "growth", "pat", "ri", "pv")}
    roe0, g0 = drivers["roe"][-1], r["growth"][-1]
    for s in range(1, FADE + 1):
        roe, gr = roe0 + (lr - roe0) * s / FADE, g0 + (g - g0) * s / FADE
        ri = (roe - ke) * bv
        for k, v in (("open", bv), ("roe", roe), ("growth", gr), ("pat", roe * bv), ("ri", ri), ("pv", ri / (1 + ke) ** (N + s))):
            f[k].append(v)
        bv *= 1 + gr
    end = bv * (lr - ke) / (ke - g) / (1 + ke) ** (N + FADE)
    eq = bv0 + sum(r["pv"]) + sum(f["pv"]) + end
    fye = eq / vi.shares
    val = fye * (1 + ke) ** vi.roll_forward_years - vi.dividends_since_valuation_date
    return EquityResult(ke, [last_year + 1 + t for t in range(N)], r, f, bv0, sum(r["pv"]), sum(f["pv"]), end, (lr - g) / (ke - g), eq, fye, val)


def grid(bv0, last_year, drivers, vi: EquityInputs, ke_delta: float = 0.0) -> Dict:
    """Value a share by cost of equity (across) and by return on equity (down): the whole path moves, not only its end."""
    import dataclasses
    kes, roes = [ke_delta + (k - 2) * STEP_KE for k in range(5)], [(k - 2) * STEP_ROE for k in range(5)]
    def cell(dr, dk):
        try:
            d = {**drivers, "roe": [x + dr for x in drivers["roe"]]}
            return run(bv0, last_year, d, dataclasses.replace(vi, long_run_roe=vi.long_run_roe + dr), dk).value
        except EquityError:
            return None
    return {"cols": [vi.ke + k for k in kes], "rows": [vi.long_run_roe + x for x in roes], "grid": [[cell(dr, dk) for dk in kes] for dr in roes]}


def _solve(f, lo: float, hi: float) -> Optional[float]:
    """Where f crosses zero between lo and hi, or None."""
    try:
        a, b = f(lo), f(hi)
    except EquityError:
        return None
    if a * b > 0:
        return None
    for _ in range(80):
        m = (lo + hi) / 2
        c = f(m)
        if c * a > 0:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def implied_roe(bv0, last_year, drivers, vi: EquityInputs, ke_delta: float = 0.0) -> Optional[float]:
    """The return on equity, held in every year, that makes the shares worth today's price."""
    import dataclasses
    f = lambda x: run(bv0, last_year, {**drivers, "roe": [x] * N}, dataclasses.replace(vi, long_run_roe=x), ke_delta).value - vi.price
    return _solve(f, 0.0, 0.60)


def implied_ke(bv0, last_year, drivers, vi: EquityInputs) -> Optional[float]:
    f = lambda k: run(bv0, last_year, drivers, vi, k - vi.ke).value - vi.price
    return _solve(f, vi.terminal_growth + 0.002, 0.40)

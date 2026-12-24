"""WACC, FCFF DCF, terminal value, sensitivity grid, scenarios, rating.

Conventions
-----------
* Valuation date = end of the last historical fiscal year. Forecast year k (1..N) cash flow is
  discounted ``k`` years (end-year) or ``k - 0.5`` years (mid-year convention).
* FCFF_t = EBIT_t * (1 - tax_t) + depreciation_t - capex_t - change in NWC_t.
  Other income (interest on cash) is excluded from FCFF; cash is added in the equity bridge.
* Terminal value: Gordon on final FCFF, FCFF_N * (1 + g) / (WACC - g); or, when RONIC is given, the
  value-driver formula NOPAT_N * (1 + g) * (1 - g / RONIC) / (WACC - g), which sizes terminal reinvestment
  to the growth rate. Discounted N years (end-year) or N - 0.5 years (mid-year).
* Exit-multiple TV (cross-check only): EBITDA_N * multiple, discounted N years.
* Equity value = EV - total debt (incl. lease liabilities) + cash + treasury investments
  + associates (book, or next-year dividend / (Ke - g)) - minority interest (book) - other debt-like
  items, at the last historical balance sheet date.
* WACC weights: market value of equity (price * shares) and book value of debt.
* Roll-forward: value per share at the price date = value at the valuation date
  * (1 + cost of equity) ** roll_forward_years - dividends per share paid in between.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .forecast import forecast
from .schema import Drivers, Financials, ValuationInputs

BUY_THRESHOLD = 0.15    # upside >= +15%  -> BUY
SELL_THRESHOLD = -0.10  # upside <= -10%  -> SELL ; otherwise HOLD
GRID_STEP = 0.005       # sensitivity step for WACC and terminal growth (0.5 pp)


def rating(upside: float, buy: float = BUY_THRESHOLD, sell: float = SELL_THRESHOLD) -> str:
    if upside >= buy:
        return "BUY"
    if upside <= sell:
        return "SELL"
    return "HOLD"


def cost_of_equity(vi: ValuationInputs) -> float:
    return vi.risk_free_rate + vi.beta * vi.equity_risk_premium


def wacc(vi: ValuationInputs, total_debt: float, tax_rate: float) -> Tuple[float, float, float, float]:
    """Return (wacc, cost_of_equity, weight_equity, weight_debt)."""
    ke = cost_of_equity(vi)
    e = vi.price * vi.shares
    d = total_debt
    we = e / (e + d)
    wd = d / (e + d)
    return we * ke + wd * vi.pre_tax_cost_of_debt * (1 - tax_rate), ke, we, wd


def terminal_value(fcff_n: float, nopat_n: float, w: float, g: float, ronic: Optional[float]) -> float:
    """Gordon on final FCFF, or (if ronic) value-driver: NOPAT_N*(1+g)*(1-g/RONIC)/(WACC-g)."""
    if w <= g:
        raise ValueError(f"The cost of capital ({w:.2%}) must exceed growth for ever ({g:.2%})")
    if ronic:
        return nopat_n * (1 + g) * (1 - g / ronic) / (w - g)
    return fcff_n * (1 + g) / (w - g)


def dcf_core(fcff: List[float], w: float, g: float, mid_year: bool, nopat_n: Optional[float] = None,
             ronic: Optional[float] = None) -> Tuple[List[float], float, float]:
    """Return (pv of each FCFF, terminal value, pv of terminal value)."""
    if w <= g:
        raise ValueError(f"The cost of capital ({w:.2%}) must exceed growth for ever ({g:.2%})")
    n = len(fcff)
    shift = 0.5 if mid_year else 0.0
    pv = [f / (1 + w) ** (k + 1 - shift) for k, f in enumerate(fcff)]
    tv = terminal_value(fcff[-1], nopat_n if nopat_n is not None else 0.0, w, g, ronic)
    pv_tv = tv / (1 + w) ** (n - shift)
    return pv, tv, pv_tv


def value_per_share(fcff: List[float], w: float, g: float, mid_year: bool,
                    net_debt: float, shares: float, nopat_n: Optional[float] = None,
                    ronic: Optional[float] = None) -> Optional[float]:
    """``net_debt`` here is every EV-to-equity deduction combined. Value at the valuation date."""
    if w <= g:
        return None
    pv, _, pv_tv = dcf_core(fcff, w, g, mid_year, nopat_n, ronic)
    return (sum(pv) + pv_tv - net_debt) / shares


def fcff_series(fin: Financials) -> Dict[str, List[float]]:
    """FCFF build for forecast columns."""
    r = fin.r
    sl = range(fin.n_hist, fin.n)
    tax = fin.drivers["tax_rate"]
    out: Dict[str, List[float]] = {k: [] for k in ("ebit", "tax_rate", "tax_on_ebit", "nopat", "depreciation", "capex", "delta_nwc", "fcff")}
    for j, i in enumerate(sl):
        ebit = r["ebit"][i]
        t = tax[j]
        tax_on_ebit = max(0.0, ebit) * t
        nopat = ebit - tax_on_ebit
        d_nwc = r["nwc"][i] - r["nwc"][i - 1]
        fcff = nopat + r["depreciation"][i] - r["capex"][i] - d_nwc
        for k, v in (("ebit", ebit), ("tax_rate", t), ("tax_on_ebit", tax_on_ebit), ("nopat", nopat),
                     ("depreciation", r["depreciation"][i]), ("capex", r["capex"][i]),
                     ("delta_nwc", d_nwc), ("fcff", fcff)):
            out[k].append(v)
    return out


@dataclass
class DCFResult:
    years: List[int]
    build: Dict[str, List[float]]
    fcff: List[float]
    ke: float
    weight_equity: float
    weight_debt: float
    wacc_base: float
    wacc: float                # used (base + delta)
    terminal_growth: float     # used (base + delta)
    mid_year: bool
    pv_fcff: List[float]
    sum_pv_fcff: float
    terminal_value: float
    pv_terminal_value: float
    enterprise_value: float
    total_debt: float
    cash: float
    investments: float
    investments_in_associates: float   # value used in the bridge (book or DDM)
    associates_book: float
    minority_interest: float
    other_debt_like: float
    net_debt: float
    lending_debt: float
    equity_value: float
    shares: float
    value_per_share_fye: float
    value_per_share: float
    price: float
    upside: float
    rating: str
    tv_share_of_ev: float
    implied_exit_multiple: float
    exit_cross_value_per_share: Optional[float]
    ronic: Optional[float] = None
    warnings: List[str] = field(default_factory=list)
    sensitivity_waccs: List[float] = field(default_factory=list)
    sensitivity_gs: List[float] = field(default_factory=list)
    sensitivity: List[List[Optional[float]]] = field(default_factory=list)


def associates_value(fin: Financials, vi: ValuationInputs, ke: float, g: float) -> Optional[float]:
    """Book value, or dividend discount: next-year dividend from associates / (Ke - g)."""
    if vi.associates_value_override is not None:
        return vi.associates_value_override
    if vi.associates_method == "ddm":
        if ke <= g:
            return None
        return fin.r["associate_dividends"][fin.n_hist] / (ke - g)
    return fin.r["investments_in_associates"][fin.n_hist - 1]


def fade_stage(nopat_n: float, fcff_n: float, g_start: float, g: float, ronic_t: float, years: int,
               w: float, n_explicit: int, mid_year: bool, floor: Optional[float] = None, cap: Optional[float] = None) -> Dict[str, List[float]]:
    """Stage 2: growth fades linearly from g_start to g, and return on new capital fades from the level
    implied by the final explicit year (g_start / reinvestment rate) to the terminal RONIC.
    FCFF_s = NOPAT_s * (1 - g_s / RONIC_s)."""
    shift = 0.5 if mid_year else 0.0
    rr_n = 1 - fcff_n / nopat_n if nopat_n else 0.0
    ronic_start = g_start / rr_n if rr_n > 0 else ronic_t
    if cap is not None:
        ronic_start = min(ronic_start, cap)
    if floor is not None:
        ronic_start = max(ronic_start, floor)
    out: Dict[str, List[float]] = {k: [] for k in ("growth", "ronic", "reinvestment_rate", "nopat", "fcff", "period", "pv")}
    nopat = nopat_n
    for s_ in range(1, years + 1):
        gs = g_start + (g - g_start) * s_ / years
        rs = ronic_start * (1 - s_ / years) + ronic_t * s_ / years      # exact at the end, however high the start
        nopat = nopat * (1 + gs)
        rr = gs / rs
        f = nopat * (1 - rr)
        per = n_explicit + s_ - shift
        for k, v in (("growth", gs), ("ronic", rs), ("reinvestment_rate", rr), ("nopat", nopat), ("fcff", f),
                     ("period", per), ("pv", f / (1 + w) ** per)):
            out[k].append(v)
    out["ronic_start"] = [ronic_start]
    return out


def run_dcf(fin: Financials, vi: ValuationInputs, wacc_delta: float = 0.0, tg_delta: float = 0.0) -> DCFResult:
    r = fin.r
    N = fin.n_forecast
    H = fin.n_hist
    build = fcff_series(fin)
    fcff = build["fcff"]
    nopat_n = build["nopat"][-1]
    L = vi.fade_years
    if L and not vi.ronic:
        raise ValueError("A fade stage needs a terminal RONIC")
    g_start = fin.drivers["revenue_growth"][-1]
    tax_for_wacc = vi.wacc_tax_rate if vi.wacc_tax_rate is not None else fin.drivers["tax_rate"][-1]
    debt = r["total_debt"][H - 1]
    cash = r["cash"][H - 1]
    inv = r["investments"][H - 1]
    assoc_book = r["investments_in_associates"][H - 1]
    nci = r["minority_interest"][H - 1]
    odl = vi.other_debt_like
    w0, ke, we, wd = wacc(vi, debt, tax_for_wacc)
    w = w0 + wacc_delta
    g = vi.terminal_growth + tg_delta
    shift = 0.5 if vi.mid_year else 0.0

    def enterprise(ww, gg):
        """(pv explicit list, stage-2 dict or None, terminal value, pv of terminal value)"""
        if ww <= gg:
            return None
        pv_ = [f / (1 + ww) ** (k + 1 - shift) for k, f in enumerate(fcff)]
        if L:
            st2 = fade_stage(nopat_n, fcff[-1], g_start, gg, vi.ronic, L, ww, N, vi.mid_year, w if vi.fade_return_floor else None, vi.fade_return_cap)   # the run's own rate, for every cell of the grid
            tv_ = terminal_value(0.0, st2["nopat"][-1], ww, gg, vi.ronic)
            pv_tv_ = tv_ / (1 + ww) ** (N + L - shift)
        else:
            st2 = None
            tv_ = terminal_value(fcff[-1], nopat_n, ww, gg, vi.ronic)
            pv_tv_ = tv_ / (1 + ww) ** (N - shift)
        return pv_, st2, tv_, pv_tv_

    e = enterprise(w, g)
    if e is None:
        raise ValueError(f"The cost of capital ({w:.2%}) must exceed growth for ever ({g:.2%})")
    pv, stage2, tv, pv_tv = e
    pv_stage2 = sum(stage2["pv"]) if stage2 else 0.0
    ev = sum(pv) + pv_stage2 + pv_tv
    net_debt = debt - cash - inv - vi.lending_debt
    assoc = associates_value(fin, vi, ke, g)
    if assoc is None:
        raise ValueError("Cost of equity must exceed terminal growth to value associates by dividend discount")
    eq = ev - net_debt + assoc - nci - odl
    vps_fye = eq / vi.shares
    roll = (1 + ke) ** vi.roll_forward_years
    dps = vi.dividends_since_valuation_date
    vps = vps_fye * roll - dps
    upside = vps / vi.price - 1.0

    warnings: List[str] = []
    ebitda_n = r["ebitda"][-1]
    continuing_value_n = (pv_stage2 + pv_tv) * (1 + w) ** N   # value of everything after the explicit forecast, at FY N
    implied_mult = continuing_value_n / ebitda_n if ebitda_n > 0 else float("nan")
    tv_share = (pv_stage2 + pv_tv) / ev if ev else float("nan")          # value beyond the explicit forecast
    if tv_share > 0.75:
        warnings.append(f"Value beyond the explicit forecast is {tv_share:.0%} of EV; valuation leans heavily on long-term assumptions.")
    if r["capex"][-1] < r["depreciation"][-1]:
        warnings.append("Final forecast year capex is below depreciation; terminal FCFF may be overstated.")
    if fin.drivers["revenue_growth"][-1] < g:
        warnings.append("Final-year revenue growth is below terminal growth; check the fade.")
    if g > 0.06:
        warnings.append("Terminal growth above 6%: high relative to long-run nominal GDP for a mature steady state.")
    if g > vi.risk_free_rate:
        warnings.append("Terminal growth exceeds the risk-free rate used in the cost of equity.")
    if any(f < 0 for f in fcff):
        warnings.append("Negative FCFF in at least one forecast year.")

    exit_vps = None
    if vi.exit_multiple:
        tv_x = ebitda_n * vi.exit_multiple
        pv_x = tv_x / (1 + w) ** N
        exit_vps = (sum(pv) + pv_x - net_debt + assoc - nci - odl) / vi.shares * roll - dps

    waccs = [w + (k - 2) * GRID_STEP for k in range(5)]
    gs = [g + (k - 2) * GRID_STEP for k in range(5)]

    def cell(ww, gg):
        a = associates_value(fin, vi, ke, gg)
        ee = enterprise(ww, gg)
        if a is None or ee is None:
            return None
        p_, s2, _, ptv = ee
        evv = sum(p_) + (sum(s2["pv"]) if s2 else 0.0) + ptv
        return (evv - net_debt + a - nci - odl) / vi.shares * roll - dps
    grid = [[cell(ww, gg) for ww in waccs] for gg in gs]

    res = DCFResult(
        years=fin.years[H:], build=build, fcff=fcff, ke=ke, weight_equity=we, weight_debt=wd,
        wacc_base=w0, wacc=w, terminal_growth=g, mid_year=vi.mid_year, pv_fcff=pv, sum_pv_fcff=sum(pv),
        terminal_value=tv, pv_terminal_value=pv_tv, enterprise_value=ev, total_debt=debt, cash=cash,
        investments=inv, investments_in_associates=assoc, associates_book=assoc_book, minority_interest=nci,
        other_debt_like=odl, net_debt=net_debt, lending_debt=vi.lending_debt, equity_value=eq, shares=vi.shares, value_per_share_fye=vps_fye,
        value_per_share=vps, price=vi.price,
        upside=upside, rating=rating(upside), tv_share_of_ev=tv_share, implied_exit_multiple=implied_mult,
        exit_cross_value_per_share=exit_vps, ronic=vi.ronic, warnings=warnings,
        sensitivity_waccs=waccs, sensitivity_gs=gs, sensitivity=grid,
    )
    res.stage2 = stage2
    res.pv_stage2 = pv_stage2
    res.terminal_only_share = pv_tv / ev if ev else float("nan")
    return res


@dataclass
class Scenario:
    name: str
    growth_delta: float = 0.0   # added to every forecast year's revenue growth
    cogs_delta: float = 0.0     # added to every forecast year's COGS % of revenue (negative = better margin)
    wacc_delta: float = 0.0
    tg_delta: float = 0.0
    probability: float = 0.0


DEFAULT_SCENARIOS = [
    Scenario("Base", 0.0, 0.0, 0.0, 0.0, 0.50),
    Scenario("Bull", +0.02, -0.01, -0.005, 0.0, 0.25),
    Scenario("Bear", -0.03, +0.015, +0.010, -0.005, 0.25),
]


def apply_scenario(drivers: Drivers, sc: Scenario) -> Drivers:
    d = drivers.copy()
    d.values["revenue_growth"] = [x + sc.growth_delta for x in d.values["revenue_growth"]]
    d.values["cogs_pct"] = [x + sc.cogs_delta for x in d.values["cogs_pct"]]
    return d


@dataclass
class ScenarioOutcome:
    scenario: Scenario
    fin: Financials
    dcf: DCFResult


def run_scenarios(hist: Financials, drivers: Drivers, vi: ValuationInputs,
                  scenarios: Optional[List[Scenario]] = None) -> Tuple[List[ScenarioOutcome], float]:
    """Run each scenario end to end. Returns outcomes and the probability-weighted value per share."""
    scenarios = scenarios or DEFAULT_SCENARIOS
    total_p = sum(s.probability for s in scenarios)
    if abs(total_p - 1.0) > 1e-9:
        raise ValueError(f"Scenario probabilities sum to {total_p}, expected 1.0")
    outs = []
    for sc in scenarios:
        fin = forecast(hist, apply_scenario(drivers, sc))
        outs.append(ScenarioOutcome(sc, fin, run_dcf(fin, vi, sc.wacc_delta, sc.tg_delta)))
    weighted = sum(o.scenario.probability * o.dcf.value_per_share for o in outs)
    return outs, weighted

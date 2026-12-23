"""Bank valuation engine (residual income), for lenders whose statements do not fit the FCFF model.

Why a separate engine: for a bank, debt and deposits are the raw material of the business, not financing, so free
cash flow to the firm and WACC are not meaningful. Banks are valued on equity: book value plus the present value of
the returns earned above the cost of equity (residual income), cross-checked with the justified price-to-book ratio.

Model (per forecast year, using opening and closing balances):
* Advances grow at ``advances_growth``; other interest-earning assets (cash, bank balances, investments) keep their
  ratio to advances; fixed and other assets keep their share of total assets.
* Deposits grow at ``deposits_growth``; other liabilities keep their share of total assets; equity rolls forward with
  profit less dividends; borrowings balance the sheet (they must stay positive, which is a check).
* Net interest income = NIM x average interest-earning assets; other income (core) = ratio x average total assets;
  operating expenses = cost-to-income x total income; credit cost = ratio x average advances; tax on PBT.
* Valuation: equity value = BV0 + sum PV(residual income) + PV(terminal premium), where residual income
  RI_t = PAT_t - Ke x BV_{t-1} and the terminal premium is BV_N x (ROE_LR - g) / (Ke - g) - BV_N (justified P/B).
  Investments in subsidiaries are removed from book value (and their dividends from earnings) and added back at market
  value less a holding-company discount (sum of the parts).
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional

ITEMS_BS = ["capital", "esop_outstanding", "reserves", "deposits", "borrowings", "other_liabilities", "total",
            "cash_rbi", "bank_balances", "investments", "advances", "fixed_assets", "other_assets"]
DRIVERS = ["advances_growth", "deposits_growth", "nim", "other_income_to_assets", "cost_to_income", "credit_cost",
           "tax_rate", "payout"]


class BankDataError(ValueError):
    pass


@dataclass
class BankHistory:
    years: List[int]
    bs: Dict[str, List[float]]
    pl: Dict[str, List[float]]
    notes: Dict[str, List[Optional[float]]]

    def derived(self) -> Dict[str, List[Optional[float]]]:
        n = len(self.years)
        b, p, nt = self.bs, self.pl, self.notes
        out = {k: [None] * n for k in ("equity", "iea", "nii", "core_other_income", "opex", "credit_provisions", "tax",
                                       "pbt", "pat", "nim", "other_income_to_assets", "cost_to_income", "credit_cost",
                                       "tax_rate", "roe", "roa", "advances_growth", "deposits_growth", "cd_ratio",
                                       "equity_to_assets", "core_pat", "borrowings_to_assets")}
        for i in range(n):
            eq = b["capital"][i] + b["esop_outstanding"][i] + b["reserves"][i]
            iea = b["cash_rbi"][i] + b["bank_balances"][i] + b["investments"][i] + b["advances"][i]
            tax = nt["tax_current"][i] + nt["tax_deferred"][i]
            credit = p["provisions_and_contingencies"][i] - tax
            one_off_inc = ((nt["ofs_gain_hdbfs"][i] or 0.0) + (nt.get("other_one_off_gains", [0.0] * n)[i] or 0.0)
                           + (nt["dividends_from_subsidiaries"][i] or 0.0))
            out["equity"][i], out["iea"][i] = eq, iea
            out["nii"][i] = p["interest_earned"][i] - p["interest_expended"][i]
            out["core_other_income"][i] = p["other_income"][i] - one_off_inc
            out["opex"][i], out["credit_provisions"][i], out["tax"][i] = p["operating_expenses"][i], credit, tax
            out["pat"][i] = p["net_profit"][i]
            out["pbt"][i] = p["net_profit"][i] + tax
            out["cd_ratio"][i] = b["advances"][i] / b["deposits"][i]
            out["equity_to_assets"][i] = eq / b["total"][i]
            out["borrowings_to_assets"][i] = b["borrowings"][i] / b["total"][i]
            # normalised PAT: without the one-off gain, floating provisions and subsidiary dividends
            adj = one_off_inc - (nt["floating_provision"][i] or 0.0)
            out["core_pat"][i] = p["net_profit"][i] - adj * (1 - tax / out["pbt"][i])
            # core basis (ex one-off gains and subsidiary dividends): the same basis the forecast driver uses
            out["cost_to_income"][i] = p["operating_expenses"][i] / (out["nii"][i] + out["core_other_income"][i])
            out["tax_rate"][i] = tax / out["pbt"][i]
            if i > 0:
                avg = lambda arr: (arr[i] + arr[i - 1]) / 2
                avg_iea = (iea + out["iea"][i - 1]) / 2
                out["nim"][i] = out["nii"][i] / avg_iea
                out["other_income_to_assets"][i] = out["core_other_income"][i] / avg(b["total"])
                out["credit_cost"][i] = (credit - (nt["floating_provision"][i] or 0.0)) / avg(b["advances"])
                out["roe"][i] = out["pat"][i] / ((eq + out["equity"][i - 1]) / 2)
                out["roa"][i] = out["pat"][i] / avg(b["total"])
                out["advances_growth"][i] = b["advances"][i] / b["advances"][i - 1] - 1
                out["deposits_growth"][i] = b["deposits"][i] / b["deposits"][i - 1] - 1
        return out


@dataclass
class BankValuationInputs:
    risk_free_rate: float
    beta: float
    equity_risk_premium: float
    terminal_growth: float
    long_run_roe: float
    price: float
    shares: float
    roll_forward_years: float = 0.0
    dividends_since_valuation_date: float = 0.0
    subsidiaries: List[Dict] = field(default_factory=list)   # {name, stake, value(100%), basis}
    holdco_discount: float = 0.20
    cost_of_investment_in_subsidiaries: float = 0.0

    @property
    def ke(self) -> float:
        return self.risk_free_rate + self.beta * self.equity_risk_premium


@dataclass
class BankResult:
    years: List[int]
    rows: Dict[str, List[float]]
    ke: float
    bv0: float
    pv_ri: float
    pv_terminal_premium: float
    bank_equity_value: float
    subsidiaries_value: float
    subsidiaries_detail: List[Dict]
    equity_value: float
    value_per_share_fye: float
    value_per_share: float
    price: float
    upside: float
    rating: str
    pb_implied_by_price: float
    justified_pb_lr: float
    warnings: List[str]
    sensitivity: Dict = field(default_factory=dict)


def load_bank(project_path: str):
    raw = json.load(open(project_path, encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(project_path))
    rep = json.load(open(os.path.join(base, raw["historical"]["reported"]), encoding="utf-8"))
    ys = sorted(int(y) for y in rep["years"])
    bs = {k: [rep["years"][str(y)]["balance_sheet"][k] for y in ys] for k in ITEMS_BS}
    pl = {k: [rep["years"][str(y)]["profit_and_loss"][k] for y in ys]
          for k in ("interest_earned", "other_income", "interest_expended", "operating_expenses",
                    "provisions_and_contingencies", "net_profit")}
    nk = rep["years"][str(ys[-1])]["notes"].keys()
    notes = {k: [rep["years"][str(y)]["notes"].get(k) for y in ys] for k in nk}
    for i, y in enumerate(ys):
        liab = sum(bs[k][i] for k in ("capital", "esop_outstanding", "reserves", "deposits", "borrowings", "other_liabilities"))
        ass = sum(bs[k][i] for k in ("cash_rbi", "bank_balances", "investments", "advances", "fixed_assets", "other_assets"))
        if abs(liab - bs["total"][i]) > 0.05 or abs(ass - bs["total"][i]) > 0.05:
            raise BankDataError(f"FY{y}: balance sheet does not add up to its total")
        pat = (pl["interest_earned"][i] + pl["other_income"][i] - pl["interest_expended"][i] - pl["operating_expenses"][i]
               - pl["provisions_and_contingencies"][i])
        if abs(pat - pl["net_profit"][i]) > 0.05:
            raise BankDataError(f"FY{y}: profit and loss does not add up to net profit")
    hist = BankHistory(ys, bs, pl, notes)
    drivers = {k: [float(x) for x in raw["drivers"][k]] for k in DRIVERS}
    if len({len(v) for v in drivers.values()}) != 1:
        raise BankDataError("Driver lists have unequal lengths")
    v = raw["valuation"]
    vi = BankValuationInputs(**{k: v[k] for k in v if k in BankValuationInputs.__dataclass_fields__})
    vi.cost_of_investment_in_subsidiaries = notes["cost_of_investment_in_subsidiaries"][-1] or 0.0
    return raw, hist, drivers, vi


def forecast_bank(hist: BankHistory, d: Dict[str, List[float]]) -> Dict[str, List[float]]:
    b = hist.bs
    der = hist.derived()
    L = -1
    other_iea_ratio = (b["cash_rbi"][L] + b["bank_balances"][L] + b["investments"][L]) / b["advances"][L]
    fixed_other_share = (b["fixed_assets"][L] + b["other_assets"][L]) / b["total"][L]
    other_liab_share = b["other_liabilities"][L] / b["total"][L]
    n = len(d["advances_growth"])
    r = {k: [] for k in ("advances", "iea", "total_assets", "deposits", "borrowings", "other_liabilities", "equity",
                         "nii", "other_income", "total_income", "opex", "credit_provisions", "pbt", "tax", "pat",
                         "dividends", "roe", "roa", "cd_ratio", "equity_to_assets", "nim", "borrowings_to_assets")}
    adv0, iea0, ta0, dep0, eq0 = b["advances"][L], der["iea"][L], b["total"][L], b["deposits"][L], der["equity"][L]
    for t in range(n):
        adv = adv0 * (1 + d["advances_growth"][t])
        iea = adv * (1 + other_iea_ratio)
        ta = iea / (1 - fixed_other_share)
        dep = dep0 * (1 + d["deposits_growth"][t])
        nii = d["nim"][t] * (iea + iea0) / 2
        oi = d["other_income_to_assets"][t] * (ta + ta0) / 2
        ti = nii + oi
        opex = d["cost_to_income"][t] * ti
        prov = d["credit_cost"][t] * (adv + adv0) / 2
        pbt = ti - opex - prov
        tax = pbt * d["tax_rate"][t]
        pat = pbt - tax
        div = pat * d["payout"][t]
        eq = eq0 + pat - div
        ol = other_liab_share * ta
        borr = ta - dep - ol - eq
        for k, v in (("advances", adv), ("iea", iea), ("total_assets", ta), ("deposits", dep), ("borrowings", borr),
                     ("other_liabilities", ol), ("equity", eq), ("nii", nii), ("other_income", oi), ("total_income", ti),
                     ("opex", opex), ("credit_provisions", prov), ("pbt", pbt), ("tax", tax), ("pat", pat), ("dividends", div),
                     ("roe", pat / ((eq + eq0) / 2)), ("roa", pat / ((ta + ta0) / 2)), ("cd_ratio", adv / dep),
                     ("equity_to_assets", eq / ta), ("nim", d["nim"][t]), ("borrowings_to_assets", borr / ta)):
            r[k].append(v)
        adv0, iea0, ta0, dep0, eq0 = adv, iea, ta, dep, eq
    return r


def rating(upside: float) -> str:
    return "BUY" if upside >= 0.15 else ("SELL" if upside <= -0.10 else "HOLD")


def value_bank(hist: BankHistory, d: Dict[str, List[float]], vi: BankValuationInputs,
               ke_delta: float = 0.0, g_delta: float = 0.0, roe_lr: Optional[float] = None) -> BankResult:
    der = hist.derived()
    f = forecast_bank(hist, d)
    ke, g = vi.ke + ke_delta, vi.terminal_growth + g_delta
    roe_lr = vi.long_run_roe if roe_lr is None else roe_lr
    warnings = []
    if ke <= g:
        raise BankDataError("Cost of equity must exceed terminal growth")
    if g > vi.risk_free_rate:
        warnings.append(f"Terminal growth {g:.2%} exceeds the riskless rate {vi.risk_free_rate:.2%}.")
    if min(f["borrowings"]) < 0:
        warnings.append("Forecast borrowings turn negative: deposits outgrow the balance sheet; review the growth drivers.")
    # subsidiaries: their cost is taken out of book value and their dividends out of earnings (valued separately)
    sub_cost = vi.cost_of_investment_in_subsidiaries
    bv0 = der["equity"][-1] - sub_cost
    bv_prev, pv = bv0, 0.0
    ri = []
    n = len(f["pat"])
    for t in range(n):
        # forecast other income is already ex subsidiary dividends (driver built from core other income)
        pat = f["pat"][t]
        x = pat - ke * bv_prev
        ri.append(x)
        pv += x / (1 + ke) ** (t + 1)
        bv_prev = bv_prev + pat - f["dividends"][t]
    bv_n = bv_prev
    justified = (roe_lr - g) / (ke - g)
    pv_tp = (justified - 1) * bv_n / (1 + ke) ** n
    bank_eq = bv0 + pv + pv_tp
    subs, sub_detail = 0.0, []
    for s in vi.subsidiaries:
        disc = vi.holdco_discount if s.get("listed", True) else 0.0     # book-valued unlisted ones are not discounted again
        val = s["value"] * s["stake"] * (1 - disc)
        subs += val
        sub_detail.append({**s, "attributable": s["value"] * s["stake"], "after_discount": val, "discount": disc})
    eq_val = bank_eq + subs
    vps_fye = eq_val / vi.shares
    # the bank is valued at 31 March and rolled forward; subsidiaries are already at today's market prices
    vps = (bank_eq / vi.shares) * (1 + ke) ** vi.roll_forward_years - vi.dividends_since_valuation_date + subs / vi.shares
    upside = vps / vi.price - 1
    pb_price = (vi.price * vi.shares - subs) / bv0        # price-to-book of the standalone bank, subsidiaries stripped out
    res = BankResult(hist.years[-1:] and list(range(hist.years[-1] + 1, hist.years[-1] + 1 + n)),
                     {**f, "residual_income": ri}, ke, bv0, pv, pv_tp, bank_eq, subs, sub_detail, eq_val, vps_fye, vps,
                     vi.price, upside, rating(upside), pb_price, justified, warnings)
    return res


def sensitivity(hist, d, vi) -> Dict:
    kes = [-0.01, -0.005, 0.0, 0.005, 0.01]
    roes = [-0.03, -0.015, 0.0, 0.015, 0.03]
    grid = [[value_bank(hist, d, vi, ke_delta=k, roe_lr=vi.long_run_roe + r).value_per_share for k in kes] for r in roes]
    return {"ke": [vi.ke + k for k in kes], "roe_lr": [vi.long_run_roe + r for r in roes], "grid": grid}


def implied_long_run_roe(hist, d, vi, lo=0.05, hi=0.60) -> Optional[float]:
    """Long-run ROE the current price implies, holding everything else."""
    f = lambda x: value_bank(hist, d, vi, roe_lr=x).value_per_share - vi.price
    if f(lo) * f(hi) > 0:
        return None
    for _ in range(80):
        m = (lo + hi) / 2
        if f(lo) * f(m) <= 0:
            hi = m
        else:
            lo = m
    return (lo + hi) / 2


def implied_cost_of_equity(hist, d, vi) -> Optional[float]:
    """Cost of equity at which the model value equals the current price, holding everything else."""
    ke = value_bank(hist, d, vi).ke
    f = lambda x: value_bank(hist, d, vi, ke_delta=x).value_per_share - vi.price
    lo, hi = vi.terminal_growth - ke + 0.002, 0.10
    if f(lo) < 0 or f(hi) > 0:
        return None
    for _ in range(80):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if f(m) > 0 else (lo, m)
    return ke + (lo + hi) / 2

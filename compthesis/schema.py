"""Standardised financial statement schema, forecast drivers, valuation inputs, loader, validation.

Conventions
-----------
* All money values share one unit (default: INR crore). Shares are in the same scale (crore),
  so equity value / shares gives value per share in INR.
* ``cogs`` and ``sga`` EXCLUDE depreciation. Depreciation (incl. amortisation) is its own line.
* ``capex``, ``dividends_paid`` are positive numbers meaning cash outflow.
* ``net_borrowings`` is positive for net new debt raised, negative for net repayment.
* ``equity`` is TOTAL equity including non-controlling interest; ``minority_interest`` is the NCI
  portion of it (a memo line, deducted in the valuation bridge).
* ``investments`` are treasury / non-operating financial investments and bank deposits that are not
  cash equivalents. ``cash`` follows the cash flow statement definition of cash equivalents (gross of
  overdrafts, which sit in short-term debt), so the cash change reconciles to the cash flow statement.
* ``lease_liabilities`` (Ind AS 116) are treated as debt. Right-of-use assets sit in ``net_ppe``.
* ``share_of_associates`` is post-tax equity-accounted profit; ``exceptional_items`` is a charge when
  positive. Both sit below EBIT and are excluded from FCFF.
* Nothing is ever estimated for missing historical data: missing required inputs raise DataError.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional

IS_ITEMS = ["revenue", "cogs", "sga", "depreciation", "other_income", "interest_expense",
            "share_of_associates", "exceptional_items", "tax_expense", "nci_share_of_profit"]
BS_ITEMS = [
    "cash", "investments", "receivables", "inventory", "other_current_assets", "net_ppe", "goodwill",
    "investments_in_associates", "other_noncurrent_assets",
    "payables", "other_current_liabilities", "short_term_debt", "long_term_debt", "lease_liabilities",
    "other_noncurrent_liabilities", "equity", "minority_interest",
]
CF_ITEMS = ["cfo", "capex", "other_investing", "associate_dividends", "net_borrowings", "dividends_paid",
            "other_financing"]  # associate_dividends is a memo: already inside other_investing
# default to 0 when absent (simple companies need not supply them)
OPTIONAL_ITEMS = {"other_investing", "other_financing", "investments", "investments_in_associates",
                  "lease_liabilities", "minority_interest", "share_of_associates", "exceptional_items",
                  "goodwill", "associate_dividends", "nci_share_of_profit"}
INPUT_ITEMS = IS_ITEMS + BS_ITEMS + CF_ITEMS

DRIVER_KEYS = [
    "revenue_growth", "cogs_pct", "sga_pct", "dep_rate", "capex_pct",
    "receivable_days", "inventory_days", "payable_days", "other_ca_pct", "other_cl_pct",
    "tax_rate", "interest_rate", "cash_yield", "payout", "net_borrowing", "associates_payout",
]
OPTIONAL_DRIVERS = {"associates_payout"}  # filled with zeros when absent

DAYS = 365.0


class DataError(ValueError):
    """Raised for structurally invalid or untrustworthy input data."""


def add_derived(r: Dict[str, List[float]]) -> None:
    """Add derived rows in place. Works for any mix of actual and forecast columns."""
    n = len(r["revenue"])
    idx = range(n)
    r["ebitda"] = [r["revenue"][i] - r["cogs"][i] - r["sga"][i] for i in idx]
    r["ebit"] = [r["ebitda"][i] - r["depreciation"][i] for i in idx]
    r["pbt"] = [r["ebit"][i] + r["other_income"][i] - r["interest_expense"][i]
                + r["share_of_associates"][i] - r["exceptional_items"][i] for i in idx]
    r["net_income"] = [r["pbt"][i] - r["tax_expense"][i] for i in idx]
    r["net_income_owners"] = [r["net_income"][i] - r["nci_share_of_profit"][i] for i in idx]
    r["total_debt"] = [r["short_term_debt"][i] + r["long_term_debt"][i] + r["lease_liabilities"][i] for i in idx]
    r["total_assets"] = [
        r["cash"][i] + r["investments"][i] + r["receivables"][i] + r["inventory"][i]
        + r["other_current_assets"][i] + r["net_ppe"][i] + r["goodwill"][i] + r["investments_in_associates"][i]
        + r["other_noncurrent_assets"][i] for i in idx
    ]
    r["total_liabilities"] = [
        r["payables"][i] + r["other_current_liabilities"][i] + r["short_term_debt"][i]
        + r["long_term_debt"][i] + r["lease_liabilities"][i] + r["other_noncurrent_liabilities"][i] for i in idx
    ]
    r["total_liab_equity"] = [r["total_liabilities"][i] + r["equity"][i] for i in idx]
    r["balance_check"] = [r["total_assets"][i] - r["total_liab_equity"][i] for i in idx]
    r["nwc"] = [
        r["receivables"][i] + r["inventory"][i] + r["other_current_assets"][i]
        - r["payables"][i] - r["other_current_liabilities"][i] for i in idx
    ]
    r["net_cash_flow"] = [
        r["cfo"][i] - r["capex"][i] + r["other_investing"][i] + r["net_borrowings"][i]
        - r["dividends_paid"][i] + r["other_financing"][i] for i in idx
    ]


@dataclass
class Financials:
    """Rows keyed by item name, one value per fiscal year. First ``n_hist`` columns are actuals."""
    years: List[int]
    r: Dict[str, List[float]]
    n_hist: int
    drivers: Optional["Drivers"] = None

    def __getitem__(self, key: str) -> List[float]:
        return self.r[key]

    @property
    def n(self) -> int:
        return len(self.years)

    @property
    def n_forecast(self) -> int:
        return self.n - self.n_hist

    def hist_slice(self) -> slice:
        return slice(0, self.n_hist)

    def fc_slice(self) -> slice:
        return slice(self.n_hist, self.n)


@dataclass
class Drivers:
    """Forecast assumptions, one list per driver, one value per forecast year."""
    values: Dict[str, List[float]]

    def __post_init__(self) -> None:
        n = len(next(iter(self.values.values()))) if self.values else 0
        for k in OPTIONAL_DRIVERS:
            self.values.setdefault(k, [0.0] * n)
        missing = [k for k in DRIVER_KEYS if k not in self.values]
        if missing:
            raise DataError(f"Missing drivers: {missing}")
        lens = {len(self.values[k]) for k in DRIVER_KEYS}
        if len(lens) != 1:
            raise DataError(f"Driver lists have unequal lengths: { {k: len(self.values[k]) for k in DRIVER_KEYS} }")

    @property
    def horizon(self) -> int:
        return len(self.values["revenue_growth"])

    def __getitem__(self, key: str) -> List[float]:
        return self.values[key]

    def copy(self) -> "Drivers":
        return Drivers({k: list(v) for k, v in self.values.items()})


@dataclass
class ValuationInputs:
    risk_free_rate: float
    beta: float
    equity_risk_premium: float
    pre_tax_cost_of_debt: float
    terminal_growth: float
    price: float            # current market price per share (INR)
    shares: float           # shares outstanding, same scale as money (crore)
    mid_year: bool = False
    exit_multiple: Optional[float] = None   # EV/EBITDA cross-check, optional
    wacc_tax_rate: Optional[float] = None   # default: final forecast-year tax rate
    # Roll the valuation from the last balance sheet date to the price date:
    # value today = value at FY end * (1 + cost of equity) ** years - dividends per share paid in between
    roll_forward_years: float = 0.0
    dividends_since_valuation_date: float = 0.0
    # Terminal value: if ronic is set, value-driver formula NOPAT*(1+g)*(1-g/RONIC)/(WACC-g); else Gordon on FCFF
    ronic: Optional[float] = None
    # Associates in the bridge: "book" or "ddm" (next-year dividend from associates / (Ke - g))
    associates_method: str = "book"
    other_debt_like: float = 0.0   # e.g. put-option liabilities for further stake purchases
    lending_debt: float = 0.0      # borrowings of a lending arm whose interest is already among operating costs: not deducted again
    fade_years: int = 0            # three-stage DCF: years of growth / return fade between forecast and terminal
    fade_return_floor: bool = False        # fade stage: return on new capital never starts below the cost of capital
    fade_return_cap: Optional[float] = None   # ... nor above this (models by rule: the return on the capital already in use)
    associates_value_override: Optional[float] = None   # used by reverse-DCF solvers to hold associates fixed


@dataclass
class Project:
    company: str
    ticker: str
    currency: str
    unit: str
    hist: Financials
    drivers: Optional[Drivers]
    valuation: Optional[ValuationInputs]
    source_notes: str = ""
    notes: Dict[str, str] = field(default_factory=dict)     # assumption key -> written justification
    reported: Optional[object] = None                         # reported.Reported when built from filings
    scenarios: Optional[list] = None                          # list of valuation.Scenario (None = defaults)
    segments: Optional[object] = None                         # segments.SegmentBuild; drives revenue growth
    peers_path: Optional[str] = None                          # comparable companies (peers.json)


def build_historical(years: List[int], items: Dict[str, List[float]]) -> Financials:
    if not years:
        raise DataError("No years given")
    if list(years) != sorted(set(years)):
        raise DataError("Years must be strictly ascending and unique")
    n = len(years)
    r: Dict[str, List[float]] = {}
    for k in INPUT_ITEMS:
        if k not in items:
            if k in OPTIONAL_ITEMS:
                r[k] = [0.0] * n
                continue
            raise DataError(f"Missing required historical item: {k}")
        vals = items[k]
        if len(vals) != n:
            raise DataError(f"Item {k} has {len(vals)} values, expected {n}")
        if any(v is None for v in vals):
            raise DataError(f"Item {k} contains null values; missing data is never estimated")
        r[k] = [float(v) for v in vals]
    unknown = set(items) - set(INPUT_ITEMS)
    if unknown:
        raise DataError(f"Unknown items: {sorted(unknown)}")
    add_derived(r)
    return Financials(years=list(years), r=r, n_hist=n)


@dataclass
class Issue:
    level: str   # "error" | "warning"
    message: str

    def __str__(self) -> str:
        return f"[{self.level.upper()}] {self.message}"


def validate(hist: Financials, tol: float = 0.5) -> List[Issue]:
    """Integrity checks on historical data. ``tol`` is absolute, in statement units."""
    issues: List[Issue] = []
    r = hist.r
    for i, y in enumerate(hist.years):
        if abs(r["balance_check"][i]) > tol:
            issues.append(Issue("error", f"FY{y}: balance sheet does not balance (assets - L&E = {r['balance_check'][i]:.2f})"))
        if r["revenue"][i] <= 0:
            issues.append(Issue("error", f"FY{y}: revenue must be positive"))
        for k in ("cash", "investments", "receivables", "inventory", "net_ppe", "payables", "short_term_debt",
                  "long_term_debt", "lease_liabilities", "minority_interest"):
            if r[k][i] < 0:
                issues.append(Issue("error", f"FY{y}: {k} is negative"))
        if i > 0:
            recon = r["cash"][i] - r["cash"][i - 1] - r["net_cash_flow"][i]
            if abs(recon) > tol:
                issues.append(Issue("error", f"FY{y}: cash change does not reconcile to cash flow statement (diff {recon:.2f})"))
            roll = r["equity"][i] - r["equity"][i - 1] - r["net_income"][i] + r["dividends_paid"][i]
            if abs(roll) > max(tol, 0.03 * abs(r["equity"][i])):
                issues.append(Issue("warning", f"FY{y}: equity roll-forward differs from NI - dividends by {roll:.2f} (buybacks, OCI, ESOP, minority?)"))
        if r["minority_interest"][i] > r["equity"][i]:
            issues.append(Issue("error", f"FY{y}: minority interest exceeds total equity"))
    if hist.n_hist < 3:
        issues.append(Issue("warning", "Fewer than 3 historical years: trends and driver defaults are weak"))
    return issues


def _drivers_from_dict(d: Dict[str, List[float]]) -> Drivers:
    return Drivers({k: [float(x) for x in v] for k, v in d.items()})


def load_project(path: str) -> Project:
    """Load a project JSON file (see examples/ for the format)."""
    with open(path, "r", encoding="utf-8") as fh:
        raw = json.load(fh)
    c = raw.get("company", {})
    h = raw["historical"]
    reported = None
    if "from_reported" in h:
        from .reported import load_reported_for_project, map_to_schema
        reported = load_reported_for_project(path, h["from_reported"])
        hist, fails = map_to_schema(reported)
        if fails:
            raise DataError("Reported data does not tie out:\n  " + "\n  ".join(fails))
    else:
        hist = build_historical(h["years"], h["items"])
    drivers = _drivers_from_dict(raw["drivers"]) if raw.get("drivers") else None
    segs = None
    if raw.get("segments"):
        from .segments import segments_from
        segs = segments_from(raw["segments"])
        if drivers is None:
            raise DataError("A segment build needs a drivers block for the other forecast assumptions")
        drivers.values["revenue_growth"] = segs.forecast(hist.r["revenue"][-1])["revenue_growth"]
    val = None
    if raw.get("valuation"):
        v = raw["valuation"]
        val = ValuationInputs(
            risk_free_rate=v["risk_free_rate"], beta=v["beta"],
            equity_risk_premium=v["equity_risk_premium"],
            pre_tax_cost_of_debt=v["pre_tax_cost_of_debt"],
            terminal_growth=v["terminal_growth"], price=v["price"], shares=v["shares"],
            mid_year=bool(v.get("mid_year", False)), exit_multiple=v.get("exit_multiple"),
            wacc_tax_rate=v.get("wacc_tax_rate"),
            roll_forward_years=float(v.get("roll_forward_years", 0.0)),
            dividends_since_valuation_date=float(v.get("dividends_since_valuation_date", 0.0)),
            ronic=v.get("ronic"), associates_method=v.get("associates_method", "book"),
            other_debt_like=float(v.get("other_debt_like", 0.0)), fade_years=int(v.get("fade_years", 0)),
        )
    return Project(
        company=c.get("name", "Unnamed"), ticker=c.get("ticker", ""),
        currency=c.get("currency", "INR"), unit=c.get("unit", "crore"),
        hist=hist, drivers=drivers, valuation=val, source_notes=c.get("source_notes", ""),
        notes=dict(raw.get("assumption_notes", {})), reported=reported,
        scenarios=_scenarios_from(raw.get("scenarios")), segments=segs,
        peers_path=(os.path.join(os.path.dirname(os.path.abspath(path)), raw["peers"]) if raw.get("peers") else None),
    )


def _scenarios_from(lst):
    if not lst:
        return None
    from .valuation import Scenario
    return [Scenario(s["name"], s.get("growth_delta", 0.0), s.get("cogs_delta", 0.0), s.get("wacc_delta", 0.0),
                     s.get("tg_delta", 0.0), s["probability"]) for s in lst]

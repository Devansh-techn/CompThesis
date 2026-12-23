"""Comparable-company analysis: trailing multiples for listed peers and the value they imply for the subject.

All peer inputs are as filed (FY consolidated results) plus a market price; see the project's peers.json.
"""
from __future__ import annotations

import json
import statistics
from dataclasses import dataclass
from typing import Dict, List, Optional

from .schema import Financials
from .valuation import DCFResult


@dataclass
class CompRow:
    name: str
    include: bool
    revenue: float
    ebitda: float
    norm_pat: float
    equity_owners: float
    market_cap: float
    ev: float
    revenue_growth: Optional[float]
    beta_3y: Optional[float]

    @property
    def ev_ebitda(self) -> float:
        return self.ev / self.ebitda

    @property
    def ev_sales(self) -> float:
        return self.ev / self.revenue

    @property
    def pe(self) -> float:
        return self.market_cap / self.norm_pat

    @property
    def pb(self) -> float:
        return self.market_cap / self.equity_owners

    @property
    def ebitda_margin(self) -> float:
        return self.ebitda / self.revenue

    @property
    def roe(self) -> float:
        return self.norm_pat / self.equity_owners


def load_peers(path: str) -> Dict:
    return json.load(open(path, encoding="utf-8"))


def peer_rows(peers: Dict) -> List[CompRow]:
    t = peers["statutory_tax_rate_for_normalisation"]
    rows = []
    for p in peers["peers"]:
        mcap = p["market_cap_override"] if p.get("market_cap_override") else p["price"] * p["shares_cr"]
        net_debt = p["debt"] + p["leases"] - p["cash_and_investments"]
        rows.append(CompRow(
            name=p["name"], include=p["include_in_median"], revenue=p["revenue"],
            ebitda=p["revenue"] - p["cogs_and_opex"],
            norm_pat=p["owners_pat"] + p["exceptional_charge"] * (1 - t),
            equity_owners=p["equity_owners"], market_cap=mcap, ev=mcap + net_debt + p["nci"],
            revenue_growth=(p["revenue"] / p["revenue_prior"] - 1) if p.get("revenue_prior") else None,
            beta_3y=p.get("beta_3y")))
    return rows


def subject_row(name: str, fin: Financials, res: DCFResult, tax_rate: float) -> CompRow:
    H = fin.n_hist - 1
    r = fin.r
    norm_pat = r["net_income_owners"][H] + r["exceptional_items"][H] * (1 - tax_rate)
    mcap = res.price * res.shares
    ev = mcap + _bridge(res)   # same bridge as the DCF: debt - cash - investments - associates + NCI + debt-like
    return CompRow(name=name, include=False, revenue=r["revenue"][H], ebitda=r["ebitda"][H], norm_pat=norm_pat,
                   equity_owners=r["equity"][H] - r["minority_interest"][H], market_cap=mcap, ev=ev,
                   revenue_growth=r["revenue"][H] / r["revenue"][H - 1] - 1, beta_3y=None)


def _bridge(res: DCFResult) -> float:
    return (res.total_debt - res.cash - res.investments - res.investments_in_associates
            + res.minority_interest + res.other_debt_like)


def ranges(rows: List[CompRow]) -> Dict[str, tuple]:
    inc = [x for x in rows if x.include]
    return {k: (min(getattr(x, k) for x in inc), max(getattr(x, k) for x in inc))
            for k in ("ev_ebitda", "ev_sales", "pe", "pb")}


def medians(rows: List[CompRow]) -> Dict[str, float]:
    inc = [x for x in rows if x.include]
    return {k: statistics.median(getattr(x, k) for x in inc)
            for k in ("ev_ebitda", "ev_sales", "pe", "pb", "ebitda_margin", "roe")}


def implied_values(subject: CompRow, med: Dict[str, float], res: DCFResult) -> Dict[str, float]:
    """Value per share of the subject at peer-median multiples (today's balance-sheet bridge)."""
    bridge = _bridge(res)
    return {
        "ev_ebitda": (med["ev_ebitda"] * subject.ebitda - bridge) / res.shares,
        "pe": med["pe"] * subject.norm_pat / res.shares,
        "pb": med["pb"] * subject.equity_owners / res.shares,
    }

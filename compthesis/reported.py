"""Declarative mapping from as-filed (reported) line items to the CompThesis standard schema.

One spec (mapping.json) drives both the Python mapper here and the Excel 'Reported' sheet formulas,
so the workbook shows exactly how each standardised number is built from the filing.

reported.json layout:  {"years": {"2026": {"source": {...}, "<section>": {"<key>": value, ...}, ...}}}
mapping.json layout:   {"items": {item: [[coef, "section.key"(, "delta")], ...]},
                        "tieouts": [{"label", "lhs": [[coef, "model:item" | "section.key"]], "rhs": [...]}]}
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .schema import DataError, Financials, build_historical

TIEOUT_TOL = 0.015  # reported figures are to 2 decimals; allow rounding in reported subtotals


@dataclass
class Reported:
    company: str
    basis: str
    years: List[int]
    data: Dict[int, Dict[str, Dict[str, Optional[float]]]]   # year -> section -> key -> value
    sources: Dict[int, Dict[str, str]]                      # year -> section -> source text
    mapping: Dict
    sections: List[Tuple[str, List[str]]] = field(default_factory=list)  # ordered (section, keys)

    def value(self, year: int, path: str) -> float:
        sec, key = path.split(".")
        try:
            v = self.data[year][sec][key]
        except KeyError as e:
            raise DataError(f"FY{year}: reported item {path} not found") from e
        if v is None:
            raise DataError(f"FY{year}: reported item {path} is null; missing data is never estimated")
        return float(v)


def load_reported(reported_path: str, mapping_path: str) -> Reported:
    raw = json.load(open(reported_path, encoding="utf-8"))
    mapping = json.load(open(mapping_path, encoding="utf-8"))
    years = sorted(int(y) for y in raw["years"])
    data, sources, order = {}, {}, {}
    for y in years:
        yd = raw["years"][str(y)]
        sources[y] = yd.get("source", {})
        data[y] = {s: v for s, v in yd.items() if s != "source" and isinstance(v, dict)}
        for s, kv in data[y].items():
            order.setdefault(s, [])
            for k in kv:
                if k not in order[s]:
                    order[s].append(k)
    # only keep keys the mapping or tie-outs use, plus every key (all are shown); keep file order
    return Reported(company=raw.get("company", ""), basis=raw.get("basis", ""), years=years, data=data,
                    sources=sources, mapping=mapping, sections=list(order.items()))


def _term_value(rep: Reported, i: int, term) -> float:
    coef, path = term[0], term[1]
    y = rep.years[i]
    if len(term) > 2 and term[2] == "delta":
        if i == 0:
            return 0.0
        return coef * (rep.value(y, path) - rep.value(rep.years[i - 1], path))
    return coef * rep.value(y, path)


def map_to_schema(rep: Reported) -> Tuple[Financials, List[str]]:
    """Build standardised historicals and run every tie-out. Returns (financials, tie-out failures)."""
    items: Dict[str, List[float]] = {}
    for item, terms in rep.mapping["items"].items():
        items[item] = [round(sum(_term_value(rep, i, t) for t in terms), 6) for i in range(len(rep.years))]
    hist = build_historical(rep.years, items)
    return hist, tieout_failures(rep, hist)


def tieout_values(rep: Reported, hist: Financials) -> List[Tuple[str, List[float], List[float]]]:
    out = []
    for t in rep.mapping.get("tieouts", []):
        lhs, rhs = [], []
        for i, y in enumerate(rep.years):
            def side(terms):
                s = 0.0
                for term in terms:
                    if term[1].startswith("model:"):
                        s += term[0] * hist.r[term[1][6:]][i]
                    else:
                        s += _term_value(rep, i, term)
                return s
            lhs.append(side(t["lhs"]))
            rhs.append(side(t["rhs"]))
        out.append((t["label"], lhs, rhs))
    return out


def tieout_failures(rep: Reported, hist: Financials) -> List[str]:
    fails = []
    for label, lhs, rhs in tieout_values(rep, hist):
        for i, y in enumerate(rep.years):
            if abs(lhs[i] - rhs[i]) > TIEOUT_TOL:
                fails.append(f"FY{y} {label}: mapped {lhs[i]:,.2f} vs reported {rhs[i]:,.2f} (diff {lhs[i] - rhs[i]:,.2f})")
    return fails


def load_reported_for_project(project_path: str, spec: Dict) -> Reported:
    base = os.path.dirname(os.path.abspath(project_path))
    return load_reported(os.path.join(base, spec["reported"]), os.path.join(base, spec["mapping"]))

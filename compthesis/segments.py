"""Segment revenue build: revenue growth is derived from business segments instead of a single rate.

Segment kinds:
  * "volume_price": growth = (1 + volume growth) * (1 + price/mix) - 1
  * "growth":       growth given directly
Revenue from operations = segment net sales * (1 + other operating revenue %).
The first forecast year grows from the last actual revenue from operations in the model.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

from .schema import DataError


@dataclass
class SegmentBuild:
    names: List[str]
    kinds: Dict[str, str]
    base: Dict[str, float]                   # last actual year net sales by segment
    history: Dict[str, Dict[int, float]]     # year -> value, for display
    inputs: Dict[str, Dict[str, List[float]]]
    other_operating_pct: List[float]
    source: str = ""
    notes: Dict[str, str] = None
    h1_check: Dict = None   # optional: actual first-half net sales of the first forecast year

    def segment_growth(self, name: str) -> List[float]:
        d = self.inputs[name]
        if self.kinds[name] == "volume_price":
            return [(1 + v) * (1 + p) - 1 for v, p in zip(d["volume"], d["price_mix"])]
        return list(d["growth"])

    def forecast(self, base_revenue: float) -> Dict[str, List[float]]:
        n = len(self.other_operating_pct)
        out: Dict[str, List[float]] = {}
        for nm in self.names:
            g = self.segment_growth(nm)
            if len(g) != n:
                raise DataError(f"Segment {nm}: {len(g)} years of inputs, expected {n}")
            vals, v = [], self.base[nm]
            for x in g:
                v = v * (1 + x)
                vals.append(v)
            out[nm] = vals
        out["net_sales"] = [sum(out[nm][t] for nm in self.names) for t in range(n)]
        out["revenue"] = [out["net_sales"][t] * (1 + self.other_operating_pct[t]) for t in range(n)]
        prev = [base_revenue] + out["revenue"][:-1]
        out["revenue_growth"] = [out["revenue"][t] / prev[t] - 1 for t in range(n)]
        return out


def segments_from(raw: Dict) -> SegmentBuild:
    names = [s["name"] for s in raw["segments"]]
    return SegmentBuild(
        names=names,
        kinds={s["name"]: s["kind"] for s in raw["segments"]},
        base={s["name"]: float(s["history"][str(raw["base_year"])]) for s in raw["segments"]},
        history={s["name"]: {int(k): float(v) for k, v in s["history"].items()} for s in raw["segments"]},
        inputs={s["name"]: {k: [float(x) for x in v] for k, v in s["forecast"].items()} for s in raw["segments"]},
        other_operating_pct=[float(x) for x in raw["other_operating_revenue_pct"]],
        source=raw.get("source", ""),
        notes={s["name"]: s.get("basis", "") for s in raw["segments"]},
        h1_check=raw.get("h1_check"),
    )

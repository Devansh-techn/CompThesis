"""Analyst flags and the number guard on AI text."""
import os

from compthesis.commentary import Flag, ai_commentary, flags, guard
from compthesis.forecast import forecast
from compthesis.schema import load_project

ROOT = os.path.join(os.path.dirname(__file__), "..")


def test_flags_only_cover_history_and_carry_numbers():
    p = load_project(os.path.join(ROOT, "data", "pidilite", "project.json"))
    fin = forecast(p.hist, p.drivers)
    fl = flags(fin)
    assert fl and all(f.year <= 2026 for f in fl)
    big = [f for f in fl if f.area == "margin" and f.year == 2024 and "gross" in f.text]
    assert big and big[0].values["bps"] == 888          # FY24 gross margin 42.7% -> 51.6%


def test_guard_rejects_invented_numbers():
    fl = [Flag(2024, "margin", "notable", "FY24 gross margin rose 888 bps to 51.6% (from 42.7%).", {})]
    assert guard("In FY24 gross margin rose 888 bps to 51.6%.", fl) == []
    assert guard("Gross margin rose to 51.6%, implying 30% EPS growth.", fl) == ["30"]


def test_ai_falls_back_when_ollama_unreachable():
    fl = [Flag(2024, "margin", "notable", "FY24 gross margin rose 888 bps to 51.6% (from 42.7%).", {})]
    out = ai_commentary(fl, "X", host="http://127.0.0.1:9", timeout=1)
    assert out["source"] == "rules" and "888" in out["text"]

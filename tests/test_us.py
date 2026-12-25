"""US companies: SEC 10-K figures on the same lines as Indian filings, in US$ million, through the same models."""
import json
import os
import tempfile

import openpyxl
import pytest

from compthesis import universe
from compthesis.filings import ordinary
from compthesis.summary_pdf import build

pytestmark = pytest.mark.skipif(not os.path.exists(os.path.join(universe.US_DATA, "index.json.gz")), reason="US data not built")


def test_apple_ties_and_dollars():
    rec = universe.record("us-aapl")
    assert rec["cc"] == "US" and rec["kind"] == "ordinary"
    for y in rec["years"]:
        _, ties = ordinary(y["P"], y["B"])
        for lab, a, b in ties:
            assert abs(a - b) <= max(1.0, 0.005 * abs(b)), (y["end"], lab, a, b)
    w = universe.workspace("us-aapl")
    assert w["currency"] == "USD" and w["unit"] == "million" and w["country"] == "US"
    text = json.dumps(w, ensure_ascii=False)
    for word in ("₹", "crore", "Nifty", "NSE"):
        assert word not in text, word
    assert "S&P 500" in text and "$" in text
    assert w["result"]["value"] > 0 and w["result"]["price"] > 0


def test_india_unchanged():
    w = universe.workspace("tcs")
    assert w["currency"] == "INR" and "₹" in json.dumps(w, ensure_ascii=False)


def test_banks_on_net_worth():
    w = universe.workspace("us-jpm")
    assert w["engine"] == "equity" and w["result"]["value"] > 0
    rec = universe.record("us-jpm")
    assert rec["kind"] == "nbfc" and rec["years"][-1]["B"]["PreferredShares"] > 0     # preferred shares kept out of common net worth


def test_workbook_and_pdf_in_dollars():
    with tempfile.TemporaryDirectory() as t:
        p = universe.workbook("us-msft", os.path.join(t, "m.xlsx"))
        wb = openpyxl.load_workbook(p)
        words = " ".join(str(c.value) for s in wb.worksheets for r in s.iter_rows() for c in r if isinstance(c.value, str) and not c.value.startswith("="))
        assert "INR" not in words and "crore" not in words and "USD" in words
        w = universe.workspace("us-msft")
        build(w, os.path.join(t, "s.pdf"))
        assert os.path.getsize(os.path.join(t, "s.pdf")) > 10000


def test_index_has_both_markets():
    rows = universe.index()
    us = [r for r in rows if r.get("cc") == "US"]
    assert len(us) >= 500 and len(rows) - len(us) >= 2000
    assert universe.middle("US") and universe.middle()

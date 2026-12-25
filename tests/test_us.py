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


def test_foreign_filers_in_dollars_per_ads():
    rec = universe.record("us-shel")
    f = rec["foreign"]
    assert f["ratio"] == 2 and f["form"] in ("20-F", "40-F")              # each Shell ADS is two ordinary shares
    w = universe.workspace("us-shel")
    assert w["result"]["value"] > 0 and "ADS" in w["reported_basis"]
    sap = universe.record("us-sap")["foreign"]
    assert sap["currency"] == "EUR" and 0.5 < sap["fx"] < 2


def test_foreign_without_a_readable_receipt_ratio_says_so():
    whys = [r.get("why") or "" for r in universe.us_records() if not r.get("m")]
    assert any("depositary receipt" in w for w in whys)


def test_sec_labels_read_as_plain_sectors():
    from tools.us.sectors import plain
    assert plain("Prepackaged Software") == "Software"
    assert plain("Retail, Grocery Stores") == "Retail"          # not Mining, though "stores" ends in "ores"
    assert plain("Wholesale, Hardware & Plumbing & Heating Equipment & Supplies") == "Wholesale"
    assert plain("National Commercial Banks") == "Banks"
    assert plain("") is None


def test_a_new_parent_keeps_the_history_of_the_company_it_replaced():
    from tools.us.build import merged
    old = {"facts": {"us-gaap": {"Revenues": {"units": {"USD": [{"end": "2025-12-31", "val": 1}]}}}}}
    new = {"cik": 2, "facts": {"us-gaap": {"Revenues": {"units": {"USD": [{"end": "2026-09-30", "val": 2}]}}}}}
    got = merged(old, new)["facts"]["us-gaap"]["Revenues"]["units"]["USD"]
    assert [r["val"] for r in got] == [1, 2]


def test_a_partial_cost_line_is_not_taken_for_total_costs():
    """ConocoPhillips types only its production costs as OperatingCostsAndExpenses; a total smaller than cost of sales is not a total."""
    from tools.us import build
    facts = {t: {"units": {"USD": [{"start": "2025-01-01", "end": "2025-12-31", "val": v * 1e6, "form": "10-K", "fp": "FY",
                                    "accn": "0000000000-26-000001", "filed": "2026-02-20"}]}}
             for t, v in {"Revenues": 58944, "OperatingCostsAndExpenses": 10331, "CostOfGoodsAndServicesSold": 22325,
                          "ProfitLoss": 7988, "IncomeTaxExpenseBenefit": 4668, "InterestExpense": 1176,
                          "DepreciationDepletionAndAmortization": 11500}.items()}
    facts["Assets"] = {"units": {"USD": [{"end": "2025-12-31", "val": 121939e6, "form": "10-K", "fp": "FY", "accn": "0000000000-26-000001", "filed": "2026-02-20"}]}}
    P, _ = build.year(build.Book(facts), "2025-12-31")
    assert abs(P["OtherIncome"]) < 1


def _fact(v, form, accn="0000000000-26-000001", start="2025-01-01", end="2025-12-31", unit_scale=1e6):
    f = {"end": end, "val": v * unit_scale, "form": form, "fp": "FY", "accn": accn, "filed": "2026-02-20"}
    return {**f, "start": start} if start else f


def test_a_canadian_10k_in_its_own_currency_is_read_like_a_20f():
    """Enbridge, Canadian Pacific and Imperial Oil file 10-Ks in Canadian dollars: no US-dollar 10-K figures, but not unreadable."""
    from tools.us import foreign
    g = {t: {"units": {"CAD": [_fact(v, "10-K")]}} for t, v in {"Revenues": 1000, "NetIncomeLoss": 100, "ProfitLoss": 100}.items()}
    g.update({t: {"units": {"CAD": [_fact(v, "10-K", start=None)]}} for t, v in {"Assets": 5000, "StockholdersEquity": 2000}.items()})
    assert foreign.currency(g, foreign.B.NET + foreign.B.WHOLE + foreign.B.REV) == "CAD"
    assert "2025-12-31" in foreign._annual(g, "NetIncomeLoss", "CAD")
    assert foreign.form_of(g, foreign.B.NET, "CAD", "0000000000-26-000001") == "10-K"
    P, B = foreign.B.year(foreign.Book(g, "CAD"), "2025-12-31")
    assert P["RevenueFromOperations"] == 1000 and B["Equity"] == 2000


def test_ifrs_equity_from_the_owners_line_when_the_total_is_not_tagged():
    """Spotify tags only equity attributable to owners; with no outside holders that is the whole."""
    from tools.us import foreign
    dur = {"Revenue": 17000, "ProfitLoss": 2200}
    inst = {"Assets": 15000, "EquityAttributableToOwnersOfParent": 8300}
    g = {t: {"units": {"EUR": [_fact(v, "20-F")]}} for t, v in dur.items()}
    g.update({t: {"units": {"EUR": [_fact(v, "20-F", start=None)]}} for t, v in inst.items()})
    P, B = foreign.ifrs_year(foreign.Book(g, "EUR"), "2025-12-31")
    assert B["Equity"] == 8300 and B["EquityAttributableToOwnersOfParent"] == 8300


def test_a_new_us_listing_is_not_called_foreign():
    from tools.us.build import domestic
    ten_q = {"facts": {"us-gaap": {"NetIncomeLoss": {"units": {"USD": [_fact(1, "10-Q")]}}}}}
    assert domestic({"stateOfIncorporation": "DE"}, ten_q)
    assert domestic({"stateOfIncorporation": "DE"}, {"facts": {}})
    assert not domestic({"stateOfIncorporation": "A6"}, ten_q)                       # Canada
    six_k = {"facts": {"ifrs-full": {"ProfitLoss": {"units": {"USD": [_fact(1, "6-K")]}}}}}
    assert not domestic({"stateOfIncorporation": "DE"}, six_k)
    for sym in ("us-cbrs", "us-hona"):
        r = universe.record(sym)
        if r:
            assert "foreign" not in (r.get("why") or "") and "10-K" in r["why"]


def test_utility_revenue_and_common_income_lines_are_read():
    """DTE and Xcel type sales only as RegulatedAndUnregulatedOperatingRevenue; Booking types FY25 profit only as income
    available to common shareholders. Each had been left with no full year at all."""
    from tools.us import build
    dur = {"RegulatedAndUnregulatedOperatingRevenue": 15814, "NetIncomeLossAvailableToCommonStockholdersBasic": 1459,
           "UtilitiesOperatingExpenseDepreciationAndAmortization": 1823, "OperatingIncomeLoss": 2374}
    g = {t: {"units": {"USD": [_fact(v, "10-K")]}} for t, v in dur.items()}
    g["Assets"] = {"units": {"USD": [_fact(56000, "10-K", start=None)]}}
    assert build.files_10k_any(g) and list(build.profit(g)) == ["2025-12-31"]
    P, _ = build.year(build.Book(g), "2025-12-31")
    assert P["RevenueFromOperations"] == 15814 and P["ProfitLossForPeriod"] == 1459 and P["DepreciationDepletionAndAmortisationExpense"] == 1823
    g["NetIncomeLoss"] = {"units": {"USD": [_fact(1462, "10-K")]}}                      # the owners' line wins when it is there
    assert build.profit(g)["2025-12-31"][0] == 1462e6

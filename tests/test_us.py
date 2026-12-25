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


def test_a_52_week_year_ending_in_january_is_the_year_before():
    """Lattice's FY2025 ended on 3 January 2026. Read as 2026 it left a gap after FY2024, and the model kept only one year."""
    from compthesis.auto import year_of
    from tools.us.build import same_year
    assert year_of("2026-01-03") == 2025 and year_of("2025-12-28") == 2025 and year_of("2026-01-31") == 2026 and year_of("2026-03-31") == 2026
    assert same_year("2022-12-31", "2023-01-01") and not same_year("2022-12-31", "2023-12-30")
    w = universe.workspace("us-lscc")
    assert universe.model(universe.record("us-lscc")).h.years == [2021, 2022, 2023, 2024, 2025]
    assert w["result"]["value"] > 0
    assert universe.model(universe.record("us-ati")).h.years[0] == 2022     # 31 December 2022 and 1 January 2023 are one year, counted once


def test_a_sales_line_smaller_than_its_own_costs_is_not_the_total():
    """General Mills types its joint venture's sales, about $2bn, as Revenues; its own $19.9bn are under the contract-revenue tag."""
    from tools.us import build
    fact = lambda v, end="2024-05-26": {"units": {"USD": [{"start": "2023-05-29", "end": end, "val": v * 1e6, "form": "10-K", "fp": "FY",
                                                           "accn": "0000000000-24-000001", "filed": "2024-06-26"}]}}
    facts = {"Revenues": fact(2037.8), "RevenueFromContractWithCustomerExcludingAssessedTax": fact(19857.2), "CostOfGoodsAndServicesSold": fact(12925.1),
             "OperatingIncomeLoss": fact(3431.7), "ProfitLoss": fact(2518.6), "IncomeTaxExpenseBenefit": fact(594.5)}
    facts["Assets"] = {"units": {"USD": [{"end": "2024-05-26", "val": 31470e6, "form": "10-K", "fp": "FY", "accn": "0000000000-24-000001", "filed": "2024-06-26"}]}}
    P, _ = build.year(build.Book(facts), "2024-05-26")
    assert P["RevenueFromOperations"] == 19857.2
    facts.pop("RevenueFromContractWithCustomerExcludingAssessedTax")     # with nothing better on file, what was filed stays
    P, _ = build.year(build.Book(facts), "2024-05-26")
    assert P["RevenueFromOperations"] == 2037.8
    assert min(y["P"]["RevenueFromOperations"] for y in universe.record("us-gis")["years"]) > 15000


def _ifrs(vals, end="2024-12-31", start="2024-01-01"):
    row = lambda v, dur: {"units": {"CAD": [{**({"start": start} if dur else {}), "end": end, "val": v * 1e6, "form": "40-F", "accn": "0000000000-25-000001", "filed": "2025-03-01"}]}}
    return {t: row(v, dur) for t, (v, dur) in vals.items()}


def test_ifrs_plant_filed_with_leased_assets_in_one_line_is_read():
    """Rogers, Novo Nordisk, National Grid, SAP and others file plant only as PropertyPlantAndEquipmentIncludingRightofuseAssets."""
    from tools.us import foreign
    g = _ifrs({"Revenue": (20604, True), "ProfitLoss": (1734, True), "Assets": (71411, False), "Equity": (10403, False),
               "PropertyPlantAndEquipmentIncludingRightofuseAssets": (25072, False), "RightofuseAssets": (2695, False),
               "PurchaseOfPropertyPlantAndEquipmentIntangibleAssetsOtherThanGoodwillInvestmentPropertyAndOtherNoncurrentAssets": (4100, True)})
    P, Bd = foreign.ifrs_year(foreign.Book(g, "CAD"), "2024-12-31")
    assert Bd["PropertyPlantAndEquipment"] == 25072                   # leased assets are inside it, not added twice
    assert P["PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities"] == -4100
    assert universe.record("us-nvo")["years"][-1]["B"]["PropertyPlantAndEquipment"] > 10000


def test_an_operating_profit_equal_to_gross_profit_is_before_depreciation():
    """Rogers tags adjusted EBITDA, sales less operating costs, as ProfitLossFromOperatingActivities. Taken for EBIT, depreciation
    fell out of operating costs and the value came out at five times the price."""
    from tools.us import foreign
    vals = {"Revenue": (20604, True), "CostOfSales": (10987, True), "ProfitLossFromOperatingActivities": (9617, True), "DepreciationAndAmortisationExpense": (4616, True),
            "ProfitLoss": (1734, True), "IncomeTaxExpenseContinuingOperations": (572, True), "FinanceCosts": (2295, True), "Assets": (71411, False), "Equity": (10403, False)}
    P, _ = foreign.ifrs_year(foreign.Book(_ifrs(vals), "CAD"), "2024-12-31")
    ebit = P["RevenueFromOperations"] - P["CostOfMaterialsConsumed"] - P["OtherExpenses"] - P["DepreciationDepletionAndAmortisationExpense"]
    assert abs(ebit - (9617 - 4616)) < 1 and abs(P["OtherIncome"]) < 600
    vals["ProfitLossFromOperatingActivities"] = (5001, True)           # a real operating profit is left alone
    P, _ = foreign.ifrs_year(foreign.Book(_ifrs(vals), "CAD"), "2024-12-31")
    assert abs(P["RevenueFromOperations"] - P["CostOfMaterialsConsumed"] - P["OtherExpenses"] - P["DepreciationDepletionAndAmortisationExpense"] - 5001) < 1


def test_a_depository_receipt_spelt_with_an_o_is_still_read():
    """Ecopetrol's cover reads "American Depository Shares ... each representing 20 common shares"; it was taken for one share."""
    from tools.us import foreign
    with tempfile.TemporaryDirectory() as t:
        open(os.path.join(t, "1.txt"), "w").write("Title of 12(b) Security Ecopetrol common shares par value COP 609 per share Trading Symbol EC Security Exchange Name NYSE "
                                                  "Title of 12(b) Security American Depository Shares (as evidenced by American Depository Receipts), each representing 20 common shares Trading Symbol EC")
        assert foreign.ads_ratio(1, "0000000000-25-000001", t) == 20
    rec = universe.record("us-ec")
    assert rec["foreign"]["ratio"] == 20 and rec["m"]["shares"] < 3000


def test_a_bargain_purchase_gain_is_left_out_of_the_return_on_net_worth():
    """First Citizens booked $9.8bn for buying Silicon Valley Bank below its net worth in FY23. Averaged into its return on
    net worth, that one gain carried the value to eight times the price."""
    from compthesis.auto import model
    a = model(universe.record("us-fcnca"))
    assert a.h.items[-3]["one_off"] > 9000
    assert a.drivers["roe"][0] < 0.15
    assert any("comes once" in c for c in a.caveats)
    assert universe.workspace("us-fcnca")["result"]["value"] < 2 * universe.record("us-fcnca")["m"]["price"]


def test_cash_filed_only_with_restricted_cash_is_read():
    """Procter & Gamble, GE, Danaher, Gilead, 3M and some forty others file their cash only as
    CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents. Read as nil, it was missing from the value and swelled working capital."""
    for cid in ("us-pg", "us-ge", "us-gild", "us-mmm"):
        assert all(y["B"]["CashAndCashEquivalents"] > 0 for y in universe.record(cid)["years"]), cid
    assert universe.record("us-pg")["years"][-1]["B"]["CashAndCashEquivalents"] == 9942


def test_a_utilitys_network_and_plant_beside_leased_cars_count_as_plant():
    """Southern, AEP, Entergy and other utilities file their network as PublicUtilitiesPropertyPlantAndEquipmentNet, some with a
    small "other" plant line beside it (AEP: $0.7bn against $82bn). General Motors files plant apart from cars it leases out."""
    for cid, least in (("us-so", 100000), ("us-aep", 80000), ("us-gm", 50000)):
        assert universe.record(cid)["years"][-1]["B"]["PropertyPlantAndEquipment"] > least, cid


def test_depreciation_filed_only_within_cost_of_sales_is_read():
    """PSEG files its depreciation only as CostOfGoodsAndServicesSoldDepreciationAndAmortization; read as nil, plant never wore out."""
    assert all(y["P"]["DepreciationDepletionAndAmortisationExpense"] > 1000 for y in universe.record("us-peg")["years"][-2:])

"""Companies whose results are filed only with BSE, built by hand from their annual reports."""
import pytest

from compthesis import universe
from compthesis.filings import ordinary

HAND = ["abbotindia", "bayercrop", "elantas", "mcx"]


@pytest.mark.parametrize("cid", HAND)
def test_every_year_ties_and_values(cid):
    rec = universe.record(cid)
    assert rec.get("hand") and len(rec["years"]) == 5
    for y in rec["years"]:
        assert y["url"].startswith("https://") and y["doc"]
        for lab, a, b in ordinary(y["P"], y["B"])[1]:
            assert abs(a - b) < 0.5, (y["end"], lab, a, b)
    w = universe.workspace(cid)
    assert w["engine"] == "fcff" and w["result"]["value"] > 0


def test_mcx_counts_members_money_as_debt():
    y = universe.record("mcx")["years"][-1]["B"]
    assert y["BorrowingsCurrent"] == pytest.approx(2372.21)          # trading margins and deposits held for members
    assert y["OtherNoncurrentFinancialLiabilities"] > 1367            # Core SGF


def test_other_bse_only_pages_say_where_to_look():
    w = universe.workspace("goldentobc")
    assert "BSE" in w["reason"] and any("screener.in" in l["url"] for l in w["elsewhere"])


def test_floor_only_where_no_value():
    w = universe.workspace("us-intc")
    assert w["result"]["value"] is None and w["floor"]["value"] > 0
    assert "floor" not in universe.workspace("tcs")


def test_new_listings_show_their_latest_balance_sheet():
    w = universe.workspace("manipalhos")
    assert w["result"]["value"] is None and w["floor"]["value"] > 0 and "part of a year" in w["reason"]

"""Models built by rule for every NSE company: the mapping, the lender engine, the rules and the pages they feed."""
import json
import math
import os

import pytest
from fastapi.testclient import TestClient

from api.app import app
from compthesis import equity as eqm
from compthesis import universe as uni
from compthesis.auto import history, model
from compthesis.filings import FORMS, Unusable, facts, ordinary
from compthesis.schema import load_project
from compthesis.workspace import Case, CaseError

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
client = TestClient(app)
IDX = {r["id"]: r for r in uni.index()}
pick = lambda n, f: [r["id"] for r in uni.index() if f(r) and r["id"] not in uni.FULL][:n]
CASH = pick(8, lambda r: r["engine"] == "fcff" and r["value"])
LEND = pick(8, lambda r: r["engine"] == "equity" and r["value"])
NOVALUE = pick(4, lambda r: r["engine"] == "fcff" and not r["value"])
SHUT = pick(4, lambda r: r["engine"] == "none")


# ---------------------------------------------------------------- what was filed
@pytest.mark.parametrize("cid,rec", [("asian_paints", "asianpaint"), ("pidilite", "pidilitind")])
def test_the_exchange_form_gives_the_figures_copied_from_the_annual_reports(cid, rec):
    """Two companies were transcribed by hand from their annual reports. The automatic reading must land on the same lines."""
    by_hand = load_project(os.path.join(ROOT, "data", cid, "project.json")).hist
    h = history(uni.record(rec))
    same = ["revenue", "cogs", "sga", "depreciation", "other_income", "interest_expense", "tax_expense", "nci_share_of_profit", "receivables", "inventory", "net_ppe", "goodwill", "equity", "cfo", "capex", "dividends_paid"]
    checked = 0
    for y, it in zip(h.years, h.items):
        k = by_hand.years.index(y)
        for item in same:
            assert it[item] == pytest.approx(by_hand.r[item][k], abs=1.0, rel=1e-3), (cid, y, item)
            checked += 1
    assert checked >= 48


def test_bank_net_worth_and_profit_match_hdfc_banks_own_statement():
    h = history(uni.record("hdfcbank"))
    assert h.items[-1]["equity"] == pytest.approx(581514, abs=5) and h.items[-1]["pat"] == pytest.approx(76026, abs=5)


def test_a_filing_without_a_balance_sheet_is_refused_and_mutual_funds_are_not_factories():
    with pytest.raises(Unusable):
        ordinary({"RevenueFromOperations": 10.0}, {})
    P = {"RevenueFromOperations": 100.0, "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities": 5.0, "PurchaseOfInvestmentPropertyClassifiedAsInvestingActivities": 900.0}
    B = {"Assets": 80.0, "Equity": 50.0, "CurrentAssets": 40.0, "CurrentLiabilities": 20.0, "PropertyPlantAndEquipment": 30.0}
    assert ordinary(P, B)[0]["capex"] == 5.0        # many companies type purchases of funds on the investment property line


def test_forms_keep_only_what_was_filed():
    P, B = facts("ordinary", {"RevenueFromOperations": "1000000000", "OtherIncome": "0", "Income": "0", "Madeup": "5"}, {"Assets": "20000000"})
    assert P == {"RevenueFromOperations": 100.0, "Income": 0.0} and B == {"Assets": 2.0}
    assert all(len({t for t, _, _ in rows}) == len(rows) for f in FORMS.values() for rows in f.values())


# ---------------------------------------------------------------- the lender engine
def _vi(**k):
    return eqm.EquityInputs(**{**dict(risk_free_rate=0.0542, beta=1.0, equity_risk_premium=0.0708, terminal_growth=0.05, long_run_roe=0.14, price=100.0, shares=10.0), **k})


def test_a_company_that_earns_exactly_what_is_asked_is_worth_its_net_worth():
    vi = _vi(long_run_roe=0.125)
    r = eqm.run(1000.0, 2026, {"roe": [0.125] * 5, "payout": [0.4] * 5}, vi)
    assert r.equity_value == pytest.approx(1000.0) and r.justified_pb == pytest.approx(1.0)


def test_residual_income_equals_the_dividends_discounted():
    vi, d = _vi(), {"roe": [0.18, 0.175, 0.17, 0.165, 0.16], "payout": [0.3] * 5}
    r = eqm.run(1000.0, 2026, d, vi)
    ke, pv, t = r.ke, 0.0, 0
    for x in r.rows["dividends"]:
        t += 1
        pv += x / (1 + ke) ** t
    for p, o, g in zip(r.fade["pat"], r.fade["open"], r.fade["growth"]):
        t += 1
        pv += (p - g * o) / (1 + ke) ** t
    end = r.fade["open"][-1] * (1 + r.fade["growth"][-1])
    pv += end * (vi.long_run_roe - vi.terminal_growth) / (ke - vi.terminal_growth) / (1 + ke) ** t
    assert r.equity_value == pytest.approx(pv, rel=1e-9)


# ---------------------------------------------------------------- every company
def test_the_whole_main_board_is_there():
    rows = uni.index()
    assert len(rows) > 2600 and len({r["id"] for r in rows}) == len(rows)
    valued = [r for r in rows if r["value"]]
    assert len(valued) > 1500
    assert all(r["value"] > 0 for r in valued)
    assert all(r["value"] or r["reason"] for r in rows), "a company without a value must say why"
    assert set(uni.FULL) <= set(IDX)


@pytest.mark.parametrize("cid", CASH + LEND)
def test_model_is_consistent_and_unrated(cid):
    w = uni.workspace(cid)
    r = w["result"]
    assert w["auto"] and r["rating"] is None and r["value"] == IDX[cid]["value"]
    assert r["price"] == IDX[cid]["price"] and r["low"] <= r["value"] <= r["high"]
    for t in w["statements"]:
        for row in t["rows"]:
            if row.get("s") == "check":
                assert all(v is None or abs(v) < 0.5 for v in row["vals"]), (cid, row["label"])
    assert w["bridge"][-1]["v"] == pytest.approx(r["fye"] * next(x["v"] for x in w["fixed"] if x["label"].startswith("Shares")), rel=1e-3)
    assert sum(x["v"] for x in w["bridge"] if not x["total"]) == pytest.approx(w["bridge"][-1]["v"], abs=2)
    assert all(d["note"] for g in w["drivers"] for d in g["rows"]) and all(x["note"] for x in w["inputs"] if x["key"] != "price")
    assert "BUY" not in json.dumps(w) and "SELL" not in json.dumps(w)


@pytest.mark.parametrize("cid", CASH[:3] + LEND[:3])
def test_needs_put_the_value_on_the_price(cid):
    w = uni.workspace(cid)
    if w["engine"] == "equity":
        roe = next(x["v"] for x in w["needs"] if "net worth" in x["what"])
        got = uni.workspace(cid, Case(drivers={"roe": [roe] * 5}, inputs={"long_run_roe": roe}), False)
    else:
        rate = next(x["v"] for x in w["needs"] if x["what"] == "cost of capital")
        got = uni.workspace(cid, Case(levers={"wacc_delta": rate - next(x["v"] for x in w["coc"] if "WACC" in x["label"])}), False)
    assert got["result"]["value"] == pytest.approx(w["result"]["price"], rel=0.02)


@pytest.mark.parametrize("cid", NOVALUE)
def test_a_company_without_a_value_can_be_given_a_margin(cid):
    w = uni.workspace(cid)
    assert w["result"]["value"] is None and w["reason"]
    rows = {d["key"]: d for g in w["drivers"] for d in g["rows"]}
    kinder = uni.workspace(cid, Case(drivers={"cogs_pct": [0.2] * 5, "sga_pct": [0.1] * 5, "revenue_growth": rows["revenue_growth"]["vals"]}), False)
    assert kinder["result"]["value"] is None or kinder["result"]["value"] > 0


@pytest.mark.parametrize("cid", SHUT)
def test_a_company_that_cannot_be_modelled_still_opens(cid):
    r = client.get(f"/api/companies/{cid}")
    assert r.status_code == 200
    w = r.json()
    assert w["engine"] == "none" and w["reason"] and w["result"]["value"] is None
    with pytest.raises(CaseError):
        uni.workspace(cid, Case(inputs={"beta": 1.0}))


def test_growth_never_outruns_what_profit_can_pay_for():
    for cid in CASH:
        a = model(uni.record(cid))
        g = a.project.drivers["revenue_growth"]
        assert 0 <= min(g) and max(g) <= 0.20 + 1e-9
        assert a.vi.terminal_growth <= 0.05 and a.vi.ronic > 0 and 0.6 <= a.vi.beta <= 1.8


# ---------------------------------------------------------------- the site
def test_list_search_and_files():
    u = client.get("/api/universe").json()
    col = {c: i for i, c in enumerate(u["cols"])}
    ids = [r[col["id"]] for r in u["rows"]]
    assert "asian_paints" in ids and "asianpaint" not in ids and "tcs" in ids
    ours = client.get("/api/companies/asian_paints").json()["result"]["value"]
    assert u["rows"][ids.index("asian_paints")][col["value"]] == ours, "the researched value wins over the automatic one"
    assert 0 < u["middle"] < 2
    assert client.get("/api/companies/nosuchcompany").status_code == 404


def test_workbook_agrees_with_the_page(tmp_path):
    import openpyxl
    r = client.get(f"/api/companies/{CASH[0]}/files/model")
    assert r.status_code == 200 and "spreadsheetml" in r.headers["content-type"] and "attachment" in r.headers["content-disposition"]
    p = tmp_path / "m.xlsx"
    p.write_bytes(r.content)
    wb = openpyxl.load_workbook(p)
    text = " ".join(str(c.value) for ws in wb for row in ws.iter_rows() for c in row if isinstance(c.value, str))
    assert '"BUY"' not in text and '"SELL"' not in text and "Nobody has reviewed it" in text
    assert client.get(f"/api/companies/{CASH[0]}/files/report").status_code == 404
    assert client.get(f"/api/companies/{LEND[0]}/files/model").status_code == 200


def test_bad_cases_say_what_is_wrong():
    for body in ({"inputs": {"beta": 99}}, {"drivers": {"nope": [1] * 5}}, {"levers": {"x": 1}}, {"inputs": {"terminal_growth": 0.12, "risk_free_rate": 0.0}}):
        for cid in (CASH[0], LEND[0]):
            r = client.post(f"/api/companies/{cid}/case", json=body)
            assert r.status_code == 422 and r.json()["detail"], (cid, body)
    assert math.isfinite(client.post(f"/api/companies/{LEND[0]}/case", json={"levers": {"roe_delta": 0.01}}).json()["result"]["value"])


def test_permitted_to_trade_is_read_from_the_circular_and_the_listing_date():
    from tools.universe.ptt import pick
    rows = [{"SYMBOL": "HAWKINCOOK", " ISIN NUMBER": "INE979B01015", " DATE OF LISTING": "20-APR-2026"},
            {"SYMBOL": "GNRL", " ISIN NUMBER": "INE207H01026", " DATE OF LISTING": "20-APR-2026"},        # new ISIN after a split
            {"SYMBOL": "LANCER", " ISIN NUMBER": "INE359X01010", " DATE OF LISTING": "14-OCT-2026"},      # named, then listed outright
            {"SYMBOL": "M&M", " ISIN NUMBER": "INE101A01026", " DATE OF LISTING": "20-APR-2026"}]          # not named
    got = pick(rows, {"2026-04-20": ("u", {"INE979B01015", "INE207H01018", "INE359X01010"})})
    assert set(got) == {"hawkincook", "gnrl"} and got["gnrl"]["since"] == "2026-04-20"


def test_a_permitted_to_trade_company_is_not_promised_nse_filings():
    from compthesis.auto import model
    rec = {"id": "x", "sym": "X", "name": "X", "years": [], "kind": None, "basis": "C", "listed": "2026-04-20",
           "ptt": {"since": "2026-04-20", "url": "u"}}
    r = model(rec).reason
    assert "permitted to trade" in r and "listed on BSE" in r and "files nothing with the NSE" in r
    assert "joined" not in r and "builds itself" not in r
    rec.pop("ptt")
    r = model(rec).reason
    assert "joined the NSE's main board on 20 April 2026" in r
    ids = uni._ptt(uni.DATA)
    if ids:
        rec = uni.record(next(iter(ids)))
        assert rec is None or rec.get("ptt")

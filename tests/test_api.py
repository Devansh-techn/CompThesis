"""Web API: same numbers as the engine."""
import os

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from api.app import app  # noqa: E402
from compthesis.forecast import forecast  # noqa: E402
from compthesis.schema import load_project  # noqa: E402
from compthesis.valuation import run_dcf  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
client = TestClient(app)


def _get(cid):
    return client.get(f"/api/companies/{cid}").json()


def _case(cid, **body):
    return client.post(f"/api/companies/{cid}/case", json=body)


def test_companies_and_detail_match_engine():
    r = client.get("/api/companies").json()
    assert {"asian_paints", "pidilite", "hdfc_bank"} <= {c["id"] for c in r} and not any("error" in c for c in r)
    p = load_project(os.path.join(ROOT, "data", "pidilite", "project.json"))
    v = run_dcf(forecast(p.hist, p.drivers), p.valuation).value_per_share
    d = _get("pidilite")
    assert abs(d["result"]["value"] - v) < 0.01 and len(d["years"]) == 10 and d["n_hist"] == 5
    assert all(c["ok"] for c in d["checks"] if c["group"] != "Inside the valuation")


@pytest.mark.parametrize("cid", ["asian_paints", "pidilite", "hdfc_bank"])
def test_empty_case_is_the_published_model(cid):
    a, b = _get(cid), _case(cid).json()
    assert a["result"] == b["result"] and a["statements"] == b["statements"] and a["schedule"] == b["schedule"]
    assert all(x["vals"] == x["model"] for g in a["drivers"] for x in g["rows"]) and all(x["val"] == x["model"] for x in a["inputs"])


@pytest.mark.parametrize("cid", ["asian_paints", "pidilite", "hdfc_bank"])
def test_every_part_is_internally_consistent(cid):
    d = _get(cid)
    res = d["result"]
    bridge = d["bridge"]
    parts = [x["v"] for x in bridge if not x["total"]]
    assert sum(parts) == pytest.approx(bridge[-1]["v"], abs=1.5)
    worth = [r for t in d["schedule"] for r in t["rows"] if r["label"] == "Worth today"]
    assert sum(worth[0]["vals"]) == pytest.approx(next(x["v"] for x in bridge if x["label"].startswith(("Cash flows", "Residual income"))), abs=1)
    assert d["terminal"][-1]["v"] == pytest.approx(next(x["v"] for x in bridge if x["label"] == "Everything after"), abs=1)
    g = d["grids"][0]["grid"]
    assert g[2][2] == pytest.approx(res["value"], abs=0.02)
    checks = [r for t in d["statements"] for r in t["rows"] if r.get("s") == "check"]
    assert checks and all(abs(v or 0) < 0.5 for r in checks for v in r["vals"])
    # figures quoted in the chain are the model's own
    assert any(f"{res['value']:,.0f}" in x["out"] for x in d["chain"])


def test_needs_reproduce_the_price():
    d = _get("asian_paints")
    need = {x["what"]: x["v"] for x in d["needs"]}
    wacc = d["coc"][-1]["v"]
    v = _case("asian_paints", levers={"wacc_delta": need["cost of capital"] - wacc}).json()["result"]["value"]
    assert v == pytest.approx(d["result"]["price"], rel=0.02)      # associates are held fixed in the solver
    b = _get("hdfc_bank")
    need = {x["what"]: x["v"] for x in b["needs"]}
    assert _case("hdfc_bank", inputs={"long_run_roe": need["return on equity, long run"]}).json()["result"]["value"] == pytest.approx(b["result"]["price"], abs=0.5)
    ke = b["coc"][-1]["v"]
    assert _case("hdfc_bank", levers={"ke_delta": need["cost of equity"] - ke}).json()["result"]["value"] == pytest.approx(b["result"]["price"], abs=0.5)


def test_a_changed_driver_moves_every_model_and_still_balances():
    a = _get("asian_paints")
    vol = next(x for g in a["drivers"] for x in g["rows"] if x["key"] == "seg|0|volume")
    b = _case("asian_paints", drivers={"seg|0|volume": [x + 0.05 for x in vol["vals"]], "receivable_days": [60] * 5}, inputs={"beta": 1.0}).json()
    rev = lambda d: d["statements"][0]["rows"][0]["vals"]
    assert rev(b)[4] == rev(a)[4] and rev(b)[-1] > rev(a)[-1] * 1.15
    assert b["coc"][-1]["v"] > a["coc"][-1]["v"]
    assert all(abs(v or 0) < 0.01 for t in b["statements"] for r in t["rows"] if r.get("s") == "check" for v in r["vals"])
    follows = next(x for g in b["drivers"] for x in g["rows"] if x["key"] == "revenue_growth")
    assert follows["locked"] and follows["vals"][0] > follows["model"][0]
    h = _case("hdfc_bank", drivers={"nim": [0.04] * 5}).json()
    assert h["result"]["value"] > _get("hdfc_bank")["result"]["value"]
    assert all(abs(v or 0) < 0.5 for t in h["statements"] for r in t["rows"] if r.get("s") == "check" for v in r["vals"])


@pytest.mark.parametrize("cid,body", [
    ("asian_paints", {"levers": {"wacc_delta": 0.5}}), ("asian_paints", {"levers": {"nope": 0.0}}), ("asian_paints", {"drivers": {"cogs_pct": [0.5]}}),
    ("asian_paints", {"drivers": {"revenue_growth": [0.1] * 5}}), ("asian_paints", {"drivers": {"seg|9|volume": [0.1] * 5}}), ("asian_paints", {"inputs": {"beta": 99}}),
    ("asian_paints", {"inputs": {"terminal_growth": 0.12}}), ("hdfc_bank", {"inputs": {"ronic": 0.2}}), ("hdfc_bank", {"levers": {"ke_delta": -0.08}}), ("hdfc_bank", {"drivers": {"nim": [2] * 5}})])
def test_bad_cases_are_refused(cid, body):
    r = _case(cid, **body)
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_refusals_say_the_limit_in_the_units_the_reader_typed():
    assert _case("asian_paints", drivers={"cogs_pct": [5] * 5}).json()["detail"] == "Cost of goods, share of revenue must be between 0% and 150%"
    assert _case("hdfc_bank", inputs={"beta": 9}).json()["detail"] == "Beta must be between 0.1 and 3"


def test_unknown_company_404():
    assert client.get("/api/companies/nope").status_code == 404


def test_extract_endpoint():
    pdf = os.path.join(ROOT, "data", "pidilite", "sources", "Pidilite_FY2026_Consolidated_Financial_Statements.pdf")
    if not os.path.exists(pdf):
        pytest.skip("annual-report PDFs not downloaded (see data/SOURCES.md)")
    with open(pdf, "rb") as f:
        r = client.post("/api/extract", files={"file": ("p.pdf", f, "application/pdf")})
    j = r.json()
    assert r.status_code == 200 and j["years"] == [2026, 2025]
    assert all(c["ok"] for c in j["checks"])


def test_files_and_list():
    for c in client.get("/api/companies").json():
        d = _get(c["id"])
        for kind in ("model", "report", "onepager", "cover"):
            assert client.get(d["files"][kind]).status_code == 200, (c["id"], kind)
        assert c["price_date"] == "2026-12-22" and len(c["chain"]) == 10 and c["low"] < c["value"] < c["high"]
    assert client.get("/api/companies/pidilite/files/nope").status_code == 404


def test_reported_lines_carry_page_and_destination():
    d = _get("asian_paints")
    bs = d["reported"][0]
    assert bs["title"] == "Balance sheet" and "pp. 460-461" in bs["sources"][-1]["text"] and bs["sources"][-1]["url"].startswith("https://")
    ppe = bs["rows"][0]
    assert ppe["label"] == "Property, plant and equipment" and "property, plant" in ppe["feeds"]


def test_public_mode_switches_off_upload_and_local_ai(monkeypatch):
    import api.app as m
    assert client.get("/api/health").json()["features"] == {"extract": True, "local_ai": True}
    monkeypatch.setattr(m, "PUBLIC", True)
    assert client.get("/api/health").json()["features"] == {"extract": False, "local_ai": False}
    r = client.post("/api/extract", files={"file": ("p.pdf", b"%PDF-1.4", "application/pdf")})
    assert r.status_code == 403
    assert client.get("/api/companies/pidilite/commentary").status_code == 403


def test_front_page_carries_its_own_address_and_current_figures():
    """Link previews are fixed text, so this fails when the price or the value moves and the text does not."""
    r = client.get("/", headers={"host": "compthesis.example", "x-forwarded-proto": "https"})
    assert r.status_code == 200 and 'content="https://compthesis.example/share.png"' in r.text
    s = client.get("/api/landing").json()["story"]
    assert f"₹{s['price']:,.0f}" in r.text and f"₹{s['value']:,.0f}" in r.text
    evil = client.get("/", headers={"host": 'x"><script>'})
    assert '"><script>' not in evil.text.replace('"></script>', "")


def test_unknown_addresses_get_a_page_not_json():
    r = client.get("/no-such-page")
    assert r.status_code == 404 and "There is no page here" in r.text


def test_the_hosted_app_starts_with_only_its_listed_packages():
    """matplotlib, Playwright and the rest are for building reports. The public server does not install them."""
    import re
    import subprocess
    import sys
    import tomllib
    with open(os.path.join(ROOT, "pyproject.toml"), "rb") as f:
        deps = sorted(tomllib.load(f)["project"]["dependencies"])
    listed = [x.strip() for x in open(os.path.join(ROOT, "requirements-web.txt")) if x.strip() and not x.startswith("#")]
    assert deps == sorted(listed)
    code = ("import sys\nfor m in ('matplotlib', 'numpy', 'pandas', 'playwright', 'PIL', 'pytest', 'httpx'): sys.modules[m] = None\n"
            "from api import app as a\n[a._workspace(c) for c in a._company_dirs()]\na.landing(); a.companies()\n"
            "assert a.PUBLIC and all('error' not in c for c in a.companies()) and len(a.landing()['companies']) == len(a._company_dirs())")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env={**os.environ, "VERCEL": "1"}, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]

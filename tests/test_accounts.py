"""The sign-in wall: what is open, what is not, and that a token is never trusted on its own word."""
import base64
import json
import os
import re
import sys
import time

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from fastapi.testclient import TestClient  # noqa: E402

import api.accounts as acc  # noqa: E402
from api.app import app  # noqa: E402

BASE = "https://project.supabase.test"


def token(exp=3600, iss=f"{BASE}/auth/v1", tag="a"):
    b = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")
    return f"{b({'alg': 'ES256'})}.{b({'exp': time.time() + exp, 'iss': iss, 'sub': 'u1', 'tag': tag})}.sig"


@pytest.fixture
def wall(monkeypatch):
    """Accounts on, with a stand-in for Supabase that knows one genuine token."""
    good, asked = token(tag="good"), []
    monkeypatch.setattr(acc, "URL", BASE)
    monkeypatch.setattr(acc, "KEY", "publishable")
    monkeypatch.setattr(acc, "_seen", {})
    monkeypatch.setattr(acc, "_ask_supabase", lambda t: asked.append(t) or ({"id": "u1", "email": "a@b.in", "user_metadata": {"full_name": "A"}} if t == good else None))
    return TestClient(app), good, asked


CLOSED = [("GET", "/api/companies/pidilite/files/model"), ("GET", "/api/companies/pidilite/files/report"), ("GET", "/api/companies/tcs/files/model"), ("GET", "/api/companies/pidilite/commentary"), ("POST", "/api/extract")]
OPEN = {"/api/health", "/api/session", "/api/landing", "/api/landing/covers/{cid}", "/api/companies", "/api/universe", "/api/companies/{cid}", "/api/companies/{cid}/case", "/api/count", "/api/stats"}


def test_every_route_is_either_listed_open_or_guarded():
    """A route added later is caught here if it forgets the guard."""
    for r in app.routes:
        if getattr(r, "path", "").startswith("/api/") and r.path not in OPEN:
            assert any(d.dependency is acc.signed_in for d in r.dependencies), r.path


def test_guests_can_look_around_but_not_take_files(wall):
    c, _, _ = wall
    for m, u in CLOSED:
        assert c.request(m, u, **({"json": {}} if m == "POST" else {})).status_code == 401, u
    assert c.get("/api/health").json()["accounts"] == {"url": BASE, "key": "publishable"}
    assert c.get("/api/landing").status_code == 200 and c.get("/api/landing/covers/pidilite").headers["content-type"] == "image/png"
    for x in c.get("/api/companies").json():
        assert c.get(x["cover"]).status_code == 200          # nothing a guest sees points at a closed address
    assert c.post("/api/companies/pidilite/case", json={"levers": {"cogs_delta": 0.01}}).status_code == 200


def test_sign_in_opens_the_app_and_sign_out_closes_it(wall):
    c, good, asked = wall
    r = c.post("/api/session", json={"token": good})
    assert r.json() == {"email": "a@b.in", "name": "A"}
    ck = r.headers["set-cookie"]
    assert "HttpOnly" in ck and re.search("samesite=lax", ck, re.I) and "Path=/api" in ck
    for _ in range(3):
        assert c.get("/api/companies/pidilite/files/onepager").status_code == 200   # plain links carry the cookie
    assert len(asked) == 1                                                        # remembered, not asked every time
    c.delete("/api/session")
    assert c.get("/api/companies/pidilite/files/onepager").status_code == 401


def test_cookie_is_secure_over_https(wall):
    _, good, _ = wall
    c = TestClient(app, base_url="https://testserver")
    assert "Secure" in c.post("/api/session", json={"token": good}).headers["set-cookie"]


def test_bad_tokens_are_refused_and_most_never_reach_supabase(wall):
    c, _, asked = wall
    for t in ("", "x", "a.b.c", token(exp=-5), token(iss="https://evil.test/auth/v1"), "a" * 8000):
        assert c.post("/api/session", json={"token": t}).status_code == 401
    assert asked == []
    assert c.post("/api/session", json={"token": token(tag="forged")}).status_code == 401 and len(asked) == 1


def test_a_token_is_checked_again_after_a_while_and_never_outlives_itself(wall, monkeypatch):
    c, good, asked = wall
    c.post("/api/session", json={"token": good})
    t0 = time.time()
    monkeypatch.setattr(acc.time, "time", lambda: t0 + acc.RECHECK + 1)
    assert acc.verify(good) and len(asked) == 2
    monkeypatch.setattr(acc.time, "time", lambda: t0 + 3601)
    assert acc.verify(good) is None and len(asked) == 2


def test_a_copy_without_accounts_is_open():
    c = TestClient(app)
    assert c.get("/api/health").json()["accounts"] is None and c.get("/api/companies").status_code == 200
    assert c.post("/api/session", json={"token": token()}).status_code == 404


def test_landing_page_agrees_with_the_model():
    c = TestClient(app)
    d, w = c.get("/api/landing").json(), c.get("/api/companies/asian_paints").json()
    s, f = d["story"], d["story"]["field"]
    assert s["value"] == w["result"]["value"] and s["price"] == w["result"]["price"]
    assert sum(s["flows"]["pv"]) + s["terminal"] == pytest.approx(s["enterprise"], abs=2)
    assert s["explicit"] + s["fade"] + s["terminal"] == pytest.approx(s["enterprise"], abs=0.2)
    assert f["values"][f["capital"].index(0)][f["growth"].index(0)] == pytest.approx(s["value"], abs=0.06)
    r, k = f["capital"].index(-0.025), f["growth"].index(0.05)
    same = c.post("/api/companies/asian_paints/case", json={"levers": {"growth_delta": 0.05, "wacc_delta": -0.025}}).json()
    assert f["values"][r][k] == pytest.approx(same["result"]["value"], abs=0.06)
    assert '"rating"' not in json.dumps(d)
    doc = open(os.path.join(ROOT, "docs", "EXTRACTION_VALIDATION.md"), encoding="utf-8").read()
    assert f"{d['reader']['matched']:,} of {d['reader']['total']:,}" in doc

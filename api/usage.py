"""Usage counts with no accounts and no personal data: company pages opened, companies picked from search, files downloaded.

Each is one row in Supabase (table compthesis_events), written only through the compthesis_count() function, which takes
nothing but the kind and the company id. The publishable key is meant to be public; the table itself is closed to it.
Counting never slows or breaks a page: a failure is ignored.
"""
import json
import os
import re
import urllib.request
from typing import Optional

URL = os.environ.get("COUNT_URL", "").rstrip("/")
KEY = os.environ.get("COUNT_KEY", "")
KINDS = ("open", "download", "search")
CID = re.compile(r"[a-z0-9&._-]{1,40}")
BOT = re.compile(r"bot|crawl|spider|slurp|headless|preview|python-requests|curl|wget|playwright|lighthouse", re.I)


def human(agent: Optional[str]) -> bool:
    """True unless the browser says it is a crawler, a link preview or a script."""
    return bool(agent) and not BOT.search(agent)


def _rpc(name: str, body: dict, timeout: float):
    q = urllib.request.Request(f"{URL}/rest/v1/rpc/{name}", data=json.dumps(body).encode(), method="POST",
                               headers={"apikey": KEY, "Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
    return urllib.request.urlopen(q, timeout=timeout).read()


def count(kind: str, company: str, detail: Optional[str] = None) -> bool:
    company = (company or "").lower()
    if not URL or not KEY or kind not in KINDS or not CID.fullmatch(company) or os.environ.get("COUNT_OFF"):
        return False
    try:
        _rpc("compthesis_count", {"p_kind": kind, "p_company": company, "p_detail": (detail or "")[:40] or None}, 1.5)
        return True
    except Exception:                                   # noqa: BLE001 - a count is never worth an error
        return False


def counts(days: int = 30) -> dict:
    try:
        return json.loads(_rpc("compthesis_counts", {"p_days": max(1, min(int(days), 3650))}, 5))
    except Exception as e:                              # noqa: BLE001
        return {"error": f"counts not reachable: {type(e).__name__}"}

"""Accounts, handled by Supabase Auth.

Passwords go from the browser straight to Supabase and never reach this server. The browser then hands over its access
token once, the server asks Supabase whether it is genuine, and keeps it in an HttpOnly cookie, so that every request,
downloads included, carries it. Without SUPABASE_URL and SUPABASE_KEY there are no accounts and the app is open, which
is how a copy on your own computer runs.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import threading
import time
import urllib.error
import urllib.request
from typing import Dict, Optional, Tuple

from fastapi import HTTPException, Request, Response

URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
KEY = os.environ.get("SUPABASE_KEY", "")          # the publishable key, never the service key
COOKIE = "ct_session"
RECHECK = 300                                     # seconds before a token is checked with Supabase again
_seen: Dict[str, Tuple[float, Dict]] = {}
_lock = threading.Lock()


def enabled() -> bool:
    return bool(URL and KEY)


def public_config() -> Optional[Dict]:
    return {"url": URL, "key": KEY} if enabled() else None


def _claims(token: str) -> Dict:
    """What the token says about itself. Not proof of anything: only used to drop bad ones before asking Supabase."""
    try:
        part = token.split(".")[1]
        c = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
        return c if isinstance(c, dict) else {}
    except (IndexError, ValueError):
        return {}


def _ask_supabase(token: str) -> Optional[Dict]:
    req = urllib.request.Request(f"{URL}/auth/v1/user", headers={"Authorization": f"Bearer {token}", "apikey": KEY})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code in (400, 401, 403, 404):
            return None
        raise HTTPException(503, "The sign-in service did not answer. Try again in a minute")
    except (urllib.error.URLError, TimeoutError, ValueError):
        raise HTTPException(503, "The sign-in service did not answer. Try again in a minute")


def verify(token: Optional[str]) -> Optional[Dict]:
    """The signed-in person, or None. Answers are remembered for a few minutes, never past the token's own expiry."""
    if not token or len(token) > 8192 or token.count(".") != 2:
        return None
    now, c = time.time(), _claims(token)
    exp = c.get("exp") if isinstance(c.get("exp"), (int, float)) else 0
    if exp <= now or c.get("iss") != f"{URL}/auth/v1":
        return None
    k = hashlib.sha256(token.encode()).hexdigest()
    with _lock:
        hit = _seen.get(k)
    if hit and hit[0] > now:
        return hit[1]
    u = _ask_supabase(token)
    if not u or not u.get("id"):
        return None
    who = {"id": u["id"], "email": u.get("email"), "name": (u.get("user_metadata") or {}).get("full_name"), "exp": exp}
    with _lock:
        for old in [x for x, (t, _) in _seen.items() if t <= now]:
            del _seen[old]
        _seen[k] = (min(now + RECHECK, exp), who)
    return who


def signed_in(request: Request) -> Optional[Dict]:
    """Route guard: passes everyone when there are no accounts, otherwise only people who are signed in."""
    if not enabled():
        return None
    who = verify(request.cookies.get(COOKIE))
    if not who:
        raise HTTPException(401, "Sign in to continue")
    return who


def start(token: str, request: Request, response: Response) -> Dict:
    who = verify(token)
    if not who:
        raise HTTPException(401, "That sign-in is not valid any more. Sign in again")
    response.set_cookie(COOKIE, token, max_age=max(1, int(who["exp"] - time.time())), httponly=True, samesite="lax",
                        secure=request.url.scheme == "https", path="/api")
    return {"email": who["email"], "name": who["name"]}


def end(token: Optional[str], response: Response) -> None:
    if token:
        with _lock:
            _seen.pop(hashlib.sha256(token.encode()).hexdigest(), None)
    response.delete_cookie(COOKIE, path="/api")

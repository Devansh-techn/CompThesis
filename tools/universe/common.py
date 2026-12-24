"""Where the work happens, which day it is for, and one polite way to ask the exchange for a file.

Everything comes from the NSE's public file archive and its two public result lists: no sign-in, no cookies, no page
scraping, never more than about five requests a second. If an address refuses, it is left alone.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import threading
import time
import urllib.error
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WORK = os.environ.get("COMPTHESIS_WORK", os.path.join(REPO, "work", "universe"))        # downloads: about 200 MB, not kept in git
OUT = os.path.join(REPO, "data", "universe")
DAY = dt.date.fromisoformat(os.environ.get("COMPTHESIS_DAY", "2026-12-23"))              # the last trading day to use
FILES, LISTS = "https://nsearchives.nseindia.com", "https://www.nseindia.in/api"
_lock, _next, GAP = threading.Lock(), [0.0], 0.2


def at(*parts: str) -> str:
    p = os.path.join(WORK, *parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def safe(symbol: str) -> str:
    return symbol.replace("&", "_and_")


def get(url: str, tries: int = 4, timeout: int = 60):
    """The file's bytes, or None when the exchange says there is no such file."""
    err = None
    for k in range(tries):
        with _lock:
            wait = _next[0] - time.time()
            if wait > 0:
                time.sleep(wait)
            _next[0] = time.time() + GAP
        try:
            q = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) CompThesis research", "Accept": "*/*"})
            return urllib.request.urlopen(q, timeout=timeout).read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            err = e
            if e.code in (403, 429):
                time.sleep(20 * (k + 1))
        except OSError as e:
            err = e
        time.sleep(1.5 * (k + 1))
    raise err


def get_json(url: str):
    return json.loads(get(url))

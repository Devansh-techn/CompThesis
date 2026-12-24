"""Which market a payload is for. Indian companies read in rupees and crore with Indian digit grouping; US companies in
dollars and millions with western grouping. The figures themselves never change: only the words around them do.

The market is set for the length of one request (`with market("US"):`), so the same writers serve both.
"""
import contextlib
import contextvars
import re
from typing import Any

_cc = contextvars.ContextVar("cc", default="IN")


@contextlib.contextmanager
def market(cc: str):
    t = _cc.set(cc or "IN")
    try:
        yield
    finally:
        _cc.reset(t)


def us() -> bool:
    return _cc.get() == "US"


def sym() -> str:
    return "$" if us() else "₹"


def unit() -> str:
    return "million" if us() else "crore"


def code() -> str:
    return "USD" if us() else "INR"


_WORDS = [(r"₹\s?crore", "$ million"), (r"crore shares", "million shares"), (r"\bcrore\b", "million"), ("₹", "$"), ("paise", "cents")]


def words(s: str) -> str:
    """Turn rupee wording in a finished string into dollar wording. Only for US payloads."""
    for a, b in _WORDS:
        s = re.sub(a, b, s)
    return s


def localise(x: Any) -> Any:
    if not us():
        return x
    if isinstance(x, str):
        return words(x)
    if isinstance(x, list):
        return [localise(v) for v in x]
    if isinstance(x, dict):
        return {k: localise(v) for k, v in x.items()}
    return x

"""One results filing -> its facts, by period.

Filings before FY2023 give wrong or no dates for their periods, so the form's own period names are used (OneD the
quarter, FourD the year so far, OneI the balance sheet date), and the dates the company typed in decide whether FourD
really is a full year."""
import html
import re
from datetime import date

FACT = re.compile(r'<in-[a-z-]+(?:-fin)?:([A-Za-z0-9]+)\s[^>]*?contextRef="([A-Za-z0-9_]+)"[^>]*?(?:/>|>([^<]*)<)')


def parse(body):
    x, out = body.decode("utf-8", "ignore") if isinstance(body, bytes) else body, {}
    for tag, period, value in FACT.findall(x):
        out.setdefault(period, {}).setdefault(tag, value.strip())
    return out


def _date(c, k):
    try:
        return date.fromisoformat((c or {}).get(k, "")[:10])
    except ValueError:
        return None


def year(c):
    """(facts of the year so far, balance sheet facts, facts of the quarter, days covered)"""
    best, days = None, 0
    for k in ("FourD", "OneD"):
        a, z = _date(c.get(k), "DateOfStartOfReportingPeriod"), _date(c.get(k), "DateOfEndOfReportingPeriod")
        if a and z and days < (z - a).days + 1 < 401:
            best, days = k, (z - a).days + 1
    if best is None:
        best = "FourD" if "FourD" in c else "OneD"
        days = 365 if best == "FourD" else 0
    return c.get(best, {}), c.get("OneI", {}), c.get("OneD", {}), days


def segments(c):
    """[[name, sales in ₹ crore]] for the year, as the company names its businesses."""
    out = []
    for k, v in c.items():
        if re.fullmatch(r"FourReportable\d+D", k) and v.get("SegmentRevenue") and v.get("DescriptionOfReportableSegment"):
            try:
                sales = float(v["SegmentRevenue"]) / 1e7
            except ValueError:
                continue
            name = re.sub(r"\s+", " ", html.unescape(html.unescape(v["DescriptionOfReportableSegment"]))).strip(" .-:")
            if sales > 0 and name and not re.match(r"(?i)(sub ?-?total|total|less|inter|unalloc)", name):
                out.append([name[:70], round(sales, 2)])
    return out

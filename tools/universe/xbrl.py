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


def duty(c, period: str) -> float:
    """Excise duty inside the year's other expenses, in ₹ crore. Screener and the companies' own results show sales net of it."""
    lead = "Four" if period == "FourD" else "One"
    out = 0.0
    for k, v in c.items():
        if re.fullmatch(lead + r"Expenses\d+D", k) and re.search(r"(?i)excise", v.get("DescriptionOfOtherExpenses") or ""):
            try:
                out += float(v.get("OtherExpenses") or 0) / 1e7
            except ValueError:
                pass
    return round(out, 2)


def net_of_duty(P: dict, d: float) -> None:
    """Take excise duty out of sales and out of costs alike, so profit is unchanged and margins read as reported."""
    if d <= 0 or not P.get("RevenueFromOperations") or d >= P["RevenueFromOperations"] * 0.6:
        return
    P["ExciseDuty"] = d
    for t in ("RevenueFromOperations", "Income", "OtherExpenses", "Expenses"):
        if P.get(t) is not None:
            P[t] = round(P[t] - d, 2)

"""A summary in PDF for any company modelled by rule, written on request.

It holds what the company's first page holds: the company in one minute, where each ₹100 went, the health checks,
the valuation and its working, what the price needs, and every source. Pure Python, so it runs on the website's server.
"""
from __future__ import annotations

import datetime as dt
import os
from typing import Dict, List, Optional

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from . import money

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
TEAL, INK2, CORAL, LINE, PALE = (35, 78, 75), (76, 104, 101), (231, 85, 47), (196, 208, 204), (157, 182, 177)
DISCLAIMER = ("Built by rule from the company's filings with the NSE. Nobody has reviewed it, so it carries no rating. "
              "For education only, not investment advice. The author is not a SEBI-registered adviser or research analyst.")


def _inr(x: Optional[float], d: int = 0) -> str:
    if x is None:
        return "–"
    s = f"{abs(x):,.{d}f}"
    if money.us():
        return ("−" if x < 0 else "") + s
    whole, _, dec = s.partition(".")
    digits = whole.replace(",", "")
    if len(digits) > 3:                      # Indian grouping: 1,23,45,678
        head, tail = digits[:-3], digits[-3:]
        head = ",".join([head[max(0, i - 2):i] for i in range(len(head), 0, -2)][::-1])
        whole = f"{head},{tail}"
    return ("−" if x < 0 else "") + whole + (f".{dec}" if dec else "")


def _fmt(v: Optional[float], f: str) -> str:
    if v is None:
        return "–"
    if f.startswith("p"):
        return f"{v * 100:.{int(f[1:] or 1)}f}%"
    if f.startswith("x"):
        return f"{v:.{int(f[1:] or 1)}f}×"
    if f.startswith("r"):
        return "₹" + _inr(v, int(f[1:] or 2))
    return _inr(v, int(f[1:] or 0) if f[1:].isdigit() else 0)


class _Doc(FPDF):
    def __init__(self, name: str):
        super().__init__(format="A4")
        self.name = name
        self.add_font("sans", "", os.path.join(HERE, "SourceSans3-Regular.ttf"))
        self.add_font("sans", "B", os.path.join(HERE, "SourceSans3-SemiBold.ttf"))
        self.add_font("serif", "", os.path.join(HERE, "TiroDevanagariHindi-Latin.ttf"))
        self.set_fallback_fonts(["sans"])
        self.set_margins(16, 16, 16)
        self.set_auto_page_break(True, 18)
        self.set_text_color(*TEAL)

    def footer(self):
        self.set_y(-12)
        self.set_font("sans", "", 7)
        self.set_text_color(*INK2)
        self.cell(0, 4, f"CompThesis · {self.name} · comp-thesis.vercel.app", new_x=XPos.LEFT)
        self.cell(0, 4, f"Page {self.page_no()} of {{nb}}", align="R")
        self.set_text_color(*TEAL)

    def cell(self, *a, **k):
        if money.us():
            a = tuple(_us(x) if isinstance(x, str) else x for x in a)
            if isinstance(k.get("text"), str):
                k["text"] = _us(k["text"])
        return super().cell(*a, **k)

    def multi_cell(self, *a, **k):
        if money.us():
            a = tuple(_us(x) if isinstance(x, str) else x for x in a)
            if isinstance(k.get("text"), str):
                k["text"] = _us(k["text"])
        return super().multi_cell(*a, **k)

    def head(self, text: str, size: int = 15):
        if self.get_y() > self.h - 50:
            self.add_page()
        self.ln(3)
        self.set_draw_color(*TEAL)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(2)
        self.set_font("serif", "", size)
        self.cell(0, 8, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def para(self, text: str, size: float = 9.5, color=TEAL):
        self.set_font("sans", "", size)
        self.set_text_color(*color)
        self.multi_cell(0, size * 0.5, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_text_color(*TEAL)

    def table(self, head: List[str], rows: List[List[str]], widths: List[float], bold_last: bool = False):
        self.set_font("sans", "B", 8.5)
        self.set_draw_color(*LINE)
        for k, (t, w) in enumerate(zip(head, widths)):
            self.cell(w, 6, t, border="B", align="L" if k == 0 else "R")
        self.ln()
        for i, r in enumerate(rows):
            if self.get_y() > self.h - 24:
                self.add_page()
            self.set_font("sans", "B" if bold_last and i == len(rows) - 1 else "", 8.5)
            for k, (t, w) in enumerate(zip(r, widths)):
                self.cell(w, 5.5, t, border="B", align="L" if k == 0 else "R")
            self.ln()


def _us(t: str) -> str:
    for a, b in (("NSE: ", ""), ("filings with the NSE", "10-K reports to the SEC"), ("The author is not a SEBI-registered adviser or research analyst.", "The author is not a registered investment adviser.")):
        t = t.replace(a, b)
    return money.words(t)


def build(w: Dict, path: str) -> str:
    with money.market(w.get("country") or "IN"):
        return _build(w, path)


def _build(w: Dict, path: str) -> str:
    g, r = w.get("glance"), w["result"]
    pdf = _Doc(w["name"])
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.set_font("sans", "B", 9)
    pdf.set_text_color(*INK2)
    pdf.cell(0, 5, f"CompThesis  ·  NSE: {w['ticker']}  ·  {w.get('method') or 'Filings only'}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_text_color(*TEAL)
    pdf.set_font("serif", "", 26)
    pdf.multi_cell(0, 11, w["name"], new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(2)
    day = dt.date.fromisoformat(w["price_date"]).strftime("%d %b %Y") if w.get("price_date") else ""
    pdf.set_font("sans", "B", 18)
    if r.get("value") is not None:
        pdf.cell(60, 9, "₹" + _inr(r["value"], 2))
        pdf.set_font("sans", "", 10)
        pdf.cell(0, 9, f"value of one share, against a price of ₹{_inr(r['price'], 2)} on {day}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    else:
        pdf.cell(0, 9, f"Price ₹{_inr(r.get('price'), 2)} on {day}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        if w.get("reason"):
            pdf.para(w["reason"])
    pdf.para(DISCLAIMER, 8, INK2)

    if g and g.get("minute"):
        pdf.head("In one minute")
        for m in g["minute"]:
            pdf.set_font("sans", "B", 9.5)
            pdf.cell(0, 5.5, m["title"], new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.para(m["line"] + (f" {m['why']}" if m.get("why") else ""), 8.5, INK2)
            ys = [f"FY{y % 100:02d}" for y in m["years"]]
            row = [_fmt(v, m["f"]) for v in m["vals"]]
            rows = [["₹ crore" if not m["f"].startswith("p") else ""] + row]
            if m.get("other"):
                rows = [[m["names"][0]] + row, [m["names"][1]] + [_fmt(v, m["f"]) for v in m["other"]]]
            pdf.table([""] + ys, rows, [48] + [(178 - 48) / len(ys)] * len(ys))
            pdf.ln(1.5)

    if g and g.get("hundred"):
        h = g["hundred"]
        pdf.head(f"Where each ₹100 went, FY{h['year'] % 100:02d}")
        then = h.get("first")
        rows = [[p["label"], f"{p['now']:.1f}", "" if p.get("then") is None else f"{p['then']:.1f}"] for p in h["parts"]]
        rows.append(["Left as profit", f"{h['profit']:.1f}", "" if h.get("profit_then") is None else f"{h['profit_then']:.1f}"])
        pdf.table(["Of every ₹100 it took in", f"FY{h['year'] % 100:02d}", f"FY{then % 100:02d}" if then else ""], rows, [110, 34, 34], True)

    if g and g.get("health"):
        pdf.head("Is it in good shape?")
        pdf.para("Each question has one fixed rule. The answers are not added into a score.", 8.5, INK2)
        for q in g["health"]:
            pdf.set_font("sans", "B", 9)
            pdf.set_text_color(*(TEAL if q["ok"] else CORAL))
            pdf.cell(12, 5.5, "Yes" if q["ok"] else "No")
            pdf.set_text_color(*TEAL)
            pdf.cell(0, 5.5, q["q"], new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.set_x(pdf.l_margin + 12)
            pdf.para(f"{q['a']}. Rule: {q['rule']}", 8, INK2)

    if w.get("bridge") and r.get("value") is not None:
        firm = w["engine"] == "fcff"
        pdf.head("The DCF" if firm else "The valuation")
        pdf.para("Each year's free cash is brought back to today's money at the return investors ask for." if firm else
                 "Net worth today, plus the profit it will earn beyond what shareholders ask for.", 8.5, INK2)
        pdf.table(["₹ crore", ""], [[x["label"], _inr(x["v"])] for x in w["bridge"]], [130, 48])
        pdf.ln(2)
        pdf.table(["To one share", ""], [[x["label"], _fmt(x["v"], x.get("f") or "r2")] for x in w.get("fixed", [])] + [["Value of one share", "₹" + _inr(r["value"], 2)]], [130, 48], True)
        pdf.ln(2)
        pdf.table(["Cost of capital", ""], [[x["label"], _fmt(x["v"], x["f"])] for x in w["coc"]], [130, 48])
        if firm:
            rows = []
            for grp in w["drivers"]:
                for x in grp["rows"][:4]:
                    if x.get("vals") and x["f"].startswith("p"):
                        rows.append([x["label"]] + [_fmt(v, x["f"]) for v in x["vals"]])
            ys = [f"FY{y % 100:02d}" for y in w["years"][w["n_hist"]:]]
            pdf.ln(2)
            pdf.table(["Assumptions"] + ys, rows[:9], [68] + [110 / len(ys)] * len(ys))

    if w.get("needs"):
        pdf.head("What the price needs")
        pdf.para("The model run backwards: one assumption is changed until the value equals the price.", 8.5, INK2)
        pdf.table(["", "Needs", "Against"], [[x["what"][0].upper() + x["what"][1:], _fmt(x["v"], x["f"]), x["against"]] for x in w["needs"]], [80, 22, 76])

    if w.get("sale"):
        s = w["sale"]
        pdf.head("If someone buys the business later")
        own = f"Our model amounts to a sale at {s['own']:.0f} times its FY{s['year'] % 100:02d} profit."
        need = f" Today's price needs {s['need']:.0f} times." if s.get("need") else ""
        pdf.para(own + need + f" A share is worth ₹{_inr(s['held'], 2)} plus ₹{_inr(s['each'], 2)} for every time its profit that the buyer pays.")

    notes = (w.get("caveats") or []) + (w.get("limits") or [])
    if notes:
        pdf.head("Before you rely on it")
        for x in notes:
            pdf.para("–  " + x, 8.5)
    src = (w.get("reported") or [{}])[0].get("sources") or []
    if src:
        pdf.head("Sources")
        for x in src:
            pdf.set_font("sans", "", 7.5)
            pdf.multi_cell(0, 4, f"FY{x['year'] % 100:02d}: {x['text']}" + (f"  {x['url']}" if x.get("url") else ""), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.output(path)
    return path

"""The workbook for a bank, lender or insurer modelled by rule: residual income, every cell a live formula.

Inputs are blue; everything else is worked out in the sheet, so changing an input moves the value. The
same sums run in `equity.run`, and a test recalculates this file and checks the two agree.
"""
from __future__ import annotations

from typing import Dict, List

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L

from .equity import FADE, N, EquityInputs

TEAL, BLUE, GREY = "234E4B", "1F4E9A", "5B6B69"
MONEY, PCT, MULT, RS = '#,##0;[Red]-#,##0', '0.00%', '0.00"x"', '"₹"#,##0.00'
HEAD = Font(name="Calibri", bold=True, color="FFFFFF")
FILL = PatternFill("solid", fgColor=TEAL)
LINE = Border(top=Side(style="thin", color=TEAL))


def _put(ws, ref, v, fmt=None, bold=False, blue=False, note=None):
    c = ws[ref]
    c.value = v
    if fmt:
        c.number_format = fmt
    c.font = Font(name="Calibri", bold=bold, color=BLUE if blue else "000000")
    return c


def export_equity_workbook(path: str, name: str, ticker: str, kind: str, years: List[int], hist: Dict[str, List[float]], drivers: Dict[str, List[float]],
                           vi: EquityInputs, notes: Dict[str, str], value: float) -> str:
    wb = Workbook()
    a = wb.active
    a.title = "Read me"
    a["A1"] = f"{name} ({ticker}): residual income valuation, built by rule"
    a["A1"].font = Font(name="Calibri", bold=True, size=14, color=TEAL)
    lines = ["A lender is valued on what it already owns (net worth) plus the profit it will earn beyond what shareholders ask for (residual income).",
             "Five forecast years, ten years in which the return and growth fade to their long-run levels, then a value for everything after.",
             "Blue cells are inputs. Change one and the whole sheet works itself out again.",
             "Figures in ₹ crore unless marked. Source: the company's filings with the NSE.",
             "Built by rule from the filings. Nobody has reviewed it, so it carries no rating. For education, not investment advice.",
             f"Value per share on the site when this file was made: ₹{value:,.2f}."]
    for k, t in enumerate(lines):
        a.cell(row=3 + k, column=1, value=t)
    a.column_dimensions["A"].width = 130

    ws = wb.create_sheet("Valuation")
    ws.column_dimensions["A"].width = 44
    for c in range(2, 3 + N + FADE):
        ws.column_dimensions[L(c)].width = 12
    _put(ws, "A1", f"{name}: residual income", bold=True)
    rows = [("Riskless rate", vi.risk_free_rate, PCT, "risk_free_rate"), ("Beta", vi.beta, "0.00", "beta"), ("Equity risk premium", vi.equity_risk_premium, PCT, "equity_risk_premium"),
            ("Growth for ever", vi.terminal_growth, PCT, "terminal_growth"), ("Return on equity, long run", vi.long_run_roe, PCT, "long_run_roe"),
            ("Net worth at the last year end", hist["equity"][-1], MONEY, None), ("Shares, crore", vi.shares, "#,##0.00", None),
            ("Years from the balance sheet to the price date", vi.roll_forward_years, "0.00", None), ("Dividends paid since, per share", vi.dividends_since_valuation_date, RS, None),
            ("Share price", vi.price, RS, None)]
    for k, (lab, v, f, key) in enumerate(rows):
        r = 3 + k
        _put(ws, f"A{r}", lab)
        _put(ws, f"B{r}", v, f, blue=True)
        if key and notes.get(key):
            ws[f"D{r}"] = notes[key]
            ws[f"D{r}"].font = Font(name="Calibri", italic=True, color=GREY)
    _put(ws, "A14", "Cost of equity", bold=True)
    _put(ws, "B14", "=B3+B4*B5", PCT, bold=True)
    # forecast block
    _put(ws, "A16", "Year", bold=True)
    cols = [L(3 + t) for t in range(N + FADE)]
    for t, c in enumerate(cols):
        ws[f"{c}16"] = f"FY{(years[-1] + 1 + t) % 100:02d}" + (" fade" if t >= N else "")
        ws[f"{c}16"].font, ws[f"{c}16"].fill, ws[f"{c}16"].alignment = HEAD, FILL, Alignment(horizontal="center")
    labs = ["Net worth, start of year", "Return on opening net worth", "Dividend payout", "Profit", "Dividends", "Net worth, end of year", "Growth in net worth",
            "Residual income: profit less cost of equity × net worth", "Discount factor", "Worth today"]
    for k, lab in enumerate(labs):
        _put(ws, f"A{17 + k}", lab)
    for t, c in enumerate(cols):
        p = cols[t - 1] if t else None
        _put(ws, f"{c}17", "=B8" if t == 0 else (f"={p}22" if t <= N else f"={p}17*(1+{p}23)"), MONEY)
        if t < N:
            _put(ws, f"{c}18", drivers["roe"][t], PCT, blue=True)
            _put(ws, f"{c}19", drivers["payout"][t], PCT, blue=True)
            _put(ws, f"{c}20", f"={c}18*{c}17", MONEY)
            _put(ws, f"{c}21", f"=MAX({c}20,0)*{c}19", MONEY)
            _put(ws, f"{c}22", f"={c}17+{c}20-{c}21", MONEY)
            _put(ws, f"{c}23", f"=({c}20-{c}21)/{c}17", PCT)
        else:
            s, last = t - N + 1, cols[N - 1]
            _put(ws, f"{c}18", f"={last}18+($B$7-{last}18)*{s}/{FADE}", PCT)
            _put(ws, f"{c}20", f"={c}18*{c}17", MONEY)
            _put(ws, f"{c}23", f"={last}23+($B$6-{last}23)*{s}/{FADE}", PCT)
        _put(ws, f"{c}24", f"={c}20-$B$14*{c}17", MONEY)
        _put(ws, f"{c}25", f"=1/(1+$B$14)^{t + 1}", "0.0000")
        _put(ws, f"{c}26", f"={c}24*{c}25", MONEY)
    end, lastc = cols[-1], cols[-1]
    out = [("Net worth today", "=B8"), ("Residual income, five forecast years", f"=SUM({cols[0]}26:{cols[N - 1]}26)"), ("Fade years", f"=SUM({cols[N]}26:{end}26)"),
           ("Everything after", f"={lastc}17*(1+{lastc}23)*($B$7-$B$14)/($B$14-$B$6)*{lastc}25"),
           ("Equity value", "=SUM(B29:B32)"), ("Value a share, at the last year end", "=B33/B9"), ("Rolled forward to the price date", "=B34*(1+B14)^B10"),
           ("Value of one share", "=B35-B11"), ("Against the price", "=B36/B12-1"), ("Price to book this value implies", "=B36*B9/B8")]
    for k, (lab, f) in enumerate(out):
        r = 29 + k
        _put(ws, f"A{r}", lab, bold=lab in ("Equity value", "Value of one share"))
        _put(ws, f"B{r}", f, PCT if "Against" in lab else MULT if "book" in lab else RS if "share" in lab.lower() else MONEY, bold=lab in ("Equity value", "Value of one share"))
    ws["A33"].border = ws["B33"].border = ws["A36"].border = ws["B36"].border = LINE

    h = wb.create_sheet("History")
    h.column_dimensions["A"].width = 34
    _put(h, "A1", "As filed, ₹ crore", bold=True)
    for k, y in enumerate(years):
        h.cell(row=2, column=2 + k, value=f"FY{y % 100:02d}").font = Font(bold=True)
    for r, (key, lab) in enumerate([(k, v) for k, v in (("income", "Total income"), ("finance_cost", "Interest paid"), ("opex", "Running costs"), ("provisions", "Provisions"),
                                                          ("pat", "Profit to the owners"), ("equity", "Net worth"), ("loans", "Loans"), ("deposits", "Deposits"), ("borrowings", "Borrowings"),
                                                          ("premium", "Gross premium written"), ("earned", "Premium earned"), ("claims", "Claims"), ("total_assets", "Total assets")) if any(hist.get(k) or [])]):
        h.cell(row=3 + r, column=1, value=lab)
        for k, v in enumerate(hist[key]):
            h.cell(row=3 + r, column=2 + k, value=v).number_format = MONEY
    wb.save(path)
    return path

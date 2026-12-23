"""Formula-driven Excel workbook for the bank (residual-income) engine.

Blue cells are inputs (transcribed history, drivers, valuation inputs); everything else is a formula, so changing an
input recalculates the forecast, the valuation and the sensitivity grid. Recalculated in LibreOffice, the workbook
matches compthesis.bank to the rupee (tests/test_bank_excel.py).
"""
from __future__ import annotations

from typing import Dict, List

from openpyxl import Workbook
from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter as L

from .bank import BankHistory, BankValuationInputs, value_bank
from .excel import BLACK, BLUE, BOLD, FC_FILL, HDR_FILL, HDR_FONT, MONEY, PBX, PCT, SEC_FILL, TITLE, TOP

PCT2 = "0.00%"
FIRST = 3   # first year column (C)

BS_LABELS = [("capital", "Share capital"), ("esop_outstanding", "Employees' stock options outstanding"),
             ("reserves", "Reserves and surplus"), ("deposits", "Deposits"), ("borrowings", "Borrowings"),
             ("other_liabilities", "Other liabilities and provisions"), ("total", "Total liabilities (reported)"),
             ("cash_rbi", "Cash and balances with RBI"), ("bank_balances", "Balances with banks, money at call"),
             ("investments", "Investments"), ("advances", "Advances"), ("fixed_assets", "Fixed assets"),
             ("other_assets", "Other assets")]
PL_LABELS = [("interest_earned", "Interest earned"), ("other_income", "Other income"), ("interest_expended", "Interest expended"),
             ("operating_expenses", "Operating expenses"), ("provisions_and_contingencies", "Provisions and contingencies (incl. tax)"),
             ("net_profit", "Net profit (reported)")]
NOTE_LABELS = [("tax_current", "Current tax"), ("tax_deferred", "Deferred tax"), ("floating_provision", "Floating provisions"),
               ("ofs_gain_hdbfs", "Gain on sale of HDB Financial shares (IPO)"), ("other_one_off_gains", "Other one-off gains"),
               ("dividends_from_subsidiaries", "Dividends from subsidiaries"),
               ("cost_of_investment_in_subsidiaries", "Cost of investment in subsidiaries")]
DRIVER_LABELS = [("advances_growth", "Advances growth", PCT), ("deposits_growth", "Deposits growth", PCT),
                 ("nim", "Net interest margin (on avg. interest-earning assets)", PCT2),
                 ("other_income_to_assets", "Core other income / avg. total assets", PCT2),
                 ("cost_to_income", "Cost-to-income (core)", PCT), ("credit_cost", "Credit cost (on avg. advances)", PCT2),
                 ("tax_rate", "Tax rate", PCT), ("payout", "Dividend payout", PCT)]


def _hdr(ws, row, labels, first_col=1):
    for j, t in enumerate(labels):
        c = ws.cell(row, first_col + j, t)
        c.fill, c.font = HDR_FILL, HDR_FONT
        c.alignment = Alignment(horizontal="center" if j else "left")


def _sec(ws, row, text, ncols):
    for j in range(1, ncols + 1):
        ws.cell(row, j).fill = SEC_FILL
    ws.cell(row, 1, text).font = BOLD


def export_bank_workbook(path: str, raw: Dict, hist: BankHistory, drivers: Dict[str, List[float]],
                         vi: BankValuationInputs) -> Dict[str, str]:
    """Write the workbook; returns key cell addresses (used by the reconciliation test)."""
    res = value_bank(hist, drivers, vi)
    hy, nH = hist.years, len(hist.years)
    nF = len(drivers["advances_growth"])
    fy = list(range(hy[-1] + 1, hy[-1] + 1 + nF))
    years = hy + fy
    col = {y: L(FIRST + i) for i, y in enumerate(years)}
    lastH, firstF = col[hy[-1]], col[fy[0]]
    wb = Workbook()
    cells: Dict[str, str] = {}

    # ---------------------------------------------------------------- Cover
    cv = wb.active
    cv.title = "Cover"
    cv["A1"], cv["A1"].font = f"{raw['company']['name']} ({raw['company']['ticker']}): bank valuation (residual income)", TITLE
    lines = ["CompThesis bank engine. Standalone statements, INR crore, fiscal years ending 31 March.",
             "Blue = input (transcribed from filings, or an assumption with its basis). Black = formula.",
             "Sheets: Reported (filings) -> Model (history and forecast) -> Valuation (residual income, sum of the parts) -> Sens -> Peers (if supplied) -> Checks.",
             "Value = book value (ex subsidiaries at cost) + PV of residual income + PV of terminal premium from the justified P/B, "
             "rolled forward to the price date, plus listed subsidiaries at market value less a holding-company discount.",
             raw["company"].get("source_notes", ""),
             "Educational use only; not investment advice. The author is not a SEBI-registered adviser or research analyst."]
    for i, t in enumerate(lines):
        cv.cell(3 + i, 1, t)
    cv["A11"], cv["B11"] = "Value per share (Valuation sheet)", "=Valuation!C40"
    cv["A12"], cv["B12"] = "Rating", "=Valuation!C43"
    cv["A13"], cv["B13"] = "Model checks", "=Checks!C3"
    cv["B11"].number_format = '"₹"#,##0'
    cv.column_dimensions["A"].width = 120

    # ---------------------------------------------------------------- Reported
    rp = wb.create_sheet("Reported")
    rp["A1"], rp["A1"].font = "Reported figures (standalone, ₹ crore), transcribed from the annual reports", TITLE
    _hdr(rp, 3, ["Line item", ""] + [f"FY{y % 100}A" for y in hy])
    r = 4
    rrow: Dict[str, int] = {}
    for title, labels, src in (("Balance sheet", BS_LABELS, hist.bs), ("Profit and loss", PL_LABELS, hist.pl),
                               ("Notes", NOTE_LABELS, hist.notes)):
        _sec(rp, r, title, 2 + nH)
        r += 1
        for key, lab in labels:
            rp.cell(r, 1, lab)
            for i in range(nH):
                v = src.get(key, [None] * nH)[i]
                c = rp.cell(r, FIRST + i, 0.0 if v is None else v)
                c.font, c.number_format = BLUE, MONEY
            rrow[key] = r
            r += 1
        r += 1
    rp.cell(r, 1, "Sources:").font = BOLD
    for i, y in enumerate(hy):
        rp.cell(r + 1 + i, 1, f"FY{y % 100}: " + str(raw.get("_sources", {}).get(str(y), "see reported.json")))
    rp.column_dimensions["A"].width = 52
    R = lambda key, y: f"Reported!{col[y]}{rrow[key]}"

    # ---------------------------------------------------------------- Assumptions
    asn = wb.create_sheet("Assumptions")
    asn["A1"], asn["A1"].font = "Assumptions (blue = input; basis in column I)", TITLE
    _hdr(asn, 3, ["Driver", ""] + [f"FY{y % 100}E" for y in fy] + ["", "Basis"])
    arow: Dict[str, int] = {}
    notes = raw.get("assumption_notes", {})
    for k, (key, lab, fmt) in enumerate(DRIVER_LABELS):
        rr = 4 + k
        asn.cell(rr, 1, lab)
        for t in range(nF):
            c = asn.cell(rr, FIRST + t, drivers[key][t])
            c.font, c.number_format = BLUE, fmt
        asn.cell(rr, FIRST + nF + 1, notes.get(key, "")).alignment = Alignment(wrap_text=False)
        arow[key] = rr
    D = lambda key, y: f"Assumptions!{L(FIRST + fy.index(y))}{arow[key]}"
    v0 = 4 + len(DRIVER_LABELS) + 2
    _sec(asn, v0, "Valuation inputs", 9)
    vrows = [("risk_free_rate", "Riskless rate (G-sec less default spread)", vi.risk_free_rate, PCT2),
             ("beta", "Beta", vi.beta, "0.00"), ("equity_risk_premium", "Equity risk premium", vi.equity_risk_premium, PCT2),
             ("terminal_growth", "Terminal growth", vi.terminal_growth, PCT), ("long_run_roe", "Long-run ROE", vi.long_run_roe, PCT),
             ("price", "Share price (₹)", vi.price, "#,##0.00"), ("shares", "Diluted shares (crore)", vi.shares, "#,##0.0"),
             ("roll_forward_years", "Years from valuation date to price date", vi.roll_forward_years, "0.0000"),
             ("dividends_since_valuation_date", "Dividend per share paid since valuation date (₹)", vi.dividends_since_valuation_date, "0.00"),
             ("holdco_discount", "Holding-company discount on listed subsidiaries", vi.holdco_discount, PCT)]
    V: Dict[str, str] = {}
    vnotes = raw.get("valuation_notes", {})
    for i, (key, lab, val, fmt) in enumerate(vrows):
        rr = v0 + 1 + i
        asn.cell(rr, 1, lab)
        c = asn.cell(rr, 3, val)
        c.font, c.number_format = BLUE, fmt
        asn.cell(rr, FIRST + nF + 1, vnotes.get(key, ""))
        V[key] = f"Assumptions!$C${rr}"
    ke_row = v0 + 1 + len(vrows)
    asn.cell(ke_row, 1, "Cost of equity (rf + beta x ERP)").font = BOLD
    asn.cell(ke_row, 3, f"={V['risk_free_rate']}+{V['beta']}*{V['equity_risk_premium']}").number_format = PCT2
    V["ke"] = f"Assumptions!$C${ke_row}"
    s0 = ke_row + 2
    _sec(asn, s0, "Subsidiaries (sum of the parts)", 9)
    _hdr(asn, s0 + 1, ["Company", "", "Stake", "Value (100%, ₹ cr)", "Listed (1/0)", "", "", "", "Basis"])
    srows = []
    for i, s in enumerate(vi.subsidiaries):
        rr = s0 + 2 + i
        asn.cell(rr, 1, s["name"])
        for c_, val, fmt in ((3, s["stake"], PCT), (4, s["value"], MONEY), (5, 1 if s.get("listed", True) else 0, "0")):
            c = asn.cell(rr, c_, val)
            c.font, c.number_format = BLUE, fmt
        asn.cell(rr, 9, s.get("basis", ""))
        srows.append(rr)
    asn.column_dimensions["A"].width = 50
    asn.column_dimensions[L(FIRST + nF + 1)].width = 120

    # ---------------------------------------------------------------- Model
    m = wb.create_sheet("Model")
    m["A1"], m["A1"].font = "Model: history (linked to Reported) and forecast (formulas)", TITLE
    _hdr(m, 3, ["₹ crore", ""] + [f"FY{y % 100}{'A' if y in hy else 'E'}" for y in years])
    layout = ["advances", "other_iea", "iea", "fixed_other", "total_assets", None,
              "deposits", "other_liabilities", "equity", "borrowings", "check_bs", None,
              "nii", "other_income", "total_income", "opex", "credit_provisions", "pbt", "tax", "pat", "dividends", None,
              "nim", "oi_ratio", "cost_to_income", "credit_cost", "roe", "roa", "cd_ratio", "equity_to_assets", "borrowings_to_assets"]
    labels = {"advances": "Advances", "other_iea": "Cash, bank balances and investments", "iea": "Interest-earning assets",
              "fixed_other": "Fixed and other assets", "total_assets": "Total assets", "deposits": "Deposits",
              "other_liabilities": "Other liabilities", "equity": "Equity (capital + ESOP + reserves)",
              "borrowings": "Borrowings (balancing item in the forecast)", "check_bs": "Check: assets - liabilities - equity",
              "nii": "Net interest income", "other_income": "Other income, core (ex one-offs and subsidiary dividends)",
              "total_income": "Total income (core)", "opex": "Operating expenses", "credit_provisions": "Credit provisions (incl. floating)",
              "pbt": "Profit before tax", "tax": "Tax", "pat": "Net profit", "dividends": "Dividends",
              "nim": "NIM (avg. interest-earning assets)", "oi_ratio": "Core other income / avg. assets",
              "cost_to_income": "Cost-to-income (core)", "credit_cost": "Credit cost (ex floating, avg. advances)", "roe": "ROE (avg. equity)",
              "roa": "ROA (avg. assets)", "cd_ratio": "Credit-deposit ratio", "equity_to_assets": "Equity / assets",
              "borrowings_to_assets": "Borrowings / assets"}
    mrow: Dict[str, int] = {}
    r = 4
    for k in layout:
        if k is None:
            r += 1
            continue
        mrow[k] = r
        m.cell(r, 1, labels[k]).font = BOLD if k in ("total_assets", "pat", "iea") else BLACK
        r += 1
    M = lambda key, y: f"{col[y]}{mrow[key]}"
    # assumptions held constant from the last actual year
    k0 = r + 1
    m.cell(k0, 1, "Held from the last actual year:").font = BOLD
    m.cell(k0 + 1, 1, "Other interest-earning assets / advances")
    m.cell(k0 + 1, 3, f"={M('other_iea', hy[-1])}/{M('advances', hy[-1])}").number_format = PCT
    m.cell(k0 + 2, 1, "Fixed and other assets / total assets")
    m.cell(k0 + 2, 3, f"={M('fixed_other', hy[-1])}/{M('total_assets', hy[-1])}").number_format = PCT
    m.cell(k0 + 3, 1, "Other liabilities / total assets")
    m.cell(k0 + 3, 3, f"={M('other_liabilities', hy[-1])}/{M('total_assets', hy[-1])}").number_format = PCT
    OIEA, FOS, OLS = f"$C${k0 + 1}", f"$C${k0 + 2}", f"$C${k0 + 3}"
    pct_rows = {"nim", "oi_ratio", "cost_to_income", "credit_cost", "roe", "roa", "cd_ratio", "equity_to_assets", "borrowings_to_assets"}
    for i, y in enumerate(years):
        c = col[y]
        prev = col[years[i - 1]] if i > 0 else None
        if y in hy:
            f = {
                "advances": f"={R('advances', y)}",
                "other_iea": f"={R('cash_rbi', y)}+{R('bank_balances', y)}+{R('investments', y)}",
                "fixed_other": f"={R('fixed_assets', y)}+{R('other_assets', y)}",
                "deposits": f"={R('deposits', y)}", "other_liabilities": f"={R('other_liabilities', y)}",
                "equity": f"={R('capital', y)}+{R('esop_outstanding', y)}+{R('reserves', y)}",
                "borrowings": f"={R('borrowings', y)}",
                "nii": f"={R('interest_earned', y)}-{R('interest_expended', y)}",
                "other_income": f"={R('other_income', y)}-{R('ofs_gain_hdbfs', y)}-{R('other_one_off_gains', y)}-{R('dividends_from_subsidiaries', y)}",
                "opex": f"={R('operating_expenses', y)}",
                "tax": f"={R('tax_current', y)}+{R('tax_deferred', y)}",
                "credit_provisions": f"={R('provisions_and_contingencies', y)}-{c}{0}",
                "pat": f"={R('net_profit', y)}", "pbt": f"={c}{mrow['pat']}+{c}{mrow['tax']}",
                "dividends": "",
            }
            f["credit_provisions"] = f"={R('provisions_and_contingencies', y)}-{c}{mrow['tax']}"
        else:
            f = {
                "advances": f"={prev}{mrow['advances']}*(1+{D('advances_growth', y)})",
                "other_iea": f"={c}{mrow['advances']}*{OIEA}",
                "fixed_other": f"={c}{mrow['total_assets']}-{c}{mrow['iea']}",
                "deposits": f"={prev}{mrow['deposits']}*(1+{D('deposits_growth', y)})",
                "other_liabilities": f"={OLS}*{c}{mrow['total_assets']}",
                "equity": f"={prev}{mrow['equity']}+{c}{mrow['pat']}-{c}{mrow['dividends']}",
                "borrowings": f"={c}{mrow['total_assets']}-{c}{mrow['deposits']}-{c}{mrow['other_liabilities']}-{c}{mrow['equity']}",
                "nii": f"={D('nim', y)}*({c}{mrow['iea']}+{prev}{mrow['iea']})/2",
                "other_income": f"={D('other_income_to_assets', y)}*({c}{mrow['total_assets']}+{prev}{mrow['total_assets']})/2",
                "opex": f"={D('cost_to_income', y)}*{c}{mrow['total_income']}",
                "credit_provisions": f"={D('credit_cost', y)}*({c}{mrow['advances']}+{prev}{mrow['advances']})/2",
                "pbt": f"={c}{mrow['total_income']}-{c}{mrow['opex']}-{c}{mrow['credit_provisions']}",
                "tax": f"={c}{mrow['pbt']}*{D('tax_rate', y)}",
                "pat": f"={c}{mrow['pbt']}-{c}{mrow['tax']}",
                "dividends": f"={c}{mrow['pat']}*{D('payout', y)}",
            }
        f["iea"] = f"={c}{mrow['advances']}+{c}{mrow['other_iea']}"
        f["total_assets"] = (f"={c}{mrow['iea']}+{c}{mrow['fixed_other']}" if y in hy else f"={c}{mrow['iea']}/(1-{FOS})")
        f["check_bs"] = (f"=ROUND({c}{mrow['total_assets']}-{c}{mrow['deposits']}-{c}{mrow['other_liabilities']}"
                         f"-{c}{mrow['equity']}-{c}{mrow['borrowings']},2)")
        f["total_income"] = f"={c}{mrow['nii']}+{c}{mrow['other_income']}"
        if prev:
            f["nim"] = f"={c}{mrow['nii']}/(({c}{mrow['iea']}+{prev}{mrow['iea']})/2)"
            f["oi_ratio"] = f"={c}{mrow['other_income']}/(({c}{mrow['total_assets']}+{prev}{mrow['total_assets']})/2)"
            fl = f"-{R('floating_provision', y)}" if y in hy else ""
            f["credit_cost"] = f"=({c}{mrow['credit_provisions']}{fl})/(({c}{mrow['advances']}+{prev}{mrow['advances']})/2)"
            f["roe"] = f"={c}{mrow['pat']}/(({c}{mrow['equity']}+{prev}{mrow['equity']})/2)"
            f["roa"] = f"={c}{mrow['pat']}/(({c}{mrow['total_assets']}+{prev}{mrow['total_assets']})/2)"
        f["cost_to_income"] = f"={c}{mrow['opex']}/{c}{mrow['total_income']}"
        f["cd_ratio"] = f"={c}{mrow['advances']}/{c}{mrow['deposits']}"
        f["equity_to_assets"] = f"={c}{mrow['equity']}/{c}{mrow['total_assets']}"
        f["borrowings_to_assets"] = f"={c}{mrow['borrowings']}/{c}{mrow['total_assets']}"
        for k, row in mrow.items():
            if f.get(k):
                cell = m.cell(row, FIRST + i, f[k])
                cell.number_format = PCT2 if k in pct_rows else MONEY
                if y in fy:
                    cell.fill = FC_FILL
    for k in ("total_assets", "pat"):
        for i in range(len(years)):
            m.cell(mrow[k], FIRST + i).border = TOP
    m.column_dimensions["A"].width = 50
    for i in range(len(years)):
        m.column_dimensions[L(FIRST + i)].width = 13

    # ---------------------------------------------------------------- Valuation
    va = wb.create_sheet("Valuation")
    va["A1"], va["A1"].font = "Valuation: residual income on standalone book value + sum of the parts", TITLE
    va["A3"], va["C3"] = "Cost of equity", f"={V['ke']}"
    va["A4"], va["C4"] = "Terminal growth", f"={V['terminal_growth']}"
    va["A5"], va["C5"] = "Long-run ROE", f"={V['long_run_roe']}"
    va["A6"], va["C6"] = "Book value, last actual (equity)", f"=Model!{M('equity', hy[-1])}"
    va["A7"], va["C7"] = "Less cost of investment in subsidiaries", f"=-{R('cost_of_investment_in_subsidiaries', hy[-1])}"
    va["A8"], va["C8"] = "Opening book value for residual income (BV0)", "=C6+C7"
    for a, fmt in (("C3", PCT2), ("C4", PCT), ("C5", PCT), ("C6", MONEY), ("C7", MONEY), ("C8", MONEY)):
        va[a].number_format = fmt
    va["A8"].font = BOLD
    _hdr(va, 10, ["Residual income", ""] + [f"FY{y % 100}E" for y in fy])
    rows_v = {"pat": 11, "div": 12, "bv_open": 13, "ri": 14, "t": 15, "pv": 16}
    va["A11"], va["A12"], va["A13"] = "Net profit", "Dividends", "Opening book value (ex subsidiaries)"
    va["A14"], va["A15"], va["A16"] = "Residual income = profit - Ke x opening book", "Period (years)", "PV of residual income"
    for t, y in enumerate(fy):
        c = L(FIRST + t)
        va[f"{c}11"] = f"=Model!{M('pat', y)}"
        va[f"{c}12"] = f"=Model!{M('dividends', y)}"
        va[f"{c}13"] = "=$C$8" if t == 0 else f"={L(FIRST + t - 1)}13+{L(FIRST + t - 1)}11-{L(FIRST + t - 1)}12"
        va[f"{c}14"] = f"={c}11-$C$3*{c}13"
        va[f"{c}15"] = t + 1
        va[f"{c}16"] = f"={c}14/(1+$C$3)^{c}15"
        for rr in (11, 12, 13, 14, 16):
            va[f"{c}{rr}"].number_format = MONEY
    lc = L(FIRST + nF - 1)
    span = f"{L(FIRST)}{{r}}:{lc}{{r}}"
    va["A18"], va["C18"] = "Sum of PV of residual income", f"=SUM({span.format(r=16)})"
    va["A19"], va["C19"] = "Closing book value, final year (BV_N)", f"={lc}13+{lc}11-{lc}12"
    va["A20"], va["C20"] = "Justified P/B = (ROE - g) / (Ke - g)", "=(C5-C4)/(C3-C4)"
    va["A21"], va["C21"] = "PV of terminal premium = BV_N x (P/B - 1) / (1+Ke)^N", f"=C19*(C20-1)/(1+C3)^{nF}"
    va["A22"], va["C22"] = "Standalone bank equity value (31 March)", "=C8+C18+C21"
    for a, fmt in (("C18", MONEY), ("C19", MONEY), ("C20", PBX), ("C21", MONEY), ("C22", MONEY)):
        va[a].number_format = fmt
    va["A22"].font = BOLD
    _hdr(va, 24, ["Subsidiaries", "", "Attributable", "Discount", "Value used"])
    for i, rr in enumerate(srows):
        vr = 25 + i
        va[f"A{vr}"] = f"=Assumptions!A{rr}"
        va[f"C{vr}"] = f"=Assumptions!D{rr}*Assumptions!C{rr}"
        va[f"D{vr}"] = f"={V['holdco_discount']}*Assumptions!E{rr}"
        va[f"E{vr}"] = f"=C{vr}*(1-D{vr})"
        va[f"C{vr}"].number_format, va[f"D{vr}"].number_format, va[f"E{vr}"].number_format = MONEY, PCT, MONEY
    sub_last = 25 + len(srows) - 1
    rS = 25 + len(srows) + 1   # = 32 with 6 subsidiaries
    va[f"A{rS}"], va[f"C{rS}"] = "Subsidiaries, total (at today's prices)", f"=SUM(E25:E{sub_last})"
    va[f"C{rS}"].number_format = MONEY
    # summary block at fixed rows 36-46 (needs at most 9 subsidiaries)
    va["A36"], va["C36"] = "Equity value (bank + subsidiaries)", f"=C22+C{rS}"
    va["A37"], va["C37"] = "Value per share at 31 March", f"=C36/{V['shares']}"
    va["A38"], va["C38"] = "Bank value per share rolled forward at Ke", f"=C22/{V['shares']}*(1+C3)^{V['roll_forward_years']}"
    va["A39"], va["C39"] = "Less dividend paid since; plus subsidiaries per share", f"=-{V['dividends_since_valuation_date']}+C{rS}/{V['shares']}"
    va["A40"], va["C40"] = "Value per share at the price date", "=C38+C39"
    va["A41"], va["C41"] = "Share price", f"={V['price']}"
    va["A42"], va["C42"] = "Upside / (downside)", "=C40/C41-1"
    va["A43"], va["C43"] = "Rating (BUY >= +15%, SELL <= -10%)", '=IF(C42>=0.15,"BUY",IF(C42<=-0.1,"SELL","HOLD"))'
    va["A44"], va["C44"] = "Bank P/B at today's price (subsidiaries stripped out)", f"=(C41*{V['shares']}-C{rS})/C8"
    va["A45"], va["C45"] = "Python engine value per share (static, for the check)", round(res.value_per_share, 4)
    for a, fmt in (("C36", MONEY), ("C37", '"₹"#,##0.00'), ("C38", '"₹"#,##0.00'), ("C39", '"₹"#,##0.00'), ("C40", '"₹"#,##0.00'),
                   ("C41", '"₹"#,##0.00'), ("C42", PCT), ("C44", PBX), ("C45", '"₹"#,##0.00')):
        va[a].number_format = fmt
    for a in ("A40", "C40", "A43", "C43"):
        va[a].font = BOLD
    va.column_dimensions["A"].width = 58
    for i in range(nF):
        va.column_dimensions[L(FIRST + i)].width = 13
    if len(srows) > 9:
        raise ValueError("Valuation sheet layout supports at most 9 subsidiaries")

    # ---------------------------------------------------------------- Sens (closed form: book path does not depend on Ke)
    se = wb.create_sheet("Sens")
    se["A1"], se["A1"].font = "Sensitivity: value per share (₹) by cost of equity (across) and long-run ROE (down)", TITLE
    kes = [-0.01, -0.005, 0.0, 0.005, 0.01]
    roes = [-0.03, -0.015, 0.0, 0.015, 0.03]
    se["A3"] = "ROE \\ Ke"
    for j, dk in enumerate(kes):
        c = se.cell(3, 3 + j, f"={V['ke']}+({dk})")
        c.number_format, c.font = PCT2, BOLD
    rng = lambda r_: f"Valuation!${L(FIRST)}${r_}:${lc}${r_}"
    for i, dr in enumerate(roes):
        rr = 4 + i
        c = se.cell(rr, 1, f"={V['long_run_roe']}+({dr})")
        c.number_format, c.font = PCT, BOLD
        for j in range(len(kes)):
            ke = f"{L(3 + j)}$3"
            roe = f"$A{rr}"
            bank = (f"(Valuation!$C$8+SUMPRODUCT(({rng(11)}-{ke}*{rng(13)})/(1+{ke})^{rng(15)})"
                    f"+Valuation!$C$19*(({roe}-Valuation!$C$4)/({ke}-Valuation!$C$4)-1)/(1+{ke})^{nF})")
            se.cell(rr, 3 + j, f"={bank}/{V['shares']}*(1+{ke})^{V['roll_forward_years']}-{V['dividends_since_valuation_date']}"
                               f"+Valuation!$C${rS}/{V['shares']}").number_format = '#,##0'
    se.column_dimensions["A"].width = 12

    # ---------------------------------------------------------------- Peers (optional)
    peers = raw.get("_peers")
    if peers:
        pe_ = wb.create_sheet("Peers")
        pe_["A1"], pe_["A1"].font = "Peer banks: consolidated FY26 multiples and cost-of-equity cross-check", TITLE
        heads = ["Bank", "Price (₹)", "Shares (cr)", "Profit (₹ cr)", "Net worth FY26", "Net worth FY25", "Beta",
                 "Market cap", "P/B", "P/E", "ROE (avg.)", "CAPM Ke", "Ke implied by P/B", "Book / share", "EPS"]
        _hdr(pe_, 3, heads)
        n0 = 4
        for i, b in enumerate(peers["banks"]):
            rr = n0 + i
            pe_.cell(rr, 1, b["name"]).font = BOLD if b["ticker"] == peers["subject"] else BLACK
            for j, k in enumerate(("price", "shares", "pat", "nw", "nw_prev", "beta")):
                c = pe_.cell(rr, 2 + j, b[k])
                c.font, c.number_format = BLUE, ("0.000" if k == "beta" else "#,##0.00")
            f_ = {8: f"=B{rr}*C{rr}", 9: f"=H{rr}/E{rr}", 10: f"=H{rr}/D{rr}", 11: f"=D{rr}/((E{rr}+F{rr})/2)",
                  12: f"={V['risk_free_rate']}+G{rr}*{V['equity_risk_premium']}",
                  13: f"={V['terminal_growth']}+(K{rr}-{V['terminal_growth']})/I{rr}", 14: f"=E{rr}/C{rr}", 15: f"=D{rr}/C{rr}"}
            fmts = {8: MONEY, 9: PBX, 10: PBX, 11: PCT, 12: PCT, 13: PCT, 14: "#,##0", 15: "#,##0.0"}
            for col_, fx in f_.items():
                pe_.cell(rr, col_, fx).number_format = fmts[col_]
        last = n0 + len(peers["banks"]) - 1
        si = n0 + [b["ticker"] for b in peers["banks"]].index(peers["subject"])
        oth = [n0 + i for i, b in enumerate(peers["banks"]) if b["ticker"] != peers["subject"]]
        med = last + 2
        pe_.cell(med, 1, "Peer median (excluding the subject)").font = BOLD
        for col_ in (7, 9, 10, 11, 12, 13):
            L_ = L(col_)
            c = pe_.cell(med, col_, "=MEDIAN(" + ",".join(f"{L_}{r_}" for r_ in oth) + ")")
            c.number_format = {7: "0.000", 9: PBX, 10: PBX, 11: PCT, 12: PCT, 13: PCT}[col_]
            c.font = BOLD
        iv = med + 2
        pe_.cell(iv, 1, "Subject value per share at peer-median P/B (₹)")
        pe_.cell(iv, 3, f"=I{med}*N{si}").number_format = "#,##0"
        pe_.cell(iv + 1, 1, "Subject value per share at peer-median P/E (₹)")
        pe_.cell(iv + 1, 3, f"=J{med}*O{si}").number_format = "#,##0"
        pe_.cell(iv + 2, 1, "Upside to peer-median P/B value vs price")
        pe_.cell(iv + 2, 3, f"=C{iv}/B{si}-1").number_format = PCT
        pe_.cell(iv + 4, 1, peers["basis"])
        pe_.cell(iv + 5, 1, "Beta: " + peers.get("beta_method", ""))
        pe_.cell(iv + 6, 1, "Ke implied by P/B = g + (ROE - g) / (P/B): the cost of equity at which a bank earning today's ROE for ever is worth today's P/B.")
        for i, b in enumerate(peers["banks"]):
            pe_.cell(iv + 8 + i, 1, f"{b['name']}: {b['source']}")
        pe_.column_dimensions["A"].width = 36
        for col_ in range(2, 16):
            pe_.column_dimensions[L(col_)].width = 13
        cells["peer_pb_value"] = f"Peers!C{iv}"
        cells["peer_pe_value"] = f"Peers!C{iv + 1}"
        cells["peer_median_pb"] = f"Peers!I{med}"

    # ---------------------------------------------------------------- Checks
    ck = wb.create_sheet("Checks")
    ck["A1"], ck["A1"].font = "Model checks", TITLE
    checks = []
    for y in hy:
        liab = "+".join(R(k, y) for k in ("capital", "esop_outstanding", "reserves", "deposits", "borrowings", "other_liabilities"))
        ass = "+".join(R(k, y) for k in ("cash_rbi", "bank_balances", "investments", "advances", "fixed_assets", "other_assets"))
        pat = (f"{R('interest_earned', y)}+{R('other_income', y)}-{R('interest_expended', y)}-{R('operating_expenses', y)}"
               f"-{R('provisions_and_contingencies', y)}")
        checks += [(f"FY{y % 100} liabilities add to reported total", f"ABS({liab}-{R('total', y)})<0.05"),
                   (f"FY{y % 100} assets add to reported total", f"ABS({ass}-{R('total', y)})<0.05"),
                   (f"FY{y % 100} P&L adds to reported net profit", f"ABS({pat}-{R('net_profit', y)})<0.05")]
    for y in fy:
        checks.append((f"FY{y % 100}E borrowings not negative", f"Model!{M('borrowings', y)}>=0"))
    checks += [("Cost of equity above terminal growth", "Valuation!C3>Valuation!C4"),
               ("Terminal growth not above the riskless rate", f"Valuation!C4<={V['risk_free_rate']}"),
               ("Workbook value equals the Python engine (within ₹0.01)", "ABS(Valuation!C40-Valuation!C45)<0.01")]
    ck["A3"], ck["A3"].font = "Overall", BOLD
    for i, (lab, cond) in enumerate(checks):
        rr = 5 + i
        ck.cell(rr, 1, lab)
        ck.cell(rr, 3, f'=IFERROR(IF({cond},"PASS","FAIL"),"ERROR")')
    last = 5 + len(checks) - 1
    ck["C3"] = (f'=IF(COUNTIF(C5:C{last},"FAIL")+COUNTIF(C5:C{last},"ERROR")=0,"ALL CHECKS PASS","ERRORS PRESENT")')
    ck["C3"].font = BOLD
    ck.column_dimensions["A"].width = 58
    ck.column_dimensions["C"].width = 18

    wb.save(path)
    cells.update({"value_per_share": "Valuation!C40", "rating": "Valuation!C43", "overall": "Checks!C3",
                  "bank_equity": "Valuation!C22", "subs": f"Valuation!C{rS}", "sens_base": "Sens!E6",
                  "pat_last": f"Model!{M('pat', fy[-1])}", "equity_last": f"Model!{M('equity', fy[-1])}",
                  "borrowings_last": f"Model!{M('borrowings', fy[-1])}"})
    return cells

"""Formula-driven Excel export.

Every forecast, scenario and valuation number in the workbook is a live Excel formula that traces
back to blue input cells: as-filed figures (Reported sheet), forecast assumptions and valuation inputs.
The only static numbers are the clearly labelled engine cross-checks on the Scenarios sheet.

Sheets: Cover | Assumptions | Model | DCF | Scenarios | Ratios | Reported | Scn_Base | Scn_Bull | Scn_Bear | Checks
Colour code: blue = input, green = link to as-filed figures, black = formula.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L

from .schema import DRIVER_KEYS, Drivers, Financials, INPUT_ITEMS, ValuationInputs
from .valuation import (BUY_THRESHOLD, DEFAULT_SCENARIOS, GRID_STEP, SELL_THRESHOLD, Scenario,
                        ScenarioOutcome)

BLUE = Font(name="Calibri", size=10, color="0000FF")
BLACK = Font(name="Calibri", size=10, color="000000")
BOLD = Font(name="Calibri", size=10, bold=True)
TITLE = Font(name="Calibri", size=14, bold=True)
HDR_FILL = PatternFill("solid", fgColor="17392F")
HDR_FONT = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
SEC_FILL = PatternFill("solid", fgColor="DCE8D8")
FC_FILL = PatternFill("solid", fgColor="EEF4EA")
TOP = Border(top=Side(style="thin"))

MONEY = '#,##0.0;(#,##0.0);"-"'
PCT = "0.0%"
DAYSF = "0.0"
MULT = '0.0"x"'
PBX = '0.00"x"'

MODEL_LAYOUT = [
    ("h", "Income statement"),
    ("revenue", "Revenue"), ("cogs", "COGS (excl. depreciation)"), ("sga", "SG&A and other opex (excl. depreciation)"),
    ("ebitda", "EBITDA"), ("depreciation", "Depreciation & amortisation"), ("ebit", "EBIT"),
    ("other_income", "Other income"), ("interest_expense", "Interest expense (incl. lease interest)"),
    ("share_of_associates", "Share of profit of associates"), ("exceptional_items", "Exceptional items (charge +)"),
    ("pbt", "Profit before tax"),
    ("tax_expense", "Tax expense"), ("net_income", "Net income"),
    ("nci_share_of_profit", "  of which: non-controlling interest"), ("net_income_owners", "Net income to owners"),
    ("h", "Balance sheet"),
    ("cash", "Cash & equivalents (cash flow statement basis)"), ("investments", "Treasury investments & bank deposits"),
    ("receivables", "Receivables"), ("inventory", "Inventory"),
    ("other_current_assets", "Other current assets"), ("net_ppe", "Net PP&E (incl. ROU, CWIP, intangibles)"),
    ("goodwill", "Goodwill"),
    ("investments_in_associates", "Investments in associates"),
    ("other_noncurrent_assets", "Other non-current assets"), ("total_assets", "Total assets"),
    ("payables", "Payables"), ("other_current_liabilities", "Other current liabilities"),
    ("short_term_debt", "Short-term debt"), ("long_term_debt", "Long-term debt"),
    ("lease_liabilities", "Lease liabilities"),
    ("other_noncurrent_liabilities", "Other non-current liabilities"), ("total_liabilities", "Total liabilities"),
    ("equity", "Total equity (incl. non-controlling interest)"),
    ("minority_interest", "  of which: non-controlling interest (memo)"),
    ("total_liab_equity", "Total liabilities & equity"),
    ("balance_check", "Balance check (assets - L&E)"),
    ("h", "Cash flow statement"),
    ("cfo", "Cash flow from operations"), ("capex", "Capex (outflow, positive)"),
    ("other_investing", "Other investing flows"),
    ("associate_dividends", "  of which: dividends from associates (memo)"), ("net_borrowings", "Net borrowings"),
    ("dividends_paid", "Dividends paid (outflow, positive)"), ("other_financing", "Other financing flows"),
    ("net_cash_flow", "Net cash flow"), ("cash_recon", "Cash reconciliation (actual change - net cash flow)"),
    ("h", "Supporting"),
    ("total_debt", "Total debt (incl. leases)"), ("nwc", "Net working capital"),
]

DRIVER_META = {  # key: (label, number format)
    "revenue_growth": ("Revenue growth", PCT), "cogs_pct": ("COGS % of revenue", PCT),
    "sga_pct": ("SG&A % of revenue", PCT), "dep_rate": ("Depreciation % of opening net PP&E", PCT),
    "capex_pct": ("Capex % of revenue", PCT), "receivable_days": ("Receivable days (on revenue)", DAYSF),
    "inventory_days": ("Inventory days (on COGS)", DAYSF), "payable_days": ("Payable days (on COGS)", DAYSF),
    "other_ca_pct": ("Other current assets % of revenue", PCT),
    "other_cl_pct": ("Other current liabilities % of revenue", PCT),
    "tax_rate": ("Effective tax rate", PCT), "interest_rate": ("Interest rate on opening debt", PCT),
    "cash_yield": ("Yield on opening cash + investments", PCT), "payout": ("Dividend payout ratio", PCT),
    "net_borrowing": ("Net borrowing (amount)", MONEY),
    "associates_payout": ("Associates: dividends received % of share of profit", PCT),
}


GREEN = Font(name="Calibri", size=10, color="008000")
WRAP = Alignment(wrap_text=True, vertical="top")
SCN_SHEETS = ["Scn_Base", "Scn_Bull", "Scn_Bear"]
DELTA_ATTRS = ["growth_delta", "cogs_delta", "wacc_delta", "tg_delta"]
TIE_TOL = 0.015


def _put(ws, addr: str, value, fmt: Optional[str] = None, font=BLACK, fill=None, bold=False, align=None, wrap=False):
    c = ws[addr]
    c.value = value
    c.font = Font(name=font.name, size=font.size, color=font.color, bold=bold or font.bold)
    if fmt:
        c.number_format = fmt
    if fill:
        c.fill = fill
    if wrap:
        c.alignment = WRAP
    elif align:
        c.alignment = Alignment(horizontal=align)
    return c


def _year_header(ws, row: int, fin: Financials, label: str = "", n_cols: Optional[int] = None) -> None:
    _put(ws, f"A{row}", label, font=HDR_FONT, fill=HDR_FILL)
    _put(ws, f"B{row}", "", font=HDR_FONT, fill=HDR_FILL)
    for j, y in enumerate(fin.years[: n_cols or fin.n]):
        tag = "A" if j < fin.n_hist else "E"
        _put(ws, f"{L(3 + j)}{row}", f"FY{y}{tag}", font=HDR_FONT, fill=HDR_FILL, align="right")


def model_rows() -> Dict[str, int]:
    """Row of every Model line (shared by Model and scenario sheets). Section headers keyed 'h<row>'."""
    mr: Dict[str, int] = {}
    row = 6
    for key, _ in MODEL_LAYOUT:
        if key == "h":
            row += 1
        mr[key if key != "h" else f"h{row}"] = row
        row += 1
    return mr


def _model_formulas(M, D, H):
    """M(key, j) -> cell on the same sheet; D(key, j) -> driver cell for forecast column j."""
    derived = {
        "ebitda": lambda j: f"={M('revenue', j)}-{M('cogs', j)}-{M('sga', j)}",
        "ebit": lambda j: f"={M('ebitda', j)}-{M('depreciation', j)}",
        "pbt": lambda j: (f"={M('ebit', j)}+{M('other_income', j)}-{M('interest_expense', j)}"
                          f"+{M('share_of_associates', j)}-{M('exceptional_items', j)}"),
        "net_income": lambda j: f"={M('pbt', j)}-{M('tax_expense', j)}",
        "net_income_owners": lambda j: f"={M('net_income', j)}-{M('nci_share_of_profit', j)}",
        "total_assets": lambda j: "=" + "+".join(M(k, j) for k in (
            "cash", "investments", "receivables", "inventory", "other_current_assets", "net_ppe", "goodwill",
            "investments_in_associates", "other_noncurrent_assets")),
        "total_liabilities": lambda j: "=" + "+".join(M(k, j) for k in (
            "payables", "other_current_liabilities", "short_term_debt", "long_term_debt", "lease_liabilities",
            "other_noncurrent_liabilities")),
        "total_liab_equity": lambda j: f"={M('total_liabilities', j)}+{M('equity', j)}",
        "balance_check": lambda j: f"={M('total_assets', j)}-{M('total_liab_equity', j)}",
        "net_cash_flow": lambda j: (f"={M('cfo', j)}-{M('capex', j)}+{M('other_investing', j)}+{M('net_borrowings', j)}"
                                    f"-{M('dividends_paid', j)}+{M('other_financing', j)}"),
        "total_debt": lambda j: f"={M('short_term_debt', j)}+{M('long_term_debt', j)}+{M('lease_liabilities', j)}",
        "nwc": lambda j: (f"={M('receivables', j)}+{M('inventory', j)}+{M('other_current_assets', j)}"
                          f"-{M('payables', j)}-{M('other_current_liabilities', j)}"),
    }
    fc = {
        "revenue": lambda j: f"={M('revenue', j - 1)}*(1+{D('revenue_growth', j)})",
        "cogs": lambda j: f"={M('revenue', j)}*{D('cogs_pct', j)}",
        "sga": lambda j: f"={M('revenue', j)}*{D('sga_pct', j)}",
        "depreciation": lambda j: f"={D('dep_rate', j)}*{M('net_ppe', j - 1)}",
        "other_income": lambda j: f"={D('cash_yield', j)}*({M('cash', j - 1)}+{M('investments', j - 1)})",
        "share_of_associates": lambda j: f"={M('share_of_associates', j - 1)}",
        "exceptional_items": lambda j: 0,
        "investments": lambda j: f"={M('investments', j - 1)}",
        "investments_in_associates": lambda j: (f"={M('investments_in_associates', j - 1)}+{M('share_of_associates', j)}"
                                                f"-{M('associate_dividends', j)}"),
        "associate_dividends": lambda j: f"={M('share_of_associates', j)}*{D('associates_payout', j)}",
        "goodwill": lambda j: f"={M('goodwill', j - 1)}",
        "nci_share_of_profit": lambda j: (f"=IF({M('net_income', H - 1)}>0,{M('nci_share_of_profit', H - 1)}"
                                          f"/{M('net_income', H - 1)},0)*{M('net_income', j)}"),
        "lease_liabilities": lambda j: f"={M('lease_liabilities', j - 1)}",
        "minority_interest": lambda j: (f"={M('minority_interest', j - 1)}+{M('nci_share_of_profit', j)}"
                                        f"*(1-{D('payout', j)})"),
        "interest_expense": lambda j: f"={D('interest_rate', j)}*{M('total_debt', j - 1)}",
        "tax_expense": lambda j: f"=MAX(0,{M('pbt', j)})*{D('tax_rate', j)}",
        "cash": lambda j: f"={M('cash', j - 1)}+{M('net_cash_flow', j)}",
        "receivables": lambda j: f"={M('revenue', j)}*{D('receivable_days', j)}/365",
        "inventory": lambda j: f"={M('cogs', j)}*{D('inventory_days', j)}/365",
        "other_current_assets": lambda j: f"={M('revenue', j)}*{D('other_ca_pct', j)}",
        "net_ppe": lambda j: f"={M('net_ppe', j - 1)}+{M('capex', j)}-{M('depreciation', j)}",
        "other_noncurrent_assets": lambda j: f"={M('other_noncurrent_assets', j - 1)}",
        "payables": lambda j: f"={M('cogs', j)}*{D('payable_days', j)}/365",
        "other_current_liabilities": lambda j: f"={M('revenue', j)}*{D('other_cl_pct', j)}",
        "short_term_debt": lambda j: f"={M('short_term_debt', j - 1)}",
        "long_term_debt": lambda j: f"={M('long_term_debt', j - 1)}+{M('net_borrowings', j)}",
        "other_noncurrent_liabilities": lambda j: f"={M('other_noncurrent_liabilities', j - 1)}",
        "equity": lambda j: f"={M('equity', j - 1)}+{M('net_income', j)}-{M('dividends_paid', j)}",
        "cfo": lambda j: (f"={M('net_income', j)}+{M('depreciation', j)}-{M('share_of_associates', j)}"
                          f"-({M('nwc', j)}-{M('nwc', j - 1)})"),
        "capex": lambda j: f"={M('revenue', j)}*{D('capex_pct', j)}",
        "other_investing": lambda j: f"={M('associate_dividends', j)}",
        "net_borrowings": lambda j: f"={D('net_borrowing', j)}",
        "dividends_paid": lambda j: f"=MAX(0,{M('net_income', j)})*{D('payout', j)}",
        "other_financing": lambda j: 0,
    }
    return derived, fc


BOLD_ROWS = {"ebitda", "ebit", "net_income", "total_assets", "total_liabilities", "total_liab_equity", "net_cash_flow"}


def _write_model(ws, fin: Financials, mr: Dict[str, int], D, hist_cell) -> None:
    """Write the three-statement block. hist_cell(key, j) -> (value or formula, font) for actual columns."""
    T, H = fin.n, fin.n_hist
    M = lambda key, j: f"{L(3 + j)}{mr[key]}"
    derived, fc = _model_formulas(M, D, H)
    _year_header(ws, 4, fin, "Fiscal year")
    hdr_rows = [v for k, v in mr.items() if k.startswith("h") and k[1:].isdigit()]
    for r_, t in zip(hdr_rows, [t for k, t in MODEL_LAYOUT if k == "h"]):
        for col in range(1, 3 + T):
            ws.cell(row=r_, column=col).fill = SEC_FILL
        _put(ws, f"A{r_}", t, bold=True, fill=SEC_FILL)
    for key, label in MODEL_LAYOUT:
        if key == "h":
            continue
        r_ = mr[key]
        _put(ws, f"A{r_}", label, bold=key in BOLD_ROWS)
        for j in range(T):
            addr = M(key, j)
            if key == "cash_recon":
                if 0 < j < H:
                    _put(ws, addr, f"={M('cash', j)}-{M('cash', j - 1)}-{M('net_cash_flow', j)}", MONEY)
                continue
            if key in derived:
                _put(ws, addr, derived[key](j), MONEY, bold=key in BOLD_ROWS, fill=FC_FILL if j >= H else None)
            elif j >= H:
                font = BLUE if key in ("other_financing", "exceptional_items") else BLACK
                _put(ws, addr, fc[key](j), MONEY, font=font, fill=FC_FILL)
            else:
                v, font = hist_cell(key, j)
                _put(ws, addr, v, MONEY, font=font)
    ws.column_dimensions["A"].width = 52
    for j in range(T):
        ws.column_dimensions[L(3 + j)].width = 13
    ws.freeze_panes = "C5"


FCFF_LABELS = [("ebit", "EBIT"), ("tax", "Tax rate"), ("taxe", "Tax on EBIT"), ("nopat", "NOPAT"),
               ("dep", "+ Depreciation"), ("capex", "- Capex"), ("dnwc", "- Increase in NWC"), ("fcff", "FCFF"),
               ("per", "Discount period (years)"), ("df", "Discount factor"), ("pv", "PV of FCFF")]


def _write_fcff(ws, fin: Financials, top: int, MX, D, wacc_cell: str, mid_cell: str) -> Dict[str, int]:
    """FCFF build in rows top+1..top+11 (header at top). MX(key,j) model cell ref, D(key,j) driver ref."""
    H, N = fin.n_hist, fin.n_forecast
    rows = {k: top + 1 + i for i, (k, _) in enumerate(FCFF_LABELS)}
    _put(ws, f"A{top}", "Free cash flow to firm", font=HDR_FONT, fill=HDR_FILL)
    _put(ws, f"B{top}", "", fill=HDR_FILL)
    for t in range(N):
        _put(ws, f"{L(3 + H + t)}{top}", f"FY{fin.years[H + t]}E", font=HDR_FONT, fill=HDR_FILL, align="right")
    for k, lab in FCFF_LABELS:
        _put(ws, f"A{rows[k]}", lab, bold=k in ("fcff", "pv"))
    R = rows
    for t in range(N):
        j = H + t
        c = L(3 + j)
        _put(ws, f"{c}{R['ebit']}", f"={MX('ebit', j)}", MONEY)
        _put(ws, f"{c}{R['tax']}", f"={D('tax_rate', j)}", PCT)
        _put(ws, f"{c}{R['taxe']}", f"=MAX(0,{c}{R['ebit']})*{c}{R['tax']}", MONEY)
        _put(ws, f"{c}{R['nopat']}", f"={c}{R['ebit']}-{c}{R['taxe']}", MONEY)
        _put(ws, f"{c}{R['dep']}", f"={MX('depreciation', j)}", MONEY)
        _put(ws, f"{c}{R['capex']}", f"={MX('capex', j)}", MONEY)
        _put(ws, f"{c}{R['dnwc']}", f"={MX('nwc', j)}-{MX('nwc', j - 1)}", MONEY)
        _put(ws, f"{c}{R['fcff']}", f"={c}{R['nopat']}+{c}{R['dep']}-{c}{R['capex']}-{c}{R['dnwc']}", MONEY, bold=True)
        _put(ws, f"{c}{R['per']}", f"={t + 1}-0.5*{mid_cell}", "0.0")
        _put(ws, f"{c}{R['df']}", f"=1/(1+{wacc_cell})^{c}{R['per']}", "0.0000")
        _put(ws, f"{c}{R['pv']}", f"={c}{R['fcff']}*{c}{R['df']}", MONEY, bold=True)
    return rows


MAXL = 15  # maximum fade years supported live in the workbook


def _write_stage2(ws, top: int, N: int, nopat_n: str, fcff_n: str, gstart: str, g: str, w: str, ronic: str,
                  Lc: str, mid: str, floor: bool = False, cap: Optional[float] = None) -> Dict[str, str]:
    """Stage-2 fade block in rows top..top+11, columns C..Q (s = 1..MAXL). Returns key cell addresses."""
    _put(ws, f"A{top}", "Stage 2: fade years after the explicit forecast", font=HDR_FONT, fill=HDR_FILL)
    _put(ws, f"B{top}", "", fill=HDR_FILL)
    labels = ["Growth", "Return on new invested capital", "Reinvestment rate (g / RONIC)", "NOPAT", "FCFF",
              "Discount period (years)", "PV of FCFF"]
    for i, lab in enumerate(labels):
        _put(ws, f"A{top + 1 + i}", lab)
    rs = f"$C${top + 9}"
    for s_ in range(1, MAXL + 1):
        X = L(2 + s_)
        prev = nopat_n if s_ == 1 else f"{L(1 + s_)}{top + 4}"
        act = f"{s_}<={Lc}"
        _put(ws, f"{X}{top}", s_, "0", font=HDR_FONT, fill=HDR_FILL, align="right")
        _put(ws, f"{X}{top + 1}", f"=IF({act},{gstart}+({g}-{gstart})*{s_}/{Lc},0)", "0.00%")
        _put(ws, f"{X}{top + 2}", f"=IF({act},{rs}+({ronic}-{rs})*{s_}/{Lc},0)", PCT)
        _put(ws, f"{X}{top + 3}", f"=IF({act},{X}{top + 1}/{X}{top + 2},0)", PCT)
        _put(ws, f"{X}{top + 4}", f"=IF({act},{prev}*(1+{X}{top + 1}),0)", MONEY)
        _put(ws, f"{X}{top + 5}", f"={X}{top + 4}*(1-{X}{top + 3})", MONEY)
        _put(ws, f"{X}{top + 6}", f"={N}+{s_}-0.5*{mid}", "0.0")
        _put(ws, f"{X}{top + 7}", f"=IF({act},{X}{top + 5}/(1+{w})^{X}{top + 6},0)", MONEY)
    _put(ws, f"A{top + 9}", "Return on new capital at start of fade (final-year growth / reinvestment rate)")
    start = f"IF(1-{fcff_n}/{nopat_n}>0,{gstart}/(1-{fcff_n}/{nopat_n}),{ronic})"
    if cap is not None:                              # no new money earns more than the capital already in use
        start = f"MIN({start},{cap!r})"
    _put(ws, f"C{top + 9}", f"=MAX({start},{w})" if floor else f"={start}", PCT)
    _put(ws, f"A{top + 10}", "Sum of PV of fade-stage FCFF")
    _put(ws, f"C{top + 10}", f"=SUM(C{top + 7}:{L(2 + MAXL)}{top + 7})", MONEY)
    _put(ws, f"A{top + 11}", "NOPAT at end of fade (base for terminal value)")
    _put(ws, f"C{top + 11}", f"=IF({Lc}>0,INDEX(C{top + 4}:{L(2 + MAXL)}{top + 4},1,{Lc}),{nopat_n})", MONEY)
    return {"ronic_start": f"C{top + 9}", "sum_pv": f"C{top + 10}", "nopat_end": f"C{top + 11}",
            "ronic_row": top + 2, "period_row": top + 6}


RULE_WORDS = (("COGS (excl. depreciation)", "Materials and running costs (excl. depreciation)"), ("SG&A and other opex (excl. depreciation)", "Staff cost"), ("SG&A % of revenue", "Staff cost % of revenue"),
              ("COGS", "Cost"), ("Gross margin", "Margin before staff cost"), ("Other debt-like items", "Minority interest beyond book value"))


def _unrated(wb, lines: List[str]) -> None:
    """A model built by rule: no Buy or Sell in any cell, plain names for its two cost lines, and what it is on the cover."""
    for ws in wb:
        for row in ws.iter_rows():
            for c in row:
                if not isinstance(c.value, str):
                    continue
                if ws.title in ("Assumptions", "Ratios") and c.value.startswith("=") and "/" in c.value and "IFERROR" not in c.value:
                    c.value = f'=IFERROR({c.value[1:]},"")'          # a company without debt has no rate of interest to show
                elif '"BUY"' in c.value:
                    c.value = "Not rated"
                elif c.value.startswith(("Buy threshold", "Sell threshold")):
                    c.value = "Not used in this model"
                elif not c.value.startswith("="):
                    for a, b in RULE_WORDS:
                        c.value = c.value.replace(a, b)
    ws = wb["Cover"]
    at = next(r for r in range(3, 40) if ws.cell(r, 1).value is None and ws.cell(r + 1, 1).value is None) + 1
    for i, t in enumerate(lines):
        c = ws.cell(at + i, 1, t)
        c.alignment = Alignment(wrap_text=True, vertical="top")


def export_workbook(path: str, name: str, ticker: str, unit: str, fin: Financials, vi: ValuationInputs,
                    scenarios: Optional[List[Scenario]] = None,
                    outcomes: Optional[List[ScenarioOutcome]] = None,
                    weighted_value: Optional[float] = None,
                    notes: Optional[Dict[str, str]] = None,
                    reported=None,
                    engine_checks: Optional[Dict] = None,
                    segments=None,
                    peers: Optional[Dict] = None,
                    by_rule: Optional[List[str]] = None) -> str:
    """Write the workbook.

    fin:            forecast() output (actuals + forecast, with .drivers set)
    scenarios:      exactly three scenarios (Base, Bull, Bear order) used for the live scenario sheets
    notes:          assumption key -> written justification (shown beside each input)
    reported:       reported.Reported; when given, actual columns are formulas on a 'Reported' sheet
    engine_checks:  optional engine-computed (static) analytics: operating grid, implied WACC, implied CAGR
    by_rule:        lines for the cover of a model nobody has reviewed; it then carries no rating anywhere
    """
    scenarios = list(scenarios or DEFAULT_SCENARIOS)
    if len(scenarios) != 3:
        raise ValueError("The workbook needs exactly three scenarios (Base, Bull, Bear)")
    notes = notes or {}
    drivers: Drivers = fin.drivers
    H, T = fin.n_hist, fin.n
    N = T - H
    lastH, firstF, lastF = L(2 + H), L(3 + H), L(2 + T)
    mr = model_rows()

    wb = Workbook()
    cover = wb.active
    cover.title = "Cover"
    wa = wb.create_sheet("Assumptions")
    wm = wb.create_sheet("Model")
    wd = wb.create_sheet("DCF")
    wsn = wb.create_sheet("Scenarios")
    wr = wb.create_sheet("Ratios")
    wseg = wb.create_sheet("Segments") if segments is not None else None
    wcomp = wb.create_sheet("Comps") if peers is not None else None
    wrep = wb.create_sheet("Reported") if reported is not None else None
    wsens = wb.create_sheet("Sens")
    wscn = [wb.create_sheet(n) for n in SCN_SHEETS]
    wc = wb.create_sheet("Checks")

    # ---------------- Segments / Comps layout (needed by other sheets) ----------------
    seg_rows: Dict[str, Dict[str, int]] = {}
    seg_growth_row = 0
    if segments is not None:
        row = 6
        for nm in segments.names:
            row += 1                                    # section header
            keys = (["volume", "price_mix"] if segments.kinds[nm] == "volume_price" else []) + ["growth", "sales"]
            seg_rows[nm] = {k: row + 1 + i for i, k in enumerate(keys)}
            seg_rows[nm]["header"] = row
            row += 1 + len(keys)
        row += 1
        seg_tot = {"net_sales": row, "oor_pct": row + 1, "oor": row + 2, "revenue": row + 3, "growth": row + 4}
        seg_growth_row = seg_tot["growth"]
    comp_peer_rows: List[int] = []
    comp_implied_row = 0
    if peers is not None:
        npeer = len(peers["peers"])
        comp_in0 = 6
        comp_m0 = comp_in0 + npeer + 4            # metrics table header row
        comp_implied_row = comp_m0 + npeer + 7

    # ---------------- Assumptions row map ----------------
    A_SW, A_DELTA0, A_HDR = 3, 6, 12
    ab = {k: A_HDR + 2 + i for i, k in enumerate(DRIVER_KEYS)}
    A_LIVE_HDR = A_HDR + 2 + len(DRIVER_KEYS) + 1
    al = {k: A_LIVE_HDR + 2 + i for i, k in enumerate(DRIVER_KEYS)}
    NOTE_COL = L(3 + T + 1)

    def MX(key: str, j: int) -> str:
        return f"Model!{L(3 + j)}{mr[key]}"

    def AL(key: str, j: int) -> str:
        return f"Assumptions!{L(3 + j)}{al[key]}"

    # ---------------- Reported sheet (source traceability) ----------------
    rr: Dict[str, int] = {}
    tie_rows: List[int] = []
    if wrep is not None:
        _put(wrep, "A1", f"Reported figures as filed: {reported.company}", font=TITLE)
        _put(wrep, "A2", reported.basis)
        _put(wrep, "A3", "Blue = transcribed from the audited statements (source and page below). The Model's actual "
                         "columns are formulas on these cells; tie-outs at the bottom prove the mapping.")
        _year_header(wrep, 5, fin, "Reported line item", n_cols=H)
        row = 6
        for sec, keys in reported.sections:
            row += 1
            for col in range(1, 3 + H):
                wrep.cell(row=row, column=col).fill = SEC_FILL
            _put(wrep, f"A{row}", sec.replace("_", " ").capitalize(), bold=True, fill=SEC_FILL)
            row += 1
            for k in keys:
                rr[f"{sec}.{k}"] = row
                _put(wrep, f"A{row}", k)
                _put(wrep, f"B{row}", sec)
                for j, y in enumerate(reported.years):
                    v = reported.data[y].get(sec, {}).get(k)
                    _put(wrep, f"{L(3 + j)}{row}", v, MONEY, font=BLUE)
                row += 1

        def rep_term(term, j):
            coef, path = term[0], term[1]
            c = L(3 + j)
            cell = f"Reported!{c}{rr[path]}"
            if len(term) > 2 and term[2] == "delta":
                if j == 0:
                    return None
                cell = f"(Reported!{c}{rr[path]}-Reported!{L(2 + j)}{rr[path]})"
            if coef == 1:
                return f"+{cell}"
            if coef == -1:
                return f"-{cell}"
            return f"+{coef}*{cell}"

        def rep_side(terms, j, model_prefix):
            parts = []
            for term in terms:
                if term[1].startswith("model:"):
                    sign = "+" if term[0] == 1 else ("-" if term[0] == -1 else f"+{term[0]}*")
                    parts.append(f"{sign}{model_prefix}{L(3 + j)}{mr[term[1][6:]]}")
                else:
                    p = rep_term(term, j)
                    if p:
                        parts.append(p)
            return "".join(parts) or "0"

        row += 1
        for col in range(1, 3 + H):
            wrep.cell(row=row, column=col).fill = SEC_FILL
        _put(wrep, f"A{row}", "Tie-outs: standardised model vs reported totals (difference, should be 0.00)",
             bold=True, fill=SEC_FILL)
        row += 1
        for t in reported.mapping.get("tieouts", []):
            _put(wrep, f"A{row}", t["label"])
            for j in range(H):
                f = f"=({rep_side(t['lhs'], j, 'Model!')})-({rep_side(t['rhs'], j, 'Model!')})"
                _put(wrep, f"{L(3 + j)}{row}", f, "#,##0.00;(#,##0.00);0.00")
            tie_rows.append(row)
            row += 1
        row += 1
        _put(wrep, f"A{row}", "Mapping notes", bold=True)
        row += 1
        for n_ in reported.mapping.get("notes", []):
            _put(wrep, f"A{row}", n_)
            row += 1
        row += 1
        _put(wrep, f"A{row}", "Sources (statement, page, URL)", bold=True)
        row += 1
        for y in reported.years:
            for sec, txt in reported.sources[y].items():
                _put(wrep, f"A{row}", f"FY{y} {sec.replace('_', ' ')}")
                _put(wrep, f"C{row}", txt)
                row += 1
        wrep.column_dimensions["A"].width = 40
        wrep.column_dimensions["B"].width = 16
        for j in range(H):
            wrep.column_dimensions[L(3 + j)].width = 13
        wrep.freeze_panes = "C6"
        spec = reported.mapping["items"]

        def hist_cell(key, j):
            terms = spec.get(key)
            if not terms:
                return 0, BLUE
            parts = [p for p in (rep_term(t, j) for t in terms) if p]
            f = "".join(parts) or "0"
            return "=" + (f[1:] if f.startswith("+") else f), GREEN
    else:
        def hist_cell(key, j):
            return fin.r[key][j], BLUE

    # ---------------- Cover ----------------
    _put(cover, "A1", f"CompThesis model: {name}" + (f" ({ticker})" if ticker else ""), font=TITLE)
    cover_lines = [
        f"Currency/unit: INR {unit} unless stated; per-share values in INR.",
        "Colour code: blue = input; green = link to the Reported sheet (as-filed figures); black = formula.",
        "Assumptions: base drivers with a written basis for each; scenario switch in C3 drives Model and DCF.",
        "Model: integrated income statement, balance sheet, cash flow. Cash comes from the cash flow statement (no plug).",
        "DCF: FCFF valuation, bridge, roll-forward to the price date, sensitivity grids and market-implied checks.",
        "Scenarios: live Base / Bull / Bear valuations (each a full model on Scn_* sheets) and probability-weighted value.",
        "Reported: as-filed line items with source pages; actual columns of the Model are built from it and tied out."
        if wrep is not None else "Historical actuals are entered directly on the Model sheet (no Reported sheet).",
        "Segments: revenue built by business (volume x price/mix for decorative); feeds revenue growth." if segments is not None else "",
        "Comps: listed-peer trailing multiples, medians and the value they imply; peer beta cross-check." if peers is not None else "",
        "DCF is three-stage: explicit forecast, fade stage (DCF!C37 years, rows 93-104), terminal value. Sens sheet feeds the grid.",
        "Checks: integrity tests incl. balance, cash reconciliation, reported tie-outs and scenario consistency.",
    ]
    for i, t in enumerate(cover_lines):
        _put(cover, f"A{3 + i}", t)
    cover.column_dimensions["A"].width = 110

    # ---------------- Assumptions ----------------
    _put(wa, "A1", "Assumptions", font=TITLE)
    _put(wa, f"A{A_SW}", "Scenario switch for Model and DCF sheets (1 = Base, 2 = Bull, 3 = Bear)", bold=True)
    _put(wa, f"C{A_SW}", 1, font=BLUE)
    _put(wa, f"D{A_SW}", f'=CHOOSE(C{A_SW},"{scenarios[0].name}","{scenarios[1].name}","{scenarios[2].name}")', bold=True)
    _put(wa, "A5", "Scenario deltas", font=HDR_FONT, fill=HDR_FILL)
    for col, txt in zip("BCDEFG", ["", scenarios[0].name, scenarios[1].name, scenarios[2].name, "", "Active"]):
        _put(wa, f"{col}5", txt, font=HDR_FONT, fill=HDR_FILL, align="right")
    delta_labels = ["Revenue growth delta (all years)", "COGS % delta (all years)", "WACC delta", "Terminal growth delta"]
    for i, (lab, attr) in enumerate(zip(delta_labels, DELTA_ATTRS)):
        r_ = A_DELTA0 + i
        _put(wa, f"A{r_}", lab)
        for col, sc in zip("CDE", scenarios):
            _put(wa, f"{col}{r_}", getattr(sc, attr), "0.00%", font=BLUE)
        _put(wa, f"G{r_}", f"=INDEX(C{r_}:E{r_},1,$C${A_SW})", "0.00%")
    _put(wa, "A10", "Scenario probabilities")
    for col, sc in zip("CDE", scenarios):
        _put(wa, f"{col}10", sc.probability, PCT, font=BLUE)
    if notes.get("scenarios"):
        _put(wa, "I5", "Basis", bold=True)
        _put(wa, "I6", notes["scenarios"], wrap=True)
        wa.merge_cells("I6:N10")
    _year_header(wa, A_HDR, fin, "Base-case drivers")
    _put(wa, f"{NOTE_COL}{A_HDR}", "Basis / source for the forecast assumption", font=HDR_FONT, fill=HDR_FILL)
    _put(wa, f"A{A_HDR + 1}", "Actual columns show the implied historical value (formula); forecast columns are inputs.")

    def hist_formula(key: str, j: int) -> Optional[str]:
        c, p = j, j - 1
        if key == "revenue_growth":
            return f"={MX('revenue', c)}/{MX('revenue', p)}-1" if j > 0 else None
        if key == "cogs_pct":
            return f"={MX('cogs', c)}/{MX('revenue', c)}"
        if key == "sga_pct":
            return f"={MX('sga', c)}/{MX('revenue', c)}"
        if key == "dep_rate":
            return f"={MX('depreciation', c)}/{MX('net_ppe', p)}" if j > 0 else None
        if key == "capex_pct":
            return f"={MX('capex', c)}/{MX('revenue', c)}"
        if key == "receivable_days":
            return f"={MX('receivables', c)}*365/{MX('revenue', c)}"
        if key == "inventory_days":
            return f"={MX('inventory', c)}*365/{MX('cogs', c)}"
        if key == "payable_days":
            return f"={MX('payables', c)}*365/{MX('cogs', c)}"
        if key == "other_ca_pct":
            return f"={MX('other_current_assets', c)}/{MX('revenue', c)}"
        if key == "other_cl_pct":
            return f"={MX('other_current_liabilities', c)}/{MX('revenue', c)}"
        if key == "tax_rate":
            return f'=IF({MX("pbt", c)}>0,{MX("tax_expense", c)}/{MX("pbt", c)},"n/a")'
        if key == "interest_rate":
            return f"={MX('interest_expense', c)}/{MX('total_debt', p)}" if j > 0 else None
        if key == "cash_yield":
            return f"={MX('other_income', c)}/({MX('cash', p)}+{MX('investments', p)})" if j > 0 else None
        if key == "payout":
            return f'=IF({MX("net_income", c)}>0,{MX("dividends_paid", c)}/{MX("net_income", c)},"n/a")'
        if key == "net_borrowing":
            return f"={MX('net_borrowings', c)}"
        if key == "associates_payout":
            return (f'=IF({MX("share_of_associates", c)}>0,{MX("associate_dividends", c)}'
                    f'/{MX("share_of_associates", c)},"n/a")')
        return None

    for key in DRIVER_KEYS:
        lab, fmt = DRIVER_META[key]
        _put(wa, f"A{ab[key]}", lab)
        for j in range(H):
            f = hist_formula(key, j)
            if f:
                _put(wa, f"{L(3 + j)}{ab[key]}", f, fmt)
        for t in range(N):
            if key == "revenue_growth" and segments is not None:
                _put(wa, f"{L(3 + H + t)}{ab[key]}", f"=Segments!{L(3 + H + t)}{seg_growth_row}", fmt, fill=FC_FILL)
            else:
                _put(wa, f"{L(3 + H + t)}{ab[key]}", drivers[key][t], fmt, font=BLUE, fill=FC_FILL)
        if notes.get(key):
            _put(wa, f"{NOTE_COL}{ab[key]}", notes[key], wrap=True)
            wa.row_dimensions[ab[key]].height = 40

    _year_header(wa, A_LIVE_HDR, fin, "Live drivers used by Model (base + active scenario delta)")
    for key in DRIVER_KEYS:
        lab, fmt = DRIVER_META[key]
        _put(wa, f"A{al[key]}", lab)
        for t in range(N):
            c = L(3 + H + t)
            base = f"{c}{ab[key]}"
            if key == "revenue_growth":
                f = f"={base}+$G${A_DELTA0}"
            elif key == "cogs_pct":
                f = f"={base}+$G${A_DELTA0 + 1}"
            else:
                f = f"={base}"
            _put(wa, f"{c}{al[key]}", f, fmt, fill=FC_FILL)
    wa.column_dimensions["A"].width = 52
    for j in range(T):
        wa.column_dimensions[L(3 + j)].width = 11
    wa.column_dimensions[NOTE_COL].width = 95

    # ---------------- Model ----------------
    _put(wm, "A1", f"Three-statement model ({unit})", font=TITLE)
    _put(wm, "A2", "Actual columns: " + ("green links to the Reported sheet (as filed)." if wrep is not None
                                         else "blue inputs from filings.")
         + " Forecast columns: formulas driven by Assumptions (live scenario).")
    _write_model(wm, fin, mr, AL, hist_cell)

    # ---------------- DCF ----------------
    _put(wd, "A1", "DCF valuation (FCFF)", font=TITLE)
    _put(wd, "E2", "Basis / source", bold=True)
    ins = [
        (3, "Risk-free rate", vi.risk_free_rate, PCT, "risk_free_rate"),
        (4, "Equity beta", vi.beta, "0.00", "beta"),
        (5, "Equity risk premium", vi.equity_risk_premium, PCT, "equity_risk_premium"),
        (6, "Pre-tax cost of debt", vi.pre_tax_cost_of_debt, PCT, "pre_tax_cost_of_debt"),
        (7, "Terminal growth (base)", vi.terminal_growth, PCT, "terminal_growth"),
        (8, "Current market price (INR)", vi.price, "#,##0.00", "price"),
        (9, f"Shares outstanding ({unit})", vi.shares, "#,##0.000", "shares"),
        (10, "Mid-year convention (1 = on, 0 = off)", 1 if vi.mid_year else 0, "0", "mid_year"),
        (11, "Exit EV/EBITDA multiple (cross-check)", vi.exit_multiple or 0, MULT, "exit_multiple"),
    ]
    for r_, lab, v, fmt, nk in ins:
        _put(wd, f"A{r_}", lab)
        _put(wd, f"C{r_}", v, fmt, font=BLUE)
        if notes.get(nk):
            _put(wd, f"E{r_}", notes[nk])
    _put(wd, "A12", "Tax rate for WACC")
    if vi.wacc_tax_rate is not None:
        _put(wd, "C12", vi.wacc_tax_rate, PCT, font=BLUE)
    else:
        _put(wd, "C12", f"={AL('tax_rate', T - 1)}", PCT)
        _put(wd, "E12", "Final forecast-year tax rate (Assumptions).")
    calc = [
        (14, "Cost of equity (CAPM)", "=C3+C4*C5", PCT), (15, "Market capitalisation", "=C8*C9", MONEY),
        (16, "Total debt incl. leases (last actual)", f"={MX('total_debt', H - 1)}", MONEY),
        (17, "Weight of equity", "=C15/(C15+C16)", PCT), (18, "Weight of debt", "=C16/(C15+C16)", PCT),
        (19, "WACC (base)", "=C17*C14+C18*C6*(1-C12)", "0.00%"),
        (20, "WACC scenario delta (active scenario)", f"=Assumptions!$G${A_DELTA0 + 2}", "0.00%"),
        (21, "WACC used", "=C19+C20", "0.00%"),
        (22, "Terminal growth used", f"=C7+Assumptions!$G${A_DELTA0 + 3}", "0.00%"),
    ]
    for r_, lab, f, fmt in calc:
        _put(wd, f"A{r_}", lab, bold=r_ in (21, 22))
        _put(wd, f"C{r_}", f, fmt, bold=r_ in (21, 22))
    _put(wd, "A23", "Terminal return on new invested capital (0 = Gordon on FCFF; only valid with fade years = 0)")
    _put(wd, "C23", vi.ronic or 0, PCT, font=BLUE)
    _put(wd, "A24", "Associates in bridge (1 = dividend discount, 0 = book value)")
    _put(wd, "C24", 1 if vi.associates_method == "ddm" else 0, "0", font=BLUE)
    _put(wd, "A37", f"Fade years (three-stage DCF, 0-{MAXL}; 0 = two-stage)")
    _put(wd, "C37", vi.fade_years, "0", font=BLUE)
    if notes.get("fade_years"):
        _put(wd, "E37", notes["fade_years"])
    _put(wd, "A38", "Other debt-like items (deducted in bridge)" + (", less a lending arm's borrowings already in costs" if vi.lending_debt else ""))
    _put(wd, "C38", vi.other_debt_like - vi.lending_debt if vi.lending_debt else vi.other_debt_like, MONEY, font=BLUE)
    if vi.lending_debt and notes.get("lending"):
        notes = {**notes, "other_debt_like": notes["lending"]}
    for cell, key in (("E23", "ronic"), ("E24", "associates_method"), ("E38", "other_debt_like")):
        if notes.get(key):
            _put(wd, cell, notes[key])
    fr = _write_fcff(wd, fin, 25, MX, AL, "$C$21", "$C$10")
    assert fr["fcff"] == 33 and fr["per"] == 34 and fr["pv"] == 36
    fcff_rng = f"${firstF}$33:${lastF}$33"
    per_rng = f"${firstF}$34:${lastF}$34"
    ST2 = 93
    st = _write_stage2(wd, ST2, N, f"${lastF}$29", f"${lastF}$33", f"{AL('revenue_growth', T - 1)}", "$C$22",
                       "$C$21", "$C$23", "$C$37", "$C$10", vi.fade_return_floor, vi.fade_return_cap)

    summ = [
        (39, "Sum of PV of FCFF (explicit + fade)", f"=SUM({firstF}36:{lastF}36)+{st['sum_pv']}", MONEY),
        (40, "Final explicit-year FCFF", f"={lastF}33", MONEY),
        (41, "Terminal value (value-driver if RONIC > 0, else Gordon on FCFF)",
         f"=IF(C21<=C22,NA(),IF(C37>0,{st['nopat_end']}*(1+C22)*(1-C22/C23),"
         f"IF(C23>0,{lastF}29*(1+C22)*(1-C22/C23),C40*(1+C22)))/(C21-C22))", MONEY),
        (42, "PV of terminal value", f"=C41/(1+C21)^({N}+C37-0.5*C10)", MONEY),
        (43, "Enterprise value", "=C39+C42", MONEY),
        (44, "Less: total debt incl. leases", "=C16", MONEY),
        (45, "Add: cash + treasury investments (last actual)", f"={MX('cash', H - 1)}+{MX('investments', H - 1)}", MONEY),
        (46, "Net debt (debt - cash - investments)", "=C44-C45", MONEY),
        (47, "Equity value", "=C43-C46+F44-F45-C38", MONEY),
        (48, "Shares outstanding", "=C9", "#,##0.000"),
        (49, "DCF value per share at price date (INR)", "=F48*(1+C14)^C58-C59", "#,##0.00"),
        (50, "Current price (INR)", "=C8", "#,##0.00"),
        (51, "Upside / (downside)", "=C49/C50-1", PCT),
        (52, "Rating", '=IF(C51>=C53,"BUY",IF(C51<=C54,"SELL","HOLD"))', None),
        (55, "Value beyond the explicit forecast (fade + terminal) % of EV", f"=({st['sum_pv']}+C42)/C43", PCT),
        (56, f"Implied EV/EBITDA of value beyond FY{fin.years[-1]} (continuing value at FY{fin.years[-1]} / EBITDA)",
         f"=({st['sum_pv']}+C42)*(1+C21)^{N}/{MX('ebitda', T - 1)}", MULT),
        (57, "Exit-multiple cross-check: value per share (INR)",
         f'=IF(C11>0,(SUM({firstF}36:{lastF}36)+{MX("ebitda", T - 1)}*C11/(1+C21)^{N}-C46+F44-F45-C38)/C9*(1+C14)^C58-C59,"n/a")', "#,##0.00"),
    ]
    for r_, lab, f, fmt in summ:
        _put(wd, f"A{r_}", lab, bold=r_ in (43, 47, 49, 52))
        _put(wd, f"C{r_}", f, fmt, bold=r_ in (43, 47, 49, 52))
    _put(wd, "E55", "Terminal value alone % of EV")
    _put(wd, "F55", "=C42/C43", PCT)
    _put(wd, "E44", "Add: associates (dividend discount or book, per C24)")
    _put(wd, "F44", f"=IF(C24=1,IF(C14>C22,{MX('associate_dividends', H)}/(C14-C22),NA()),"
                    f"{MX('investments_in_associates', H - 1)})", MONEY)
    _put(wd, "E45", "Less: non-controlling interest (book)")
    _put(wd, "F45", f"={MX('minority_interest', H - 1)}", MONEY)
    _put(wd, "E48", "Value per share at valuation date (FY end)")
    _put(wd, "F48", "=C47/C48", "#,##0.00")
    _put(wd, "A53", "Buy threshold (upside >=)")
    _put(wd, "C53", BUY_THRESHOLD, PCT, font=BLUE)
    _put(wd, "A54", "Sell threshold (upside <=)")
    _put(wd, "C54", SELL_THRESHOLD, PCT, font=BLUE)
    _put(wd, "A58", "Years from valuation date to price date")
    _put(wd, "C58", vi.roll_forward_years, "0.000", font=BLUE)
    _put(wd, "A59", "Dividends per share paid since valuation date (INR)")
    _put(wd, "C59", vi.dividends_since_valuation_date, "#,##0.00", font=BLUE)
    if notes.get("roll_forward"):
        _put(wd, "E58", notes["roll_forward"])

    SG = 60
    _put(wd, f"A{SG}", "Sensitivity: DCF value per share (INR). Rows = terminal growth, columns = WACC", bold=True)
    _put(wd, f"A{SG + 1}", "Grid step")
    _put(wd, f"C{SG + 1}", GRID_STEP, "0.00%", font=BLUE)
    hr = SG + 2
    _put(wd, f"B{hr}", "g \\ WACC", font=HDR_FONT, fill=HDR_FILL)
    for k in range(5):
        _put(wd, f"{L(3 + k)}{hr}", f"=$C$21+({k}-2)*$C${SG + 1}", "0.00%", font=HDR_FONT, fill=HDR_FILL)
    for m in range(5):
        rrow = hr + 1 + m
        _put(wd, f"B{rrow}", f"=$C$22+({m}-2)*$C${SG + 1}", "0.00%", font=HDR_FONT, fill=HDR_FILL)
        for k in range(5):
            cc = L(3 + k)
            w_, g_ = f"{cc}${hr}", f"$B{rrow}"
            R0 = 6 + (m * 5 + k) * 3
            _put(wd, f"{cc}{rrow}", f"=Sens!Y{R0}", "#,##0.0")

    # market-implied checks
    _put(wd, "A70", "Market-implied checks (live)", bold=True)
    implied = [
        (71, "Market capitalisation", "=C15", MONEY),
        (72, "Market EV (market cap + net debt - associates + NCI + other debt-like)", "=C15+C46-F44+F45+C38", MONEY),
        (73, f"Market EV / EBITDA, FY{fin.years[H - 1]}A", f"=C72/{MX('ebitda', H - 1)}", MULT),
        (74, f"Market EV / EBITDA, FY{fin.years[H]}E", f"=C72/{MX('ebitda', H)}", MULT),
        (75, f"Market P/E (owners' PAT), FY{fin.years[H - 1]}A", f"=C15/{MX('net_income_owners', H - 1)}", MULT),
        (76, f"Market P/E (owners' PAT), FY{fin.years[H]}E", f"=C15/{MX('net_income_owners', H)}", MULT),
        (77, f"DCF EV / EBITDA, FY{fin.years[H - 1]}A", f"=C43/{MX('ebitda', H - 1)}", MULT),
        (78, f"DCF EV / EBITDA, FY{fin.years[H]}E", f"=C43/{MX('ebitda', H)}", MULT),
        (79, "EV required to justify the current price", "=(C8+C59)/(1+C14)^C58*C9+C46-F44+F45+C38", MONEY),
    ]
    for r_, lab, f, fmt in implied:
        _put(wd, f"A{r_}", lab)
        _put(wd, f"C{r_}", f, fmt)
    ig = (engine_checks or {}).get("implied_g")
    _put(wd, "A80", "Implied terminal growth at current price (engine at export; WACC and associates value held; see Checks)",
         bold=True)
    _put(wd, "C80", ig if ig is not None else "n/a", "0.00%", bold=True)
    if peers is not None:
        _put(wd, "A81", "Peer cross-check: value per share at peer-median EV/EBITDA / P/E (see Comps)")
        _put(wd, "C81", f"=Comps!C{comp_implied_row}", "#,##0.00")
        _put(wd, "D81", f"=Comps!C{comp_implied_row + 1}", "#,##0.00")

    EG = 83
    _put(wd, f"A{EG}", "Exit-multiple method: value per share (INR). Rows = EV/EBITDA exit multiple, columns = WACC", bold=True)
    _put(wd, f"A{EG + 1}", "Multiple step (proportional)")
    _put(wd, f"C{EG + 1}", 0.10, PCT, font=BLUE)
    eh = EG + 2
    _put(wd, f"B{eh}", "Multiple \\ WACC", font=HDR_FONT, fill=HDR_FILL)
    for k in range(5):
        _put(wd, f"{L(3 + k)}{eh}", f"={L(3 + k)}{hr}", "0.00%", font=HDR_FONT, fill=HDR_FILL)
    for m in range(5):
        rrow = eh + 1 + m
        _put(wd, f"B{rrow}", f"=$C$11*(1+({m}-2)*$C${EG + 1})", MULT, font=HDR_FONT, fill=HDR_FILL)
        for k in range(5):
            cc = L(3 + k)
            w_, x_ = f"{cc}${eh}", f"$B{rrow}"
            f = (f'=IF($C$11>0,(SUMPRODUCT({fcff_rng}/(1+{w_})^{per_rng})+Model!${lastF}${mr["ebitda"]}*{x_}/(1+{w_})^{N}'
                 f'-$C$46+$F$44-$F$45-$C$38)/$C$9*(1+$C$14)^$C$58-$C$59,"n/a")')
            _put(wd, f"{cc}{rrow}", f, "#,##0.0")
    wd.column_dimensions["A"].width = 52
    wd.column_dimensions["B"].width = 14
    wd.column_dimensions["E"].width = 40

    # ---------------- Scenario calculation sheets (live) ----------------
    DR0 = max(v for v in mr.values()) + 3
    sd = {k: DR0 + 1 + i for i, k in enumerate(DRIVER_KEYS)}
    FT = DR0 + len(DRIVER_KEYS) + 3
    FS = FT + 14
    scn_out: List[Dict[str, str]] = []
    for idx, (ws, sc) in enumerate(zip(wscn, scenarios)):
        dcol = "CDE"[idx]
        sname = ws.title
        _put(ws, "A1", f"{sc.name} scenario: full live model and DCF (drivers = base + this scenario's deltas)", font=TITLE)
        for lab, cell, src_row in (("Growth delta", "C2", A_DELTA0), ("COGS delta", "F2", A_DELTA0 + 1),
                                   ("WACC delta", "I2", A_DELTA0 + 2), ("TG delta", "L2", A_DELTA0 + 3)):
            _put(ws, f"{L(ws[cell].column - 1)}2", lab)
            _put(ws, cell, f"=Assumptions!${dcol}${src_row}", "0.00%")

        def SD(key, j, _sd=sd):
            return f"{L(3 + j)}{_sd[key]}"

        _write_model(ws, fin, mr, SD, lambda key, j: (f"=Model!{L(3 + j)}{mr[key]}", GREEN))
        _put(ws, f"A{DR0}", "Drivers (base + scenario delta)", font=HDR_FONT, fill=HDR_FILL)
        for key in DRIVER_KEYS:
            lab, fmt = DRIVER_META[key]
            _put(ws, f"A{sd[key]}", lab)
            for t in range(N):
                c = L(3 + H + t)
                base = f"Assumptions!{c}{ab[key]}"
                f = f"={base}+$C$2" if key == "revenue_growth" else (f"={base}+$F$2" if key == "cogs_pct" else f"={base}")
                _put(ws, f"{c}{sd[key]}", f, fmt, fill=FC_FILL)
        MXs = lambda key, j: f"{L(3 + j)}{mr[key]}"
        rows_s = _write_fcff(ws, fin, FT, MXs, SD, f"$C${FS}", "DCF!$C$10")
        pv_rng = f"{firstF}{rows_s['pv']}:{lastF}{rows_s['pv']}"
        fcff_last = f"{lastF}{rows_s['fcff']}"
        st_s = _write_stage2(ws, FS + 12, N, f"${lastF}${rows_s['nopat']}", f"${lastF}${rows_s['fcff']}",
                             f"${lastF}${sd['revenue_growth']}", f"$C${FS + 1}", f"$C${FS}", "DCF!$C$23",
                             "DCF!$C$37", "DCF!$C$10", vi.fade_return_floor, vi.fade_return_cap)
        sumrows = [
            ("WACC used", f"=DCF!$C$19+$I$2", "0.00%"),
            ("Terminal growth used", f"=DCF!$C$7+$L$2", "0.00%"),
            ("Sum of PV of FCFF (explicit + fade)", f"=SUM({pv_rng})+{st_s['sum_pv']}", MONEY),
            ("Terminal value", f"=IF(C{FS}<=C{FS + 1},NA(),IF(DCF!$C$37>0,{st_s['nopat_end']}*(1+C{FS + 1})"
                               f"*(1-C{FS + 1}/DCF!$C$23),IF(DCF!$C$23>0,{lastF}{rows_s['nopat']}*(1+C{FS + 1})"
                               f"*(1-C{FS + 1}/DCF!$C$23),{fcff_last}*(1+C{FS + 1})))/(C{FS}-C{FS + 1}))", MONEY),
            ("PV of terminal value", f"=C{FS + 3}/(1+C{FS})^({N}+DCF!$C$37-0.5*DCF!$C$10)", MONEY),
            ("Enterprise value", f"=C{FS + 2}+C{FS + 4}", MONEY),
            ("Equity value", f"=C{FS + 5}-DCF!$C$46+IF(DCF!$C$24=1,{firstF}{mr['associate_dividends']}/(DCF!$C$14-C{FS + 1}),"
                             f"Model!{lastH}{mr['investments_in_associates']})-DCF!$F$45-DCF!$C$38", MONEY),
            ("Value per share at price date (INR)", f"=C{FS + 6}/DCF!$C$9*(1+DCF!$C$14)^DCF!$C$58-DCF!$C$59", "#,##0.00"),
            ("Upside / (downside)", f"=C{FS + 7}/DCF!$C$8-1", PCT),
            ("Rating", f'=IF(C{FS + 8}>=DCF!$C$53,"BUY",IF(C{FS + 8}<=DCF!$C$54,"SELL","HOLD"))', None),
        ]
        for i, (lab, f, fmt) in enumerate(sumrows):
            _put(ws, f"A{FS + i}", lab, bold=i in (5, 7, 9))
            _put(ws, f"C{FS + i}", f, fmt, bold=i in (5, 7, 9))
        scn_out.append({"wacc": f"{sname}!C{FS}", "g": f"{sname}!C{FS + 1}", "ev": f"{sname}!C{FS + 5}",
                        "vps": f"{sname}!C{FS + 7}", "up": f"{sname}!C{FS + 8}", "rating": f"{sname}!C{FS + 9}",
                        "bal": f"{sname}!C{mr['balance_check']}:{lastF}{mr['balance_check']}"})

    # ---------------- Scenarios summary (live) ----------------
    _put(wsn, "A1", "Scenario valuation summary (live)", font=TITLE)
    _put(wsn, "A2", "Each scenario is a full model + DCF on its own sheet (Scn_Base / Scn_Bull / Scn_Bear). "
                    "Change any input and this table updates.")
    heads = ["Scenario", "Probability", "Growth delta", "COGS % delta", "WACC delta", "TG delta",
             "WACC used", "EV", "Value/share (INR)", "Upside", "Rating"]
    for col, txt in zip("ABCDEFGHIJK", heads):
        _put(wsn, f"{col}4", txt, font=HDR_FONT, fill=HDR_FILL)
    for i, (sc, o) in enumerate(zip(scenarios, scn_out)):
        r_ = 5 + i
        dcol = "CDE"[i]
        vals = [(f"=Assumptions!{dcol}5", None), (f"=Assumptions!{dcol}10", PCT),
                (f"=Assumptions!{dcol}{A_DELTA0}", "0.00%"), (f"=Assumptions!{dcol}{A_DELTA0 + 1}", "0.00%"),
                (f"=Assumptions!{dcol}{A_DELTA0 + 2}", "0.00%"), (f"=Assumptions!{dcol}{A_DELTA0 + 3}", "0.00%"),
                (f"={o['wacc']}", "0.00%"), (f"={o['ev']}", MONEY), (f"={o['vps']}", "#,##0.00"),
                (f"={o['up']}", PCT), (f"={o['rating']}", None)]
        for col, (v, fm) in zip("ABCDEFGHIJK", vals):
            _put(wsn, f"{col}{r_}", v, fm)
    _put(wsn, "A9", "Probability-weighted value per share (INR)", bold=True)
    _put(wsn, "I9", "=SUMPRODUCT(B5:B7,I5:I7)", "#,##0.00", bold=True)
    _put(wsn, "A10", "Probability-weighted upside / (downside)", bold=True)
    _put(wsn, "I10", "=I9/DCF!C8-1", PCT, bold=True)
    _put(wsn, "A11", "Probability-weighted rating", bold=True)
    _put(wsn, "I11", '=IF(I10>=DCF!C53,"BUY",IF(I10<=DCF!C54,"SELL","HOLD"))', bold=True)
    _put(wsn, "A12", "Scenario currently shown on Model / DCF sheets")
    _put(wsn, "I12", f"=Assumptions!D{A_SW}")

    if engine_checks:
        r0 = 15
        _put(wsn, f"A{r0}", "Engine-computed cross-checks (static: calculated by the Python engine at export; "
                            "each cell re-runs the full model, which a single live sheet cannot do)", bold=True)
        og = engine_checks.get("operating_grid")
        if og:
            _put(wsn, f"A{r0 + 1}", "Value per share (INR): columns = revenue growth delta (all years), rows = COGS % delta (all years)")
            _put(wsn, f"B{r0 + 2}", "COGS \\ growth", font=HDR_FONT, fill=HDR_FILL)
            for k, gd in enumerate(og["growth_deltas"]):
                _put(wsn, f"{L(3 + k)}{r0 + 2}", gd, "+0.0%;-0.0%;0.0%", font=HDR_FONT, fill=HDR_FILL)
            for m, cd in enumerate(og["cogs_deltas"]):
                _put(wsn, f"B{r0 + 3 + m}", cd, "+0.0%;-0.0%;0.0%", font=HDR_FONT, fill=HDR_FILL)
                for k in range(len(og["growth_deltas"])):
                    _put(wsn, f"{L(3 + k)}{r0 + 3 + m}", og["grid"][m][k], "#,##0.0")
        r1 = r0 + 9
        lines = [("Implied WACC at current price (terminal growth, cost of equity and associates value held)",
                  engine_checks.get("implied_wacc"), "0.00%"),
                 (f"Implied constant revenue growth for {engine_checks.get('cagr_years', 10)} years at current price "
                  "(final-year margins held, then terminal growth)", engine_checks.get("implied_cagr"), "0.0%")]
        for i, (lab, v, fm) in enumerate(lines):
            _put(wsn, f"A{r1 + i}", lab)
            _put(wsn, f"I{r1 + i}", v if v is not None else "n/a", fm)
    wsn.column_dimensions["A"].width = 46
    for col in "BCDEFGHIJK":
        wsn.column_dimensions[col].width = 14

    # ---------------- Sens (live helper for the WACC x g grid) ----------------
    _put(wsens, "A1", "Sensitivity helper: one full three-stage valuation per WACC / terminal-growth pair (feeds DCF grid)",
         font=TITLE)
    _put(wsens, "A3", "Row pairs: fade-stage NOPAT (first row) and PV of fade-stage FCFF (second row), columns D-R = fade years 1-15.")
    for col, txt in zip("TUVWXY", ["WACC", "g", "PV fade", "Terminal value", "PV terminal", "Value/share"]):
        _put(wsens, f"{col}5", txt, font=HDR_FONT, fill=HDR_FILL)
    gs_live = f"{AL('revenue_growth', T - 1).replace('!', '!$').replace(lastF, lastF + '$', 1)}"
    gs_live = f"Assumptions!${lastF}${al['revenue_growth']}"
    for m in range(5):
        for k in range(5):
            R0 = 6 + (m * 5 + k) * 3
            wcell, gcell = f"$T{R0}", f"$U{R0}"
            _put(wsens, f"A{R0}", f"g row {m + 1}, WACC col {k + 1}: NOPAT")
            _put(wsens, f"A{R0 + 1}", "PV of FCFF")
            _put(wsens, f"T{R0}", f"=DCF!{L(3 + k)}$62", "0.00%")
            _put(wsens, f"U{R0}", f"=DCF!$B${63 + m}", "0.00%")
            for s_ in range(1, MAXL + 1):
                X = L(3 + s_)
                gs_expr = f"({gs_live}+({gcell}-{gs_live})*{s_}/DCF!$C$37)"
                prev = f"DCF!${lastF}$29" if s_ == 1 else f"{L(2 + s_)}{R0}"
                _put(wsens, f"{X}{R0}", f"=IF({s_}<=DCF!$C$37,{prev}*(1+{gs_expr}),0)", MONEY)
                dcol = L(2 + s_)
                _put(wsens, f"{X}{R0 + 1}", f"=IF({s_}<=DCF!$C$37,{X}{R0}*(1-{gs_expr}/DCF!{dcol}${st['ronic_row']})"
                                            f"/(1+{wcell})^DCF!{dcol}${st['period_row']},0)", MONEY)
            _put(wsens, f"V{R0}", f"=SUM(D{R0 + 1}:{L(3 + MAXL)}{R0 + 1})", MONEY)
            _put(wsens, f"W{R0}", f"=IF({wcell}<={gcell},NA(),IF(DCF!$C$37>0,INDEX(D{R0}:{L(3 + MAXL)}{R0},1,DCF!$C$37)"
                                  f"*(1+{gcell})*(1-{gcell}/DCF!$C$23),IF(DCF!$C$23>0,DCF!${lastF}$29*(1+{gcell})"
                                  f"*(1-{gcell}/DCF!$C$23),DCF!${lastF}$33*(1+{gcell})))/({wcell}-{gcell}))", MONEY)
            _put(wsens, f"X{R0}", f"=W{R0}/(1+{wcell})^({N}+DCF!$C$37-0.5*DCF!$C$10)", MONEY)
            assoc_g = (f"IF(DCF!$C$24=1,Model!${firstF}${mr['associate_dividends']}/(DCF!$C$14-{gcell}),"
                       f"Model!${lastH}${mr['investments_in_associates']})")
            _put(wsens, f"Y{R0}", f'=IF({wcell}<={gcell},"n/a",(SUMPRODUCT(DCF!{fcff_rng}/(1+{wcell})^DCF!{per_rng})'
                                  f"+V{R0}+X{R0}-DCF!$C$46+{assoc_g}-DCF!$F$45-DCF!$C$38)/DCF!$C$9"
                                  f"*(1+DCF!$C$14)^DCF!$C$58-DCF!$C$59)", "#,##0.0")
    wsens.column_dimensions["A"].width = 30

    # ---------------- Segments (revenue build) ----------------
    if wseg is not None:
        _put(wseg, "A1", "Segment revenue build (drives revenue growth on the Assumptions sheet)", font=TITLE)
        _put(wseg, "A2", segments.source)
        _put(wseg, "A3", "Base case. Scenario growth deltas are applied on top of this (Assumptions live rows and Scn_* sheets).")
        _year_header(wseg, 4, fin, "Net sales by business (INR crore)")
        _put(wseg, f"{NOTE_COL}4", "Basis / source", font=HDR_FONT, fill=HDR_FILL)
        for nm in segments.names:
            rws = seg_rows[nm]
            for col in range(1, 3 + T):
                wseg.cell(row=rws["header"], column=col).fill = SEC_FILL
            _put(wseg, f"A{rws['header']}", nm, bold=True, fill=SEC_FILL)
            if segments.notes.get(nm):
                _put(wseg, f"{NOTE_COL}{rws['header']}", segments.notes[nm], wrap=True)
                wseg.row_dimensions[rws["header"]].height = 60
            gi = segments.inputs[nm]
            if segments.kinds[nm] == "volume_price":
                _put(wseg, f"A{rws['volume']}", "  Volume growth")
                _put(wseg, f"A{rws['price_mix']}", "  Price / mix")
                _put(wseg, f"A{rws['growth']}", "  Value growth")
            else:
                _put(wseg, f"A{rws['growth']}", "  Growth")
            _put(wseg, f"A{rws['sales']}", "  Net sales")
            for j, y in enumerate(fin.years[:H]):
                if y in segments.history[nm]:
                    _put(wseg, f"{L(3 + j)}{rws['sales']}", segments.history[nm][y], MONEY, font=BLUE)
                    if (y - 1) in segments.history[nm]:
                        _put(wseg, f"{L(3 + j)}{rws['growth']}", f"={L(3 + j)}{rws['sales']}/{L(2 + j)}{rws['sales']}-1", PCT)
            for t in range(N):
                c, pc = L(3 + H + t), L(2 + H + t)
                if segments.kinds[nm] == "volume_price":
                    _put(wseg, f"{c}{rws['volume']}", gi["volume"][t], PCT, font=BLUE, fill=FC_FILL)
                    _put(wseg, f"{c}{rws['price_mix']}", gi["price_mix"][t], PCT, font=BLUE, fill=FC_FILL)
                    _put(wseg, f"{c}{rws['growth']}", f"=(1+{c}{rws['volume']})*(1+{c}{rws['price_mix']})-1", PCT, fill=FC_FILL)
                else:
                    _put(wseg, f"{c}{rws['growth']}", gi["growth"][t], PCT, font=BLUE, fill=FC_FILL)
                _put(wseg, f"{c}{rws['sales']}", f"={pc}{rws['sales']}*(1+{c}{rws['growth']})", MONEY, fill=FC_FILL)
        _put(wseg, f"A{seg_tot['net_sales']}", "Total net sales (sale of products and services)", bold=True)
        _put(wseg, f"A{seg_tot['oor_pct']}", "Other operating revenue % of net sales")
        _put(wseg, f"A{seg_tot['oor']}", "Other operating revenue")
        _put(wseg, f"A{seg_tot['revenue']}", "Revenue from operations", bold=True)
        _put(wseg, f"A{seg_tot['growth']}", "Revenue growth (feeds Assumptions)", bold=True)
        for j in range(T):
            c = L(3 + j)
            have = j >= H or all(fin.years[j] in segments.history[nm] for nm in segments.names)
            if not have:
                continue
            _put(wseg, f"{c}{seg_tot['net_sales']}", "=" + "+".join(f"{c}{seg_rows[nm]['sales']}" for nm in segments.names),
                 MONEY, bold=True, fill=FC_FILL if j >= H else None)
            if j < H:
                _put(wseg, f"{c}{seg_tot['revenue']}", f"={MX('revenue', j)}", MONEY, font=GREEN, bold=True)
                _put(wseg, f"{c}{seg_tot['oor']}", f"={c}{seg_tot['revenue']}-{c}{seg_tot['net_sales']}", MONEY)
                _put(wseg, f"{c}{seg_tot['oor_pct']}", f"={c}{seg_tot['oor']}/{c}{seg_tot['net_sales']}", "0.00%")
            else:
                pc = L(2 + j)
                _put(wseg, f"{c}{seg_tot['oor_pct']}", segments.other_operating_pct[j - H], "0.00%", font=BLUE, fill=FC_FILL)
                _put(wseg, f"{c}{seg_tot['oor']}", f"={c}{seg_tot['net_sales']}*{c}{seg_tot['oor_pct']}", MONEY, fill=FC_FILL)
                _put(wseg, f"{c}{seg_tot['revenue']}", f"={c}{seg_tot['net_sales']}+{c}{seg_tot['oor']}", MONEY, bold=True, fill=FC_FILL)
                prev_rev = f"{MX('revenue', H - 1)}" if j == H else f"{pc}{seg_tot['revenue']}"
                _put(wseg, f"{c}{seg_tot['growth']}", f"={c}{seg_tot['revenue']}/{prev_rev}-1", PCT, bold=True, fill=FC_FILL)
        if segments.h1_check:
            hc = segments.h1_check
            r_ = seg_tot["growth"] + 2
            c1, cb = L(3 + H), L(2 + H)
            _put(wseg, f"A{r_}", "Half-year cross-check of the first forecast year", bold=True)
            _put(wseg, f"A{r_ + 1}", hc["label"])
            _put(wseg, f"{c1}{r_ + 1}", hc["h1_actual"], MONEY, font=BLUE)
            _put(wseg, f"A{r_ + 2}", "H1 growth reported")
            _put(wseg, f"{c1}{r_ + 2}", hc["h1_growth"], PCT, font=BLUE)
            _put(wseg, f"A{r_ + 3}", "Implied H2 net sales of the forecast year")
            _put(wseg, f"{c1}{r_ + 3}", f"={c1}{seg_tot['net_sales']}-{c1}{r_ + 1}", MONEY)
            _put(wseg, f"A{r_ + 4}", "Implied H2 growth (vs prior-year H2 = prior-year net sales - H1 / (1 + H1 growth))")
            _put(wseg, f"{c1}{r_ + 4}", f"={c1}{r_ + 3}/({cb}{seg_tot['net_sales']}-{c1}{r_ + 1}/(1+{c1}{r_ + 2}))-1", PCT)
        wseg.column_dimensions["A"].width = 48
        for j in range(T):
            wseg.column_dimensions[L(3 + j)].width = 12
        wseg.column_dimensions[NOTE_COL].width = 95

    # ---------------- Comps (peer multiples) ----------------
    if wcomp is not None:
        pl = peers["peers"]
        _put(wcomp, "A1", "Comparable companies: trailing multiples (FY" + str(fin.years[H - 1]) + " filings, current prices)", font=TITLE)
        _put(wcomp, "A2", " ".join(peers["method_notes"]))
        _put(wcomp, "A3", "Tax rate used to normalise exceptional items")
        _put(wcomp, "C3", peers["statutory_tax_rate_for_normalisation"], "0.00%", font=BLUE)
        in_heads = ["Company", "In median (1/0)", "Revenue", "Revenue prior year", "Costs (excl. D&A)", "Owners' PAT",
                    "Exceptional charge (+) / gain (-)", "Owners' equity", "NCI", "Borrowings", "Leases",
                    "Cash + investments", "Shares (cr)", "Price (INR)", "Market cap override", "Beta (3Y; LTM if none)", "Source"]
        for i, h in enumerate(in_heads):
            _put(wcomp, f"{L(1 + i)}{comp_in0 - 1}", h, font=HDR_FONT, fill=HDR_FILL)
        for i, pp in enumerate(pl):
            r_ = comp_in0 + i
            vals = [pp["name"], 1 if pp["include_in_median"] else 0, pp["revenue"], pp.get("revenue_prior"),
                    pp["cogs_and_opex"], pp["owners_pat"], pp["exceptional_charge"], pp["equity_owners"], pp["nci"],
                    pp["debt"], pp["leases"], pp["cash_and_investments"], pp.get("shares_cr"), pp["price"],
                    pp.get("market_cap_override"), pp.get("beta_3y") or pp.get("beta_ltm"), pp["source"] + (" | " + pp["notes"] if pp.get("notes") else "")]
            for c_i, v in enumerate(vals):
                fm = MONEY if 2 <= c_i <= 11 or c_i == 14 else ("0.000" if c_i == 12 else ("#,##0.00" if c_i == 13 else ("0.00" if c_i == 15 else None)))
                _put(wcomp, f"{L(1 + c_i)}{r_}", v, fm, font=BLUE if c_i > 0 else BLACK)
        m_heads = ["Company", "Revenue", "EBITDA", "Normalised owners' PAT", "Market cap", "EV", "EV/EBITDA",
                   "EV/Sales", "P/E", "P/B", "EBITDA margin", "ROE", "Revenue growth"]
        for i, h in enumerate(m_heads):
            _put(wcomp, f"{L(1 + i)}{comp_m0}", h, font=HDR_FONT, fill=HDR_FILL)
        # subject row (links to the model)
        sr = comp_m0 + 1
        tx = "$C$3"
        subj = [name, f"={MX('revenue', H - 1)}", f"={MX('ebitda', H - 1)}",
                f"={MX('net_income_owners', H - 1)}+{MX('exceptional_items', H - 1)}*(1-{tx})", "=DCF!C15",
                f"=DCF!C15+DCF!C16-DCF!C45-DCF!F44+DCF!F45+DCF!C38"]
        for c_i, v in enumerate(subj):
            _put(wcomp, f"{L(1 + c_i)}{sr}", v, MONEY if c_i else None, bold=True)
        comp_peer_rows = []
        for i, pp in enumerate(pl):
            r_ = sr + 1 + i
            ir = comp_in0 + i
            comp_peer_rows.append(r_)
            _put(wcomp, f"A{r_}", f"=A{ir}")
            _put(wcomp, f"B{r_}", f"=C{ir}", MONEY)
            _put(wcomp, f"C{r_}", f"=C{ir}-E{ir}", MONEY)
            _put(wcomp, f"D{r_}", f"=F{ir}+G{ir}*(1-{tx})", MONEY)
            _put(wcomp, f"E{r_}", f'=IF(O{ir}>0,O{ir},N{ir}*M{ir})', MONEY)
            _put(wcomp, f"F{r_}", f"=E{r_}+J{ir}+K{ir}-L{ir}+I{ir}", MONEY)
        for r_ in [sr] + comp_peer_rows:
            ir = comp_in0 + (r_ - sr - 1) if r_ != sr else None
            _put(wcomp, f"G{r_}", f"=F{r_}/C{r_}", MULT)
            _put(wcomp, f"H{r_}", f"=F{r_}/B{r_}", "0.00x" if False else MULT)
            _put(wcomp, f"I{r_}", f"=E{r_}/D{r_}", MULT)
            eq = f"({MX('equity', H - 1)}-{MX('minority_interest', H - 1)})" if r_ == sr else f"H{ir}"
            _put(wcomp, f"J{r_}", f"=E{r_}/{eq}", PBX)
            _put(wcomp, f"K{r_}", f"=C{r_}/B{r_}", PCT)
            _put(wcomp, f"L{r_}", f"=D{r_}/{eq}", PCT)
            if r_ == sr:
                _put(wcomp, f"M{r_}", f"={MX('revenue', H - 1)}/{MX('revenue', H - 2)}-1", PCT)
            else:
                _put(wcomp, f"M{r_}", f'=IF(D{ir}>0,C{ir}/D{ir}-1,"n/a")', PCT)
        inc_rows = [comp_peer_rows[i] for i, pp in enumerate(pl) if pp["include_in_median"]]
        mr_ = comp_peer_rows[-1] + 2
        _put(wcomp, f"A{mr_}", "Peer median (included peers)", bold=True)
        for col in "GHIJKL":
            fm = PCT if col in "KL" else (PBX if col == "J" else MULT)
            _put(wcomp, f"{col}{mr_}", "=MEDIAN(" + ",".join(f"{col}{r}" for r in inc_rows) + ")", fm, bold=True)
        _put(wcomp, f"A{mr_ + 1}", f"{name} premium / (discount) to peer median")
        for col in "GHIJ":
            _put(wcomp, f"{col}{mr_ + 1}", f"={col}{sr}/{col}{mr_}-1", PCT)
        _put(wcomp, f"A{mr_ + 2}", "Excluded from the median: rows with 'In median' = 0 (see Source notes).")
        assert comp_implied_row == mr_ + 4, (comp_implied_row, mr_)
        ir0 = comp_implied_row
        bridge = "(DCF!C16-DCF!C45-DCF!F44+DCF!F45+DCF!C38)"
        _put(wcomp, f"A{ir0 - 1}", f"{name}: value per share at peer-median multiples (today's balance-sheet bridge)", bold=True)
        _put(wcomp, f"A{ir0}", "At peer-median EV/EBITDA")
        _put(wcomp, f"C{ir0}", f"=(G{mr_}*C{sr}-{bridge})/DCF!C9", "#,##0.00")
        _put(wcomp, f"A{ir0 + 1}", "At peer-median P/E (normalised owners' PAT)")
        _put(wcomp, f"C{ir0 + 1}", f"=I{mr_}*D{sr}/DCF!C9", "#,##0.00")
        _put(wcomp, f"A{ir0 + 2}", "At peer-median P/B")
        _put(wcomp, f"C{ir0 + 2}", f"=J{mr_}*({MX('equity', H - 1)}-{MX('minority_interest', H - 1)})/DCF!C9", "#,##0.00")
        _put(wcomp, f"A{ir0 + 3}", "DCF value per share (for comparison)")
        _put(wcomp, f"C{ir0 + 3}", "=DCF!C49", "#,##0.00")
        _put(wcomp, f"A{ir0 + 4}", "Current price")
        _put(wcomp, f"C{ir0 + 4}", "=DCF!C8", "#,##0.00")
        br = ir0 + 6
        betas = [comp_in0 + i for i, pp in enumerate(pl) if pp["include_in_median"] and (pp.get("beta_3y") or pp.get("beta_ltm"))]
        _put(wcomp, f"A{br}", "Beta cross-check: median beta of included peers (3-year; LTM where no 3-year)")
        _put(wcomp, f"C{br}", "=MEDIAN(" + ",".join(f"P{r}" for r in betas) + ")", "0.00")
        _put(wcomp, f"A{br + 1}", "Blume-adjusted (0.67 x raw + 0.33)")
        _put(wcomp, f"C{br + 1}", f"=0.67*C{br}+0.33", "0.00")
        _put(wcomp, f"A{br + 2}", "Beta used in the cost of equity (DCF)")
        _put(wcomp, f"C{br + 2}", "=DCF!C4", "0.00")
        _put(wcomp, f"A{br + 3}", "Cost of equity at peer beta")
        _put(wcomp, f"C{br + 3}", f"=DCF!C3+C{br + 1}*DCF!C5", PCT)
        rr0 = br + 5
        _put(wcomp, f"A{rr0}", "Range across included peers (with only a few peers, the median is a single company)", bold=True)
        _put(wcomp, f"C{rr0}", "Min", font=HDR_FONT, fill=HDR_FILL)
        _put(wcomp, f"D{rr0}", "Max", font=HDR_FONT, fill=HDR_FILL)
        _put(wcomp, f"E{rr0}", "Value/share at min", font=HDR_FONT, fill=HDR_FILL)
        _put(wcomp, f"F{rr0}", "Value/share at max", font=HDR_FONT, fill=HDR_FILL)
        for i, (lab, col, kind) in enumerate((("EV/EBITDA", "G", "ev"), ("P/E", "I", "pe"), ("P/B", "J", "pb"))):
            r_ = rr0 + 1 + i
            rng = ",".join(f"{col}{r}" for r in inc_rows)
            _put(wcomp, f"A{r_}", lab)
            _put(wcomp, f"C{r_}", f"=MIN({rng})", PBX if col == "J" else MULT)
            _put(wcomp, f"D{r_}", f"=MAX({rng})", PBX if col == "J" else MULT)
            for vc, mc in (("E", "C"), ("F", "D")):
                if kind == "ev":
                    f = f"=({mc}{r_}*C{sr}-{bridge})/DCF!C9"
                elif kind == "pe":
                    f = f"={mc}{r_}*D{sr}/DCF!C9"
                else:
                    f = f"={mc}{r_}*({MX('equity', H - 1)}-{MX('minority_interest', H - 1)})/DCF!C9"
                _put(wcomp, f"{vc}{r_}", f, "#,##0.00")
        wcomp.column_dimensions["A"].width = 44
        for col in "BCDEFGHIJKLMNOP":
            wcomp.column_dimensions[col].width = 13

    # ---------------- Ratios ----------------
    _put(wr, "A1", "Financial ratios (formulas on Model)", font=TITLE)
    _year_header(wr, 3, fin, "Ratio")

    def ratio_rows():
        def cur_assets(j):
            return f"({MX('cash', j)}+{MX('receivables', j)}+{MX('inventory', j)}+{MX('other_current_assets', j)})"

        def cur_liab(j):
            return f"({MX('payables', j)}+{MX('other_current_liabilities', j)}+{MX('short_term_debt', j)})"

        def avg(key, j):
            return f"AVERAGE({MX(key, j)},{MX(key, j - 1)})"
        return [
            ("Revenue growth", PCT, lambda j: f"={MX('revenue', j)}/{MX('revenue', j - 1)}-1" if j else None),
            ("Gross margin", PCT, lambda j: f"=({MX('revenue', j)}-{MX('cogs', j)})/{MX('revenue', j)}"),
            ("EBITDA margin", PCT, lambda j: f"={MX('ebitda', j)}/{MX('revenue', j)}"),
            ("EBIT margin", PCT, lambda j: f"={MX('ebit', j)}/{MX('revenue', j)}"),
            ("Net margin", PCT, lambda j: f"={MX('net_income', j)}/{MX('revenue', j)}"),
            ("ROE (on average equity)", PCT, lambda j: f"={MX('net_income', j)}/{avg('equity', j)}" if j else None),
            ("ROA (on average assets)", PCT, lambda j: f"={MX('net_income', j)}/{avg('total_assets', j)}" if j else None),
            ("ROCE (EBIT / (equity + debt))", PCT, lambda j: f"={MX('ebit', j)}/({MX('equity', j)}+{MX('total_debt', j)})"),
            ("Current ratio", "0.00", lambda j: f"={cur_assets(j)}/{cur_liab(j)}"),
            ("Quick ratio", "0.00", lambda j: f"=({cur_assets(j)}-{MX('inventory', j)})/{cur_liab(j)}"),
            ("Debt / equity", "0.00", lambda j: f"={MX('total_debt', j)}/{MX('equity', j)}"),
            ("Net debt / EBITDA", "0.00", lambda j: f"=({MX('total_debt', j)}-{MX('cash', j)}-{MX('investments', j)})/{MX('ebitda', j)}"),
            ("Interest coverage (EBIT / interest)", MULT,
             lambda j: f'=IFERROR({MX("ebit", j)}/{MX("interest_expense", j)},"n/a")'),
            ("Asset turnover (on average assets)", "0.00", lambda j: f"={MX('revenue', j)}/{avg('total_assets', j)}" if j else None),
            ("Receivable days", DAYSF, lambda j: f"={MX('receivables', j)}*365/{MX('revenue', j)}"),
            ("Inventory days", DAYSF, lambda j: f"={MX('inventory', j)}*365/{MX('cogs', j)}"),
            ("Payable days", DAYSF, lambda j: f"={MX('payables', j)}*365/{MX('cogs', j)}"),
            ("Cash conversion cycle (days)", DAYSF,
             lambda j: f"={MX('receivables', j)}*365/{MX('revenue', j)}+{MX('inventory', j)}*365/{MX('cogs', j)}-{MX('payables', j)}*365/{MX('cogs', j)}"),
            ("FCF margin ((CFO - capex) / revenue)", PCT,
             lambda j: f"=({MX('cfo', j)}-{MX('capex', j)})/{MX('revenue', j)}" if j else None),
        ]
    for i, (lab, fmt, fn) in enumerate(ratio_rows()):
        r_ = 4 + i
        _put(wr, f"A{r_}", lab)
        for j in range(T):
            f = fn(j)
            if f:
                _put(wr, f"{L(3 + j)}{r_}", f, fmt, fill=FC_FILL if j >= H else None)
    wr.column_dimensions["A"].width = 42
    for j in range(T):
        wr.column_dimensions[L(3 + j)].width = 13

    # ---------------- Checks ----------------
    _put(wc, "A1", "Model integrity checks", font=TITLE)
    _put(wc, "A2", "Tolerance (absolute)")
    _put(wc, "B2", 0.5, "0.00", font=BLUE)
    first_c, last_c = L(3), L(2 + T)
    checks = [
        ("Balance sheet balances (all years, Model)",
         f'=IF(SUMPRODUCT(ABS(Model!{first_c}{mr["balance_check"]}:{last_c}{mr["balance_check"]}))<$B$2*{T},"OK","ERROR")'),
        ("Historical cash reconciles to cash flow statement",
         (f'=IF(SUMPRODUCT(ABS(Model!{L(4)}{mr["cash_recon"]}:{lastH}{mr["cash_recon"]}))<$B$2*{max(H - 1, 1)},"OK","ERROR")'
          if H > 1 else '="OK"')),
    ]
    if tie_rows:
        rng = f"Reported!C{tie_rows[0]}:{lastH}{tie_rows[-1]}"
        checks.append((f"Historicals tie out to reported totals ({len(tie_rows)} tie-outs x {H} years, tolerance {TIE_TOL})",
                       f'=IF(SUMPRODUCT(--(ABS({rng})>{TIE_TOL}))=0,"OK","ERROR")'))
    checks += [
        ("Balance sheet balances in every scenario sheet",
         "=IF(" + "+".join(f"SUMPRODUCT(ABS({o['bal']}))" for o in scn_out) + f'<$B$2*{3 * T},"OK","ERROR")'),
        ("Scenario probabilities sum to 100%", '=IF(ABS(SUM(Assumptions!C10:E10)-1)<0.0001,"OK","ERROR")'),
        ("Scenario ordering: Bear <= Base <= Bull", '=IF(AND(Scenarios!I7<=Scenarios!I5,Scenarios!I5<=Scenarios!I6),"OK","WARN")'),
        ("Long-term debt never negative (forecast)",
         f'=IF(MIN(Model!{firstF}{mr["long_term_debt"]}:{lastF}{mr["long_term_debt"]})>=0,"OK","ERROR")'),
        ("WACC exceeds terminal growth (active and all scenarios)",
         "=IF(AND(DCF!C21>DCF!C22," + ",".join(f"{o['wacc']}>{o['g']}" for o in scn_out) + '),"OK","ERROR")'),
        ("Cash never negative (forecast)",
         f'=IF(MIN(Model!{firstF}{mr["cash"]}:{lastF}{mr["cash"]})>=0,"OK","WARN")'),
        ("Final-year capex >= depreciation",
         f'=IF(Model!{lastF}{mr["capex"]}>=Model!{lastF}{mr["depreciation"]},"OK","WARN")'),
        ("Value beyond the explicit forecast <= 75% of EV", '=IF(DCF!C55<=0.75,"OK","WARN")'),
        ("Final-year growth >= terminal growth", f'=IF({AL("revenue_growth", T - 1)}>=DCF!C22,"OK","WARN")'),
        ("Terminal growth <= risk-free rate used in cost of equity", '=IF(DCF!C22<=DCF!C3,"OK","WARN")'),
        ("Terminal growth <= 6%", '=IF(DCF!C22<=0.06,"OK","WARN")'),
        ("RONIC above WACC (value-driver terminal value)", '=IF(DCF!C23=0,"OK",IF(DCF!C23>DCF!C21,"OK","WARN"))'),
        ("FCFF positive in every forecast year (active scenario)", f'=IF(MIN(DCF!{firstF}33:{lastF}33)>=0,"OK","WARN")'),
        ("Cash never negative in any scenario sheet",
         "=IF(AND(" + ",".join(f"MIN({sn}!{firstF}{mr['cash']}:{lastF}{mr['cash']})>=0" for sn in SCN_SHEETS)
         + '),"OK","WARN")'),
        ("Cost of equity above terminal growth (associates dividend discount)", '=IF(DCF!C14>DCF!C22,"OK","ERROR")'),
        ("Scenario switch is 1, 2 or 3", f'=IF(OR(Assumptions!C{A_SW}=1,Assumptions!C{A_SW}=2,Assumptions!C{A_SW}=3),"OK","ERROR")'),
    ]
    checks += [
        (f"Fade years between 0 and {MAXL}", f'=IF(AND(DCF!C37>=0,DCF!C37<={MAXL},DCF!C37=INT(DCF!C37)),"OK","ERROR")'),
        ("A fade stage has a terminal RONIC", '=IF(OR(DCF!C37=0,DCF!C23>0),"OK","ERROR")'),
        ("Return on new capital at start of fade is positive", f'=IF(OR(DCF!C37=0,DCF!{st["ronic_start"]}>0),"OK","WARN")'),
    ]
    if engine_checks and engine_checks.get("operating_grid"):
        px = engine_checks.get("price_at_export")
        checks.append(("Engine-computed figures are current (grid centre = live Base value; price unchanged since export)",
                       '=IF(AND(ABS(Scenarios!E20-Scn_Base!C' + str(FS + 7) + ')<0.01'
                       + (f",ABS(DCF!C8-{px})<0.000001" if px is not None else "") + '),"OK","WARN")'))
    checks = [(lab, "=IFERROR(" + f[1:] + ',"ERROR")') for lab, f in checks]
    _put(wc, "A4", "Check", font=HDR_FONT, fill=HDR_FILL)
    _put(wc, "B4", "Status", font=HDR_FONT, fill=HDR_FILL)
    for i, (lab, f) in enumerate(checks):
        _put(wc, f"A{5 + i}", lab)
        _put(wc, f"B{5 + i}", f)
    end = 4 + len(checks)
    _put(wc, f"A{end + 2}", "Errors / warnings")
    n_err = f'(COUNTIF(B5:B{end},"ERROR")+SUMPRODUCT(--ISERROR(B5:B{end})))'
    _put(wc, f"B{end + 2}", f'={n_err}&" / "&COUNTIF(B5:B{end},"WARN")')
    _put(wc, f"A{end + 3}", "Overall", bold=True)
    _put(wc, f"B{end + 3}", f'=IFERROR(IF({n_err}>0,"ERRORS PRESENT",IF(COUNTIF(B5:B{end},"WARN")>0,'
                            f'"PASS WITH WARNINGS","ALL CHECKS PASS")),"ERRORS PRESENT")', bold=True)
    wc.column_dimensions["A"].width = 75
    wc.column_dimensions["B"].width = 24
    _put(cover, "A13", "Model status:", bold=True)
    _put(cover, "B13", f"=Checks!B{end + 3}", bold=True)
    cover.column_dimensions["B"].width = 24

    from openpyxl.worksheet.datavalidation import DataValidation
    dv = DataValidation(type="whole", operator="between", formula1="1", formula2="3", showErrorMessage=True,
                        error="Enter 1 (Base), 2 (Bull) or 3 (Bear)")
    wa.add_data_validation(dv)
    dv.add(f"C{A_SW}")
    dv01 = DataValidation(type="whole", operator="between", formula1="0", formula2="1", showErrorMessage=True,
                          error="Enter 0 or 1")
    wd.add_data_validation(dv01)
    dv01.add("C10")
    dv01.add("C24")
    if by_rule is not None:
        _unrated(wb, by_rule)
    wb.save(path)
    return path

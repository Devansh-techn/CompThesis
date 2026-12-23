"""Annual-report extraction: consolidated statements PDF -> draft reported.json.

Rule-based and deterministic (no AI): it reads the PDF text layer with poppler's ``pdftotext -layout``, finds the
consolidated balance sheet, statement of profit and loss and statement of cash flows, reads each line item's
current-year and prior-year amounts, and maps labels to CompThesis reported keys with section-aware rules.

The output is a *draft*. Every value carries the page and the label it came from, unmatched lines are listed, and
internal checks (balance sheet balances, PBT/PAT arithmetic, CFO+CFI+CFF = net change) say whether the extraction is
complete. Items that live only in the notes (overdrafts netted in cash, term deposits, acceptances) are not
extracted; the analyst adds them, as in the hand-built projects.

Usage:  python -m compthesis extract <statements.pdf> [--out draft.json]
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

AMOUNT = r"\(?-?[\d,]+\.\d{1,2}\)?\*?|-"
LINE_RE_DEC = re.compile(rf"^(?:(?P<label>.*?)\s+)?(?P<a>{AMOUNT})\s+(?P<b>{AMOUNT})\s*$")
# whole-number statements (e.g. "53,617  41,075"): used only when a page has no two-decimal amounts at all
AMOUNT_INT = r"\(?-?\d{1,3}(?:,\d{2,3})*\)?\*?|-"
LINE_RE_INT = re.compile(rf"^(?:(?P<label>.*?)\s+)?(?P<a>{AMOUNT_INT})\s+(?P<b>{AMOUNT_INT})\s*$")


class _LineRe:
    """Matches two trailing amounts; switches to whole numbers for pages printed without decimals."""
    mode = LINE_RE_DEC

    def match(self, line):
        return self.mode.match(line)


LINE_RE = _LineRe()


def _amount_mode(text: str):
    dec = sum(1 for l in text.splitlines() if LINE_RE_DEC.match(l.strip()))
    whole = sum(1 for l in text.splitlines() if LINE_RE_INT.match(l.strip()) and re.search(r"\d,\d", l))
    return LINE_RE_INT if whole >= 8 and whole > 2 * dec else LINE_RE_DEC
YEAR_RE = re.compile(r"(?:31(?:st)?[\s.\-/]*(?:March|Mar|03)[\s.,\-/]*|March\s+31,?\s*)(20\d\d)", re.I)


def parse_amount(tok: str) -> float:
    t = tok.strip().rstrip("*")
    if re.fullmatch(r"\(?-?[\d,]+\)?", t) and t not in ("-",):
        neg = t.startswith("(") and t.endswith(")")
        v = float(t.strip("()").replace(",", ""))
        return -v if neg else v
    if t in ("-", "–", ""):
        return 0.0
    neg = t.startswith("(") and t.endswith(")")
    t = t.strip("()").replace(",", "")
    v = float(t)
    return -v if neg else v


# --------------------------------------------------------------------------- PDF text
def _pdf_pages(path: str) -> List[Tuple[int, float, float]]:
    out = subprocess.run(["pdfinfo", "-f", "1", "-l", "9999", path], capture_output=True, text=True).stdout
    pages = []
    for m in re.finditer(r"Page\s+(\d+) size:\s+([\d.]+) x ([\d.]+)", out):
        pages.append((int(m.group(1)), float(m.group(2)), float(m.group(3))))
    if not pages:  # older poppler: only one size line
        n = int(re.search(r"Pages:\s+(\d+)", out).group(1))
        w, h = map(float, re.search(r"Page size:\s+([\d.]+) x ([\d.]+)", out).groups())
        pages = [(i, w, h) for i in range(1, n + 1)]
    return pages


def page_texts(path: str) -> List[Tuple[str, str]]:
    """[(page_ref, text)] with landscape two-page spreads split into left/right halves."""
    res = []
    for n, w, h in _pdf_pages(path):
        halves = [(0, w)] if w <= h * 1.2 else [(0, w / 2), (w / 2, w / 2)]
        for k, (x, ww) in enumerate(halves):
            args = ["pdftotext", "-layout", "-f", str(n), "-l", str(n)]
            if len(halves) > 1:
                args += ["-x", str(int(x)), "-y", "0", "-W", str(int(ww) + 1), "-H", str(int(h) + 1)]
            txt = subprocess.run(args + [path, "-"], capture_output=True, text=True).stdout
            res.append((f"p{n}" + ("" if len(halves) == 1 else "LR"[k]), txt))
    return res


# --------------------------------------------------------------------------- statement detection
# matched against the heading with all spaces removed, so letter-spaced titles ("C O N S O L I D A T E D") work
KIND_PATTERNS = {
    "balance_sheet": re.compile(r"consolidatedbalancesheet", re.I),
    "profit_and_loss": re.compile(r"consolidated(statementofprofit(and|&)loss|profit(and|&)loss(statement|account))", re.I),
    "cash_flow": re.compile(r"consolidated(statementofcashflows?|cashflowstatement)", re.I),
}


def classify(text: str) -> Optional[str]:
    head = "\n".join(l for l in text.splitlines()[:12] if l.strip())
    if re.search(r"notes\s*(to|forming)", re.sub(r"(?<=\w) (?=\w)", "", head), re.I):
        return None
    for kind, pat in KIND_PATTERNS.items():
        for line in head.splitlines():
            if pat.search(re.sub(r"\s+", "", line)) and len(line.strip()) < 120:
                rx = _amount_mode(text)
                amounts = sum(1 for l in text.splitlines() if rx.match(l.strip()))
                if amounts >= 8:
                    return kind
    return None


# --------------------------------------------------------------------------- label rules
# (key, regex, sections allowed or None)
BS_RULES = [
    ("total_equity_liab", r"^total\s+equity\s+and\s+liabilities", None),
    ("total_assets", r"^total\s+assets", None),
    ("ppe", r"^property,?\s+plant\s+and\s+equipment", None),
    ("rou", r"right[\s-]+of[\s-]+use", None),
    ("cwip", r"^capital\s+work[\s-]+in[\s-]+progress", None),
    ("goodwill", r"^goodwill", None),
    ("intangibles", r"^other\s+intangible\s+assets", None),
    ("intangibles_under_dev", r"^intangible\s+assets\s+under\s+development", None),
    ("investment_property", r"^investment\s+propert", None),
    ("assoc", r"(investments?\s+in\s+(associates?|joint\s+ventures?)|accounted\s+for\s+using\s+(the\s+)?equity\s+method)", None),
    ("nc_investments", r"^(other\s+)?investments?$", {"nca"}),
    ("cur_investments", r"^(other\s+)?investments?$", {"ca"}),
    ("nc_trade_rec", r"^trade\s+receivables", {"nca"}),
    ("cur_trade_rec", r"^trade\s+receivables", {"ca"}),
    ("nc_loans", r"^loans", {"nca"}),
    ("cur_loans", r"^loans", {"ca"}),
    ("nc_other_fin_assets", r"^(other\s+financial\s+assets|others)$", {"nca"}),
    ("cur_other_fin_assets", r"^(other\s+financial\s+assets|others)$", {"ca"}),
    ("dta", r"^deferred\s+tax\s+assets", None),
    ("income_tax_assets", r"^((income|current|non[\s-]+current)\s+)?tax\s+assets", {"nca"}),
    ("cur_tax_assets", r"^((income|current)\s+)?tax\s+assets", {"ca"}),
    ("other_nc_assets", r"^other\s+non[\s-]+current\s+assets", None),
    ("other_tax_assets_nc", r"^other\s+tax\s+assets", {"nca"}),
    ("other_tax_assets_cur", r"^other\s+tax\s+assets", {"ca"}),
    ("inventories", r"^inventories", None),
    ("cash_eq", r"^cash\s+and\s+cash\s+equivalents", None),
    ("other_bank_balances", r"(bank\s+balances\s+other|other\s+balances\s+with\s+banks|^other\s+bank\s+balances)", None),
    ("held_for_sale", r"held\s+for\s+sale", None),
    ("other_cur_assets", r"^other\s+current\s+assets", None),
    ("share_capital", r"^equity\s+share\s+capital", None),
    ("other_equity", r"^other\s+equity", None),
    ("nci", r"^non[\s-]+controlling\s+interests?", None),
    ("total_equity", r"^total\s+equity$", None),
    ("nc_borrowings", r"^borrowings", {"ncl"}),
    ("cur_borrowings", r"^borrowings", {"cl"}),
    ("nc_lease", r"^lease\s+liabilities", {"ncl"}),
    ("cur_lease", r"^lease\s+liabilities", {"cl"}),
    ("nc_other_fin_liab", r"^other\s+financial\s+liabilities", {"ncl"}),
    ("cur_other_fin_liab", r"^other\s+financial\s+liabilities", {"cl"}),
    ("nc_provisions", r"^provisions", {"ncl"}),
    ("cur_provisions", r"^provisions", {"cl"}),
    ("dtl", r"^deferred\s+tax\s+liabilit(y|ies)", None),
    ("other_nc_liab", r"^other\s+non[\s-]+current\s+liabilities", None),
    ("other_cur_liab", r"^other\s+current\s+liabilities", None),
    ("income_tax_liab", r"^((current|income)\s+)?tax\s+liabilities", None),
    ("tp_mse", r"(micro\s+(and\s+small\s+)?enterprises|dues\s+of\s+micro)", None),
    ("gold_on_loan", r"^gold\s+(metal\s+)?(on\s+)?loan", None),
    ("tp_others", r"(creditors\s+other\s+than|^due\s+to\s+others|^dues\s+of\s+other)", None),
]
PL_RULES = [
    ("rev_ops", r"^revenue\s+from\s+operations", None),
    ("other_income", r"^other\s+income", None),
    ("materials", r"^cost\s+of\s+(raw\s+)?materials?\s+(and\s+\w+\s+)?consumed", None),
    ("purchases_stock_in_trade", r"^purchases?\s+of\s+stock[\s-]+in[\s-]+trade", None),
    ("change_in_inventories", r"^changes?\s+in\s+inventor", None),
    ("employee_benefits", r"^employee\s+benefits?\s+expense", None),
    ("finance_costs", r"^finance\s+costs?", None),
    ("depreciation_amortisation", r"^depreciation", None),
    ("other_expenses", r"^other\s+expenses", None),
    ("share_of_associates", r"^(total\s+)?share\s+of\s+(net\s+)?(\(?(profit|loss)\)?[\s/]*)+.*(associate|joint|equity[\s-]+accounted)", None),
    ("profit_before_exceptional", r"^profit\s+before\s+exceptional", None),
    ("exceptional_items", r"^exceptional\s+items?", None),
    ("profit_before_tax", r"^profit\s+before\s+tax", None),
    ("total_tax", r"^(total|net)\s+tax\b(?!.*(comprehensive|relating))", None),
    ("tax_components", r"^((current|deferred)\s+tax(es)?\b(?!.*(relating|related)\s+to\s+items)|(current\s+)?tax(es)?\s+(relating|related|pertaining)\s+to\s+(earlier|prior)|(short|excess)[\w\s/()]*provision[\w\s]*earlier)", None),
    ("profit_after_tax", r"^((net\s+)?profit\s+for\s+the\s+(year|period)|profit\s+after\s+tax)$", None),
]
CF_RULES = [
    ("cfo", r"^net\s+cash\b[^.]*\boperating\s+activit(?!.*before)", None),
    ("cfi_total", r"^net\s+cash\b[^.]*\binvesting\s+activit", None),
    ("cff_total", r"^net\s+cash\b[^.]*\bfinancing\s+activit", None),
    ("net_change_in_cash", r"^(net\s+)?((\(?(increase|decrease)\)?[\s/]*)+|change\s+)in\s+cash", None),
    ("capex_payments", r"^(payments?\s+for\s+(purchase|acquisition)\s+of|purchase\s+of|payment\s+for\s+acquisition\s+of|acquisition\s+of)\s+property", {"inv"}),
    ("cash_cf_end", r"^cash\s+and\s+cash\s+equivalents\s+(at\s+the\s+end|as\s+at\s+31)", None),
    ("sale_ppe", r"^proceeds\s+(from|on)\s+(sale|disposal)\s+of\s+property", {"inv"}),
    ("lease_principal_paid", r"(principal\s+(payment|portion|repayment).*lease|^(re)?payments?\s+of\s+lease\s+liabilit)", {"fin"}),
    ("dividend_from_associate", r"dividends?\s+(received\s+from|from)\s+associate", {"inv"}),
    ("lt_borrowing_net", r"(non[\s-]+current|long[\s-]+term)\s+borrowings?", {"fin"}),
    ("st_borrowing_net", r"(current|short[\s-]+term)\s+borrowings?", {"fin"}),
]
# keys where several lines are added together (e.g. proceeds and repayments shown separately)
SUM_KEYS = {"lt_borrowing_net", "st_borrowing_net", "tax_components"}
RULES = {"balance_sheet": BS_RULES, "profit_and_loss": PL_RULES, "cash_flow": CF_RULES}

SECTION_HEADS = [
    ("ncl", re.compile(r"^non[\s-]+current\s+liabilities$", re.I)),
    ("cl", re.compile(r"^current\s+liabilities$", re.I)),
    ("nca", re.compile(r"^non[\s-]+current\s+assets$", re.I)),
    ("ca", re.compile(r"^current\s+assets$", re.I)),
    ("eq", re.compile(r"^equity$", re.I)),
]


def clean_label(s: str) -> str:
    s = re.sub(r"[\x00-\x1f\x7f]", " ", s)                                                  # stray control characters
    s = re.sub(r"^\s*(\d+|[ivx]+|[a-z])[\.)]?\s+(?=[A-Za-z(])", "", s.strip(), flags=re.I)   # 1 / a) / XI numbering
    s = re.sub(r"^\(\d+\)\s*|^\([ivx]+[a-z]\)\s*", "", s.strip(), flags=re.I)                   # (1), (ia)
    s = re.sub(r"^\(?loss\)?\s*/\s*|^\(loss\)\s+", "", s.strip(), flags=re.I)                 # "(Loss)/ Profit before tax"
    s = re.sub(r"\s*/\s*\(loss\)", "", s, flags=re.I)                                       # "Profit/(loss) for the year"
    s = re.sub(r"^\(?[ivx]+\)\s*|^\([a-z]\)\s*|^-\s*", "", s.strip(), flags=re.I)
    s = re.sub(r"\s+\d{1,2}[A-Z]?(\.\d+)?$", "", s.strip())                          # trailing note number
    s = re.sub(r"\s+(\[[A-Z]\]|\([A-Z]\)|\(I+\))$", "", s)                            # [A] markers
    s = re.sub(r"\s*[\[(](?:[IVXA-D]+\s*[-+]\s*)+[IVXA-D]+[\])]$", "", s)                 # (IX-X), [A+B+C] formulas
    s = re.sub(r"\s+[A-D]$", "", s)                                                          # column marker "... activities  A"
    return re.sub(r"\s+", " ", s).strip().rstrip(":").strip()


@dataclass
class Item:
    key: str
    current: float
    prior: float
    page: str
    label: str


@dataclass
class Extraction:
    years: Tuple[int, int] = (0, 0)
    items: Dict[str, Dict[str, Item]] = field(default_factory=lambda: {k: {} for k in RULES})
    pages: Dict[str, List[str]] = field(default_factory=lambda: {k: [] for k in RULES})
    unmatched: Dict[str, List[Tuple[str, str, float, float]]] = field(default_factory=lambda: {k: [] for k in RULES})
    checks: List[Tuple[str, bool, str]] = field(default_factory=list)
    unit: str = "crore"


def _parse_statement(kind: str, chunks: List[Tuple[str, str]], ex: Extraction) -> None:
    section = None
    group = None
    after_profit = False
    dividends: List[Item] = []
    store = ex.items[kind]
    joined = "\n".join(t for _, t in chunks)
    for ref, text in chunks:
        LINE_RE.mode = _amount_mode(joined)          # one number format per statement
        prev_text = ""
        for raw in text.splitlines():
            line = raw.strip()
            if not line:
                continue
            bare = clean_label(line)
            for sec, pat in SECTION_HEADS:
                if pat.match(bare):
                    section = sec
            m = LINE_RE.match(line)
            if not m:
                prev_text = bare if re.search(r"[A-Za-z]", bare) else prev_text
                if kind == "profit_and_loss":
                    for gk, grx in (("other_expenses", r"^other\s+expenses"), ("rev_ops", r"^revenue\s+from\s+operations"),
                                    ("share_of_associates", r"^share\s+of\s+(net\s+)?(profit|loss|\(?profit\)?\s*/\s*\(?loss\)?)\s+(of|from|in)\s*:?")):
                        if re.match(grx + r"$", bare.rstrip(":"), re.I) and gk not in store:
                            group = gk            # header with the amounts on sub-lines below it
                            store[group] = Item(group, 0.0, 0.0, ref, bare + " (sum of sub-lines)")
                continue
            label = clean_label(m.group("label") or "")
            if not re.search(r"[A-Za-z]{3}", label):          # numbers-only line: label is on the line above
                label = prev_text
            a, b = parse_amount(m.group("a")), parse_amount(m.group("b"))
            low = label.lower()
            key = None
            if group and (not re.search(r"[A-Za-z]{3}", clean_label(m.group("label") or ""))
                          or any(re.search(rx, label.lower()) for gk2, rx, _ in RULES[kind] if gk2 != group)):
                if re.search(r"[A-Za-z]{3}", clean_label(m.group("label") or "")):
                    group = None                  # next statement line: close the group and read this line normally
                else:
                    group = None                  # numbers-only line closing the group is its printed subtotal
                    continue
            if group and not re.match(r"^total", low):
                it = store[group]
                it.current, it.prior = it.current + a, it.prior + b
                it.label += f" + {label}"
                continue
            group = None
            if kind == "profit_and_loss" and after_profit and re.match(r"^(owners|shareholders|equity\s+holders)\s+of\s+the", low):
                key = "pat_owners" if "pat_owners" not in store else None
            elif kind == "profit_and_loss" and after_profit and re.match(r"^non[\s-]+controlling\s+interests?", low):
                key = "pat_nci" if "pat_nci" not in store else None
            elif kind == "cash_flow" and section == "fin" and re.search(r"dividends?\s+(paid|on\s+equity)", low) and "received" not in low:
                dividends.append(Item("dividends_paid", a, b, ref, label))
                continue
            else:
                for k, rx, secs in RULES[kind]:
                    if re.search(rx, low) and (secs is None or section in secs):
                        if k in SUM_KEYS and k in store:
                            it = store[k]
                            it.current, it.prior, it.label = it.current + a, it.prior + b, it.label + " + " + label
                            key = "__summed__"
                            break
                        if k not in store:
                            key = k
                            break
            if kind == "cash_flow" and key == "cfo":
                section = "inv"
            elif kind == "cash_flow" and key == "cfi_total":
                section = "fin"
            elif kind == "cash_flow" and key == "cff_total":
                section = "end"
            if key == "__summed__":
                pass
            elif key:
                store[key] = Item(key, a, b, ref, label)
                if key == "profit_after_tax":
                    after_profit = True
            else:
                ex.unmatched[kind].append((ref, label, a, b))
            prev_text = ""                        # only a label line WITHOUT amounts may name a numbers-only line
    if dividends:
        store["dividends_paid"] = Item("dividends_paid", sum(d.current for d in dividends), sum(d.prior for d in dividends),
                                       dividends[0].page, " + ".join(d.label for d in dividends))
    if kind == "balance_sheet" and "total_equity" not in store and "share_capital" in store:
        parts = [store[k] for k in ("share_capital", "other_equity", "nci") if k in store]
        store["total_equity"] = Item("total_equity", sum(x.current for x in parts), sum(x.prior for x in parts),
                                     parts[0].page, "(derived: share capital + other equity + NCI)")
    if kind == "profit_and_loss":
        s = store
        if "exceptional_items" in s and "profit_before_tax" in s and "rev_ops" in s:
            # sign-normalise (positive = charge) so that the PBT arithmetic holds, whatever the print convention
            exp_keys = ("materials", "purchases_stock_in_trade", "change_in_inventories", "employee_benefits", "finance_costs",
                        "depreciation_amortisation", "other_expenses")
            for attr in ("current", "prior"):
                g = lambda k: getattr(s[k], attr) if k in s else 0.0
                pre = g("rev_ops") + g("other_income") - sum(g(k) for k in exp_keys) + g("share_of_associates")
                implied = round(pre - g("profit_before_tax"), 2)
                if abs(abs(implied) - abs(g("exceptional_items"))) <= 0.05:
                    setattr(s["exceptional_items"], attr, implied)
        if "total_tax" not in s and "tax_components" in s:
            tc = s["tax_components"]                  # no printed total: current + deferred (+ earlier years)
            s["total_tax"] = Item("total_tax", tc.current, tc.prior, tc.page, "(derived: " + tc.label + ")")
        s.pop("tax_components", None)
        for k in ("exceptional_items", "share_of_associates"):
            if k not in s:
                s[k] = Item(k, 0.0, 0.0, "", "(not presented)")


UNIT_RE = [(re.compile(r"in\s+(rs\.?|₹|`|inr|indian\s+rupees)?\s*(in\s+)?lakhs?", re.I), 0.01),
           (re.compile(r"in\s+(rs\.?|₹|`|inr|indian\s+rupees)?\s*(in\s+)?millions?", re.I), 0.1),
           (re.compile(r"crores?", re.I), 1.0)]


def _unit_factor(texts: List[str]) -> Tuple[float, str]:
    """Scale to INR crore from the unit stated in the statement header (lakhs, millions or crores)."""
    head = "\n".join("\n".join(t.splitlines()[:12]) for t in texts)
    for rx, f in UNIT_RE:
        if rx.search(head):
            return f, rx.pattern
    return 1.0, "assumed crore"


def _years(texts: List[str]) -> Tuple[int, int]:
    ys = sorted({int(y) for t in texts for y in YEAR_RE.findall("\n".join(t.splitlines()[:15]))})
    if not ys:
        raise ValueError("Could not find the financial year in the statement headers")
    return ys[-1], ys[-1] - 1


def _check(ex: Extraction) -> None:
    bs, pl, cf = (ex.items[k] for k in RULES)
    v = lambda d, k, a="current": getattr(d[k], a) if k in d else None

    def add(label, lhs, rhs):
        ok = lhs is not None and rhs is not None and abs(lhs - rhs) <= 0.05
        ex.checks.append((label, ok, f"{lhs if lhs is None else round(lhs, 2)} vs {rhs if rhs is None else round(rhs, 2)}"))
    asset_keys = ["ppe", "rou", "cwip", "goodwill", "intangibles", "intangibles_under_dev", "investment_property", "assoc", "nc_investments", "nc_trade_rec", "nc_loans",
                  "nc_other_fin_assets", "dta", "income_tax_assets", "other_nc_assets", "inventories", "cur_investments",
                  "cur_trade_rec", "cash_eq", "other_bank_balances", "cur_loans", "cur_other_fin_assets", "cur_tax_assets",
                  "other_cur_assets", "held_for_sale", "other_tax_assets_nc", "other_tax_assets_cur"]
    liab_keys = ["share_capital", "other_equity", "nci", "nc_borrowings", "nc_lease", "nc_other_fin_liab", "nc_provisions", "dtl", "gold_on_loan",
                 "other_nc_liab", "cur_borrowings", "cur_lease", "tp_mse", "tp_others", "cur_other_fin_liab", "other_cur_liab",
                 "cur_provisions", "income_tax_liab"]
    essential = {"balance_sheet": ["total_assets", "total_equity_liab"],
                 "profit_and_loss": ["rev_ops", "profit_before_tax", "total_tax", "profit_after_tax"],
                 "cash_flow": ["cfo", "cfi_total", "cff_total", "net_change_in_cash"]}
    missing = [f"{k}.{x}" for k, xs in essential.items() for x in xs if x not in ex.items[k]]
    ex.checks.append(("Essential totals found", not missing, ", ".join(missing) or "all found"))
    for attr in ("current", "prior"):
        tag = "current year" if attr == "current" else "prior year"
        add(f"Assets sum to total ({tag})", sum(v(bs, k, attr) or 0 for k in asset_keys), v(bs, "total_assets", attr))
        add(f"Equity + liabilities sum to total ({tag})", sum(v(bs, k, attr) or 0 for k in liab_keys), v(bs, "total_equity_liab", attr))
        exp = sum(v(pl, k, attr) or 0 for k in ("materials", "purchases_stock_in_trade", "change_in_inventories",
                                                 "employee_benefits", "finance_costs", "depreciation_amortisation", "other_expenses"))
        if v(pl, "rev_ops", attr) is not None:
            add(f"PBT arithmetic ({tag})", (v(pl, "rev_ops", attr) + (v(pl, "other_income", attr) or 0) - exp
                                            + v(pl, "share_of_associates", attr) - v(pl, "exceptional_items", attr)),
                v(pl, "profit_before_tax", attr))
        if v(pl, "profit_before_tax", attr) is not None and v(pl, "total_tax", attr) is not None:
            add(f"PAT = PBT - tax ({tag})", v(pl, "profit_before_tax", attr) - v(pl, "total_tax", attr), v(pl, "profit_after_tax", attr))
        if v(pl, "pat_owners", attr) is not None:
            add(f"PAT = owners + NCI ({tag})", v(pl, "pat_owners", attr) + (v(pl, "pat_nci", attr) or 0), v(pl, "profit_after_tax", attr))
        if v(cf, "cfo", attr) is not None:
            add(f"CFO + CFI + CFF = net change ({tag})",
                v(cf, "cfo", attr) + (v(cf, "cfi_total", attr) or 0) + (v(cf, "cff_total", attr) or 0), v(cf, "net_change_in_cash", attr))


# text that closes each statement: no continuation page is taken after it
END_MARKERS = {"balance_sheet": r"total\s+equity\s+and\s+liabilities",
               "profit_and_loss": r"earnings\s+per\s+(equity\s+)?share",
               "cash_flow": r"cash\s+and\s+cash\s+equivalents?\s+(at\s+the\s+end|as\s+at\s+31|at\s+end)"}


def extract(path: str) -> Extraction:
    ex = Extraction()
    groups: Dict[str, List[Tuple[str, str]]] = {k: [] for k in RULES}
    last_kind = None
    for ref, text in page_texts(path):
        kind = classify(text)
        top = "\n".join(l for l in text.splitlines()[:8] if l.strip())
        done = last_kind and groups[last_kind] and re.search(END_MARKERS[last_kind], groups[last_kind][-1][1], re.I)
        if kind is None and last_kind and not done and (re.search(r"\((contd|continued)\.?\)", top, re.I) or
                                           (re.search(r"particulars", top, re.I) and YEAR_RE.search(top)
                                            and sum(1 for l in text.splitlines() if _amount_mode(text).match(l.strip())) >= 3)):
            kind = last_kind                     # continuation page (repeats only the column header)
        if kind and (not groups[kind] or groups[kind][-1][0][:-1] == ref[:-1] or _consecutive(groups[kind][-1][0], ref)):
            groups[kind].append((ref, text))
            ex.pages[kind].append(ref)
        last_kind = kind
    if not groups["balance_sheet"]:
        raise ValueError("No consolidated balance sheet found")
    ex.years = _years([t for _, t in groups["balance_sheet"]])
    for kind, chunks in groups.items():
        _parse_statement(kind, chunks, ex)
    factor, ex.unit = _unit_factor([t for _, t in groups["balance_sheet"]])
    if factor != 1.0:
        for items in ex.items.values():
            for it in items.values():
                it.current, it.prior = round(it.current * factor, 4), round(it.prior * factor, 4)
    _check(ex)
    return ex


def _consecutive(a: str, b: str) -> bool:
    na, nb = int(re.sub(r"\D", "", a)), int(re.sub(r"\D", "", b))
    return nb - na <= 1


def to_reported(ex: Extraction, source: str) -> Dict:
    """Draft in the reported.json layout (both years presented in the PDF)."""
    yc, yp = ex.years
    out = {}
    for y, attr in ((yc, "current"), (yp, "prior")):
        absent = []
        rec = {"source": {"all": f"Extracted automatically from {source}; pages {ex.pages}"}}
        for kind, items in ex.items.items():
            rec[kind] = {k: round(getattr(it, attr), 2) for k, it in items.items() if k != "profit_before_exceptional"}
            for k, _, _ in RULES[kind]:            # line not presented in the statement -> explicit zero, listed
                if k not in rec[kind] and k != "profit_before_exceptional":
                    rec[kind][k] = 0.0
                    absent.append(f"{kind}.{k}")
            if kind == "cash_flow" and "dividends_paid" not in rec[kind]:
                rec[kind]["dividends_paid"] = 0.0
                absent.append("cash_flow.dividends_paid")
            if kind == "profit_and_loss":
                for k in ("pat_owners", "pat_nci"):
                    if k not in rec[kind]:
                        rec[kind][k] = 0.0
                        absent.append(f"{kind}.{k}")
        rec["source"]["not_presented_set_to_zero"] = ", ".join(absent) or "none"
        out[str(y)] = rec
    return out


def build_reported(pdfs: List[str], company: str = "", ticker: str = "") -> Dict:
    """Combine several annual reports into one multi-year draft. Each year comes from the most recent report that
    presents it (later reports carry reclassifications), as in the hand-built projects."""
    exs = sorted(((extract(p), p) for p in pdfs), key=lambda t: t[0].years[0])
    years, checks = {}, {}
    for ex, path in exs:                       # later reports overwrite earlier ones
        for y, rec in to_reported(ex, os.path.basename(path)).items():
            years[y] = rec
        checks[os.path.basename(path)] = [(lab, ok, det) for lab, ok, det in ex.checks]
    return {"company": company, "ticker": ticker,
            "basis": "Consolidated, Ind AS, INR crore, fiscal year ending 31 March",
            "note": "DRAFT produced by compthesis.extract from the statements PDFs. Review against the filings; add note-level "
                    "items (overdrafts netted in cash, term deposits, acceptances) by hand.",
            "years": dict(sorted(years.items())), "extraction_checks": checks}


def report(ex: Extraction) -> str:
    lines = [f"Years: FY{ex.years[0]} (current), FY{ex.years[1]} (prior)", f"Pages: {ex.pages}", f"Unit detected: {ex.unit}"]
    for kind, items in ex.items.items():
        lines.append(f"{kind}: {len(items)} items extracted, {len(ex.unmatched[kind])} lines unmatched")
    lines.append("Checks:")
    lines += [f"  [{'OK' if ok else 'FAIL'}] {lab}: {det}" for lab, ok, det in ex.checks]
    for kind, um in ex.unmatched.items():
        for ref, lab, a, b in um[:40]:
            lines.append(f"  unmatched {kind} {ref}: {lab[:70]} | {a} | {b}")
    return "\n".join(lines)


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="compthesis extract")
    ap.add_argument("pdfs", nargs="+", help="consolidated statements PDF(s), one per annual report")
    ap.add_argument("--out", help="write a multi-year draft reported.json here")
    ap.add_argument("--company", default="")
    ap.add_argument("--ticker", default="")
    a = ap.parse_args(argv)
    ok_all = True
    for pdf in a.pdfs:
        ex = extract(pdf)
        print(f"== {pdf}")
        print(report(ex))
        ok_all &= all(ok for _, ok, _ in ex.checks)
    if a.out:
        json.dump(build_reported(a.pdfs, a.company, a.ticker), open(a.out, "w", encoding="utf-8"), indent=1)
        print(f"Draft written to {a.out}")
    return 0 if ok_all else 1

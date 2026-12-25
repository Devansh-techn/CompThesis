"""Foreign companies listed in New York: their annual reports on form 20-F or 40-F, in IFRS or US GAAP, in their own currency.

The figures are put on the same lines as everything else, then turned into US dollars at one rate, the latest, so the
years keep their own shape and the forecast is in the currency the shares trade in. What trades is often an ADS: a
receipt for some number of the company's shares, which the filing's cover names ("each representing eight ordinary
shares"). The share count is divided by that number, so value and price are both for one ADS. When the cover does not
say how many shares stand behind each ADS, the company is left without a model.
"""
import html
import json
import os
import re
import time
import urllib.request

from . import build as B

FORMS = ("20-F", "40-F", "10-K")                  # 10-K: a few Canadian companies file it in their own currency (Enbridge, Imperial Oil)
UA = "CompThesis research devansh.singh.compthesis@gmail.com"
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "twelve": 12, "fifteen": 15,
         "twenty": 20, "twenty-five": 25, "thirty": 30, "forty": 40, "fifty": 50, "one hundred": 100, "one-half": 0.5, "one half": 0.5, "a half": 0.5,
         "one-fifth": 0.2, "one-fourth": 0.25, "one-tenth": 0.1, "one-third": 1 / 3}

# IFRS lines, by the Indian names they go to (the Indian form is IFRS under another name)
I_REV = ["Revenue", "RevenueFromContractsWithCustomers", "RevenueFromSaleOfGoods"]
I_COGS = ["CostOfSales"]
I_OP = ["ProfitLossFromOperatingActivities", "OperatingIncomeLoss"]
I_DEP = ["DepreciationAndAmortisationExpense", "DepreciationAmortisationAndImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss"]
I_DEP_PARTS = (["DepreciationExpense", "DepreciationPropertyPlantAndEquipment", "DepreciationRightofuseAssets"], ["AmortisationExpense", "AmortisationIntangibleAssetsOtherThanGoodwill"])
I_FIN = ["FinanceCosts", "InterestExpense", "InterestExpenseOnBorrowings"]
I_PBT = ["ProfitLossBeforeTax"]
I_TAX = ["IncomeTaxExpenseContinuingOperations"]
I_PAT = ["ProfitLoss"]
I_OWN_PAT = ["ProfitLossAttributableToOwnersOfParent"]
I_NCI_PAT = ["ProfitLossAttributableToNoncontrollingInterests"]
I_ASSOC = ["ShareOfProfitLossOfAssociatesAndJointVenturesAccountedForUsingEquityMethod"]
I_DISC = ["ProfitLossFromDiscontinuedOperations"]
I_CFO = ["CashFlowsFromUsedInOperatingActivities"]
I_CFI = ["CashFlowsFromUsedInInvestingActivities"]
I_CFF = ["CashFlowsFromUsedInFinancingActivities"]
I_CAPEX = ["PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities", "PurchaseOfPropertyPlantAndEquipment",
           "PurchaseOfPropertyPlantAndEquipmentIntangibleAssetsOtherThanGoodwillInvestmentPropertyAndOtherNoncurrentAssets"]
I_SOFT = ["PurchaseOfIntangibleAssetsClassifiedAsInvestingActivities"]
I_DIV = ["DividendsPaidClassifiedAsFinancingActivities", "DividendsPaid", "DividendsPaidToEquityHoldersOfParentClassifiedAsFinancingActivities"]
I_CHG = ["IncreaseDecreaseInCashAndCashEquivalentsBeforeEffectOfExchangeRateChanges", "IncreaseDecreaseInCashAndCashEquivalents"]
I_ASSETS, I_EQ, I_OWN, I_NCI = ["Assets"], ["Equity"], ["EquityAttributableToOwnersOfParent"], ["NoncontrollingInterests"]
I_OTHER_EQ = ["OtherEquityInterest"]                     # perpetual bonds and the like: not the ordinary shareholders'
I_LIAB, I_TOTAL = ["Liabilities"], ["EquityAndLiabilities"]
I_CASH = ["CashAndCashEquivalents"]
I_STI = ["CurrentInvestments", "OtherCurrentFinancialAssets", "ShorttermInvestments"]
I_LTI = ["NoncurrentInvestments", "OtherNoncurrentFinancialAssets"]
I_REC = ["TradeAndOtherCurrentReceivables", "CurrentTradeReceivables"]
I_INV = ["Inventories", "CurrentInventories"]
I_PPE = ["PropertyPlantAndEquipment"]
I_PPE_ALL = ["PropertyPlantAndEquipmentIncludingRightofuseAssets"]     # plant and leased assets in one line; many file only this
I_ROU = ["RightofuseAssets"]
I_INTANG = ["IntangibleAssetsOtherThanGoodwill"]
I_GOOD = ["Goodwill"]
I_EQM = ["InvestmentsAccountedForUsingEquityMethod", "InvestmentsInAssociatesAccountedForUsingEquityMethod"]
I_CA, I_CL = ["CurrentAssets"], ["CurrentLiabilities"]
I_PAY = ["TradeAndOtherCurrentPayables", "TradeAndOtherCurrentPayablesToTradeSuppliers", "CurrentTradePayables"]
I_LTD = ["NoncurrentPortionOfNoncurrentBorrowings", "LongtermBorrowings", "NoncurrentBorrowings", "NoncurrentFinancialLiabilities"]
I_STD = ["CurrentBorrowingsAndCurrentPortionOfNoncurrentBorrowings", "CurrentBorrowings", "ShorttermBorrowings"]
I_STD2 = ["CurrentPortionOfLongtermBorrowings"]
I_LEASE = ["NoncurrentLeaseLiabilities", "LeaseLiabilities"]
I_LOANS = ["LoansAndAdvancesToCustomers"]
I_DEPOS = ["DepositsFromCustomers"]
I_DEBT = ["DebtSecurities", "DebtSecuritiesInIssue", "Borrowings"]
I_FIN_INV = ["FinancialAssetsAtFairValueThroughOtherComprehensiveIncome", "FinancialAssetsAtFairValueThroughProfitOrLoss"]
I_INTREV = ["InterestRevenueCalculatedUsingEffectiveInterestMethod", "RevenueFromInterest"]
I_INTEXP = ["InterestExpense"]
I_FEES = ["FeeAndCommissionIncome"]
I_IMPAIR = ["ImpairmentLossImpairmentGainAndReversalOfImpairmentLossDeterminedInAccordanceWithIFRS9"]


def _annual(g, tag, unit, forms=FORMS):
    out = {}
    for f in g.get(tag, {}).get("units", {}).get(unit, []):
        if f.get("form", "").split("/")[0] not in forms or "start" not in f:
            continue
        d = (B.dt.date.fromisoformat(f["end"]) - B.dt.date.fromisoformat(f["start"])).days
        if 350 <= d <= 380 and (f["end"] not in out or f["filed"] > out[f["end"]][2]):
            out[f["end"]] = (f["val"], f["accn"], f["filed"])
    return out


def _instant(g, tag, unit, forms=FORMS):
    out = {}
    for f in g.get(tag, {}).get("units", {}).get(unit, []):
        if f.get("form", "").split("/")[0] not in forms or "start" in f:
            continue
        if f["end"] not in out or f["filed"] > out[f["end"]][2]:
            out[f["end"]] = (f["val"], f["accn"], f["filed"])
    return out


class Book(B.Book):
    """B.Book, for a currency other than the dollar and for 20-F or 40-F reports."""

    def __init__(self, g, unit):
        super().__init__(g)
        self.unit = unit

    def _s(self, tag, dur):
        if (tag, dur) not in self.cache:
            self.cache[(tag, dur)] = (_annual if dur else _instant)(self.g, tag, self.unit)
        return self.cache[(tag, dur)]


def currency(g, tags):
    """The currency the company reports in: the unit most of its yearly profit figures use."""
    n = {}
    for t in tags:
        for u, rows in g.get(t, {}).get("units", {}).items():
            if re.fullmatch(r"[A-Z]{3}", u):
                n[u] = n.get(u, 0) + sum(1 for f in rows if f.get("form", "").split("/")[0] in FORMS)
    return max(n, key=n.get) if n and max(n.values()) else None


def ifrs_year(b, end):
    """One year of IFRS figures on the Indian lines. The same rebuilding as B.year: everything between operating profit and
    profit before tax becomes other income, interest put back."""
    v = lambda tags, d=True: b.v(tags, end, d)
    rev, _ = b.one(I_REV, end)
    pat, _ = b.one(I_PAT, end)
    if rev is None or pat is None:
        return None
    nci, tax, assoc, disc, fin = v(I_NCI_PAT), v(I_TAX), v(I_ASSOC), v(I_DISC), v(I_FIN)
    dep, _d = b.one(I_DEP, end)
    if dep is None:
        dep = v(I_DEP_PARTS[0]) + v(I_DEP_PARTS[1])
    op, _ = b.one(I_OP, end)
    pbt_ex = pat + tax - assoc - disc
    cogs = v(I_COGS)
    if op is not None and dep > 0.05 * rev and cogs and abs(rev - cogs - op) <= 0.001 * rev:
        op -= dep        # "operating profit" that is exactly sales less cost of sales is before depreciation (Rogers types its adjusted EBITDA here)
    if op is None:
        op = pbt_ex + fin
    oth = pbt_ex - op + fin
    total = rev - op
    goods = min(cogs, total)
    other = total - goods - dep
    if other < 0:
        goods, other = max(0.0, goods + other), 0.0
    owners, _ = b.one(I_OWN_PAT, end)
    P = {"RevenueFromOperations": rev, "CostOfMaterialsConsumed": goods, "EmployeeBenefitExpense": 0.0, "OtherExpenses": other,
         "DepreciationDepletionAndAmortisationExpense": dep, "OtherIncome": oth, "FinanceCosts": fin, "ProfitBeforeTax": pbt_ex + assoc + disc,
         "ShareOfProfitLossOfAssociatesAndJointVenturesAccountedForUsingEquityMethod": assoc, "ProfitLossFromDiscontinuedOperationsAfterTax": disc,
         "TaxExpense": tax, "ProfitLossForPeriod": pat, "ProfitOrLossAttributableToOwnersOfParent": owners if owners is not None else pat - nci,
         "ProfitOrLossAttributableToNonControllingInterests": nci,
         "CashFlowsFromUsedInOperatingActivities": v(I_CFO), "CashFlowsFromUsedInInvestingActivities": v(I_CFI), "CashFlowsFromUsedInFinancingActivities": v(I_CFF),
         "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities": -abs(v(I_CAPEX)), "PurchaseOfIntangibleAssetsClassifiedAsInvestingActivities": -abs(v(I_SOFT)),
         "DividendsPaidClassifiedAsFinancingActivities": -abs(v(I_DIV))}
    chg, _ = b.one(I_CHG, end)
    if chg is not None:
        P["IncreaseDecreaseInCashAndCashEquivalentsBeforeEffectOfExchangeRateChanges"] = chg
    w = lambda tags: b.v(tags, end, False)
    assets, _ = b.one(I_ASSETS, end, False)
    eq, _ = b.one(I_EQ, end, False)
    mi = w(I_NCI)
    own, _ = b.one(I_OWN, end, False)
    if eq is None and own is not None:                   # some tag only the owners' part; with no outside holders it is the whole
        eq = own + mi
    if not assets or eq is None:
        return None
    own = (own if own is not None else eq - mi) - w(I_OTHER_EQ)
    liab, _ = b.one(I_LIAB, end, False)
    total_el = b.v(I_TOTAL, end, False, assets)
    lt, _ = b.one(I_LTD, end, False)
    st, _ = b.one(I_STD, end, False)
    st = (st if st is not None else 0.0) + (0.0 if st is not None and _ == I_STD[0] else w(I_STD2))
    lease, _ = b.one(I_LEASE, end, False)
    Bd = {"Assets": assets, "EquityAndLiabilities": total_el, "Equity": eq, "EquityAttributableToOwnersOfParent": own, "NonControllingInterest": mi,
          "Liabilities": liab if liab is not None else total_el - eq, "CashAndCashEquivalents": w(I_CASH), "CurrentInvestments": w(["CurrentInvestments", "ShorttermInvestments"]),
          "NoncurrentInvestments": w(["NoncurrentInvestments"]), "TradeReceivablesCurrent": w(I_REC), "Inventories": w(I_INV),
          "PropertyPlantAndEquipment": b.v(I_PPE_ALL, end, False, None) or w(I_PPE) + w(I_ROU), "OtherIntangibleAssets": w(I_INTANG), "Goodwill": w(I_GOOD),
          "InvestmentsAccountedForUsingEquityMethod": w(I_EQM), "CurrentAssets": w(I_CA), "CurrentLiabilities": w(I_CL), "TradePayablesCurrent": w(I_PAY),
          "BorrowingsCurrent": st, "BorrowingsNoncurrent": lt if lt is not None else 0.0, "OtherNoncurrentFinancialLiabilities": lease if lease is not None else 0.0}
    return P, Bd


def ifrs_fin_year(b, end):
    """A foreign bank or insurer on the lender form, ordinary shareholders only."""
    v = lambda tags: b.v(tags, end)
    pat, _ = b.one(I_PAT, end)
    if pat is None:
        return None
    nci = v(I_NCI_PAT)
    owners, _ = b.one(I_OWN_PAT, end)
    owners = owners if owners is not None else pat - nci
    assets, _ = b.one(I_ASSETS, end, False)
    eq, _ = b.one(I_EQ, end, False)
    if not assets or eq is None:
        return None
    mi = b.v(I_NCI, end, False)
    own, _ = b.one(I_OWN, end, False)
    other_eq = b.v(I_OTHER_EQ, end, False)
    own = (own if own is not None else eq - mi) - other_eq
    rev, _ = b.one(I_REV, end)
    P = {"RevenueFromOperations": rev if rev is not None else v(I_INTREV) + v(I_FEES), "InterestEarned": v(I_INTREV), "FinanceCosts": v(I_INTEXP),
         "OtherIncome": v(I_FEES), "ImpairmentOnFinancialInstruments": v(I_IMPAIR), "ProfitBeforeTax": b.v(I_PBT, end, True, pat + v(I_TAX)),
         "TaxExpense": v(I_TAX), "ProfitLossForPeriod": pat, "ProfitOrLossAttributableToOwnersOfParent": owners,     # coupons on other equity are rarely tagged apart
         "ProfitOrLossAttributableToNonControllingInterests": nci, "DividendsPaidClassifiedAsFinancingActivities": -abs(v(I_DIV))}
    Bd = {"Assets": assets, "EquityAndLiabilities": b.v(I_TOTAL, end, False, assets), "EquityAttributableToOwnersOfParent": own, "Equity": eq,
          "NonControllingInterest": mi, "PreferredShares": other_eq, "Loans": b.v(I_LOANS, end, False), "Deposits": b.v(I_DEPOS, end, False),
          "Borrowings": b.v(I_DEBT, end, False), "Investments": b.v(I_FIN_INV, end, False), "CashAndCashEquivalents": b.v(I_CASH, end, False)}
    return P, Bd


def ads_ratio(cik, accn, cache_dir):
    """How many company shares stand behind one share traded in New York, from the cover of its annual report.
    1 when what trades is the share itself; None when the cover names an ADS but not the number."""
    p = os.path.join(cache_dir, f"{cik}.txt")
    if os.path.exists(p):
        t = open(p).read()
    else:
        url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{accn.replace('-', '')}/R1.htm"
        try:
            raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30).read().decode("utf-8", "ignore")
        except Exception:                                     # noqa: BLE001
            raw = ""
        t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw)))
        open(p, "w").write(t)
        time.sleep(0.15)
    titles = re.findall(r"Title of 12\(b\) Security (.{0,200}?)(?= Trading Symbol| Security Exchange| No Trading| Entity | Document | Amendment|$)", t)
    ads = [x for x in titles if re.search(r"deposit[ao]ry|ADS|ADR", x, re.I)]     # Ecopetrol spells it "Depository"
    if not ads:
        return 1.0 if titles else None
    return _ratio_in(ads) or _ratio_in(_front_page(cik, accn, cache_dir))


def _front_page(cik, accn, cache_dir):
    """The first part of the annual report itself, where the cover lists each class of security and what an ADS stands for."""
    p = os.path.join(cache_dir, f"{cik}.front.txt")
    if not os.path.exists(p):
        t = ""
        try:
            idx = json.loads(urllib.request.urlopen(urllib.request.Request(f"https://www.sec.gov/Archives/edgar/data/{cik}/{accn.replace('-', '')}/index.json",
                                                                          headers={"User-Agent": UA}), timeout=30).read())
            docs = [i["name"] for i in idx["directory"]["item"] if re.search(r"\.htm$", i["name"], re.I) and not re.match(r"R\d+\.htm", i["name"])]
            docs.sort(key=lambda n: -int(next((i.get("size") or 0 for i in idx["directory"]["item"] if i["name"] == n), 0) or 0))
            if docs:
                q = urllib.request.Request(f"https://www.sec.gov/Archives/edgar/data/{cik}/{accn.replace('-', '')}/{docs[0]}", headers={"User-Agent": UA, "Range": "bytes=0-600000"})
                raw = urllib.request.urlopen(q, timeout=60).read().decode("utf-8", "ignore")
                t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw)))
        except Exception:                                     # noqa: BLE001
            pass
        open(p, "w").write(t)
        time.sleep(0.2)
    t = open(p).read()
    return re.findall(r"(?:American Deposit[ao]ry|ADSs?\b|ADRs?\b)[^.;]{0,160}?represent[^.;]{0,120}", t)[:5]


def _ratio_in(ads):
    for x in ads:
        m = re.search(r"(?:each|every)?\s*represent(?:s|ing)\s+(?:the right to receive\s+)?([\w\-\.,/ ]+?)\s+(?:of\s+(?:an?|one)\s+)?(?:ordinary|common|class|series|share|shares|[A-Z]\s+share|equity)", x, re.I)
        if m:
            w = m.group(1).strip().lower().replace(",", "")
            if re.fullmatch(r"\d+(?:\.\d+)?", w):
                return float(w)
            if w in WORDS:
                return float(WORDS[w])
            m2 = re.fullmatch(r"(\d+)/(\d+)", w)
            if m2:
                return int(m2[1]) / int(m2[2])
    return None


def fx_rate(cur, cache):
    """US dollars for one unit of `cur`, the latest close, from Yahoo Finance's chart."""
    if cur == "USD":
        return 1.0, None
    if cur not in cache:
        try:
            r = json.loads(B_get(f"https://query1.finance.yahoo.com/v8/finance/chart/{cur}USD=X?range=5d&interval=1d"))["chart"]["result"][0]["meta"]
            cache[cur] = (r["regularMarketPrice"], B.dt.datetime.utcfromtimestamp(r["regularMarketTime"]).date().isoformat())
        except Exception:                                     # noqa: BLE001
            cache[cur] = None
    return cache[cur]


def B_get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read()


def build(rec, doc, work, fx_cache):
    """Fill rec["years"] (in US$ million), rec["foreign"] and the share count divisor for a 20-F or 40-F filer. Returns the
    divisor for the share count, or None with rec["why"] set."""
    facts = doc.get("facts", {})
    ns = None
    for name in ("ifrs-full", "us-gaap"):
        g = facts.get(name, {})
        if any(_annual(g, t, u) for t in (I_PAT if name == "ifrs-full" else B.NET + B.WHOLE) for u in g.get(t, {}).get("units", {})):
            ns = name
            break
    if not ns:
        rec["why"] = "It reports to the SEC as a foreign company, and its yearly figures are not in the SEC's files in a form that can be read."
        return None
    g = facts[ns]
    cur = currency(g, I_PAT + I_REV if ns == "ifrs-full" else B.NET + B.WHOLE + B.REV)
    got = fx_rate(cur, fx_cache)
    if not cur or not got:
        rec["why"] = f"Its figures are in {cur or 'a currency'} that could not be turned into dollars today."
        return None
    fx, fx_day = got
    b = Book(g, cur)
    tags = I_PAT if ns == "ifrs-full" else B.NET + B.WHOLE
    ends = sorted({e for t in tags for e in _annual(g, t, cur)})
    ends = [e for e in ends if e >= "2020-06-30"][-5:]
    fn = (ifrs_fin_year if rec["finance"] else ifrs_year) if ns == "ifrs-full" else (B.fin_year if rec["finance"] else B.year)
    years, accn = [], None
    for e in ends:
        y = fn(b, e)
        if not y:
            continue
        P, Bd = y
        P = {k: round(x * fx, 3) for k, x in P.items()}
        Bd = {k: round(x * fx, 3) for k, x in Bd.items()}
        a = next((s[e][1] for t in tags for s in [_annual(g, t, cur)] if e in s), None)
        accn = a or accn
        years.append({"end": e, "P": P, "B": Bd, "days": 365, "aud": "A", "url": f"https://www.sec.gov/Archives/edgar/data/{rec['cik']}/{(a or '').replace('-', '')}/"})
    if not years:
        rec["why"] = "It reports to the SEC as a foreign company, and its yearly figures are not in the SEC's files in a form that can be read."
        return None
    os.makedirs(os.path.join(work, "cover"), exist_ok=True)
    form = form_of(g, tags, cur, accn)
    ratio = ads_ratio(rec["cik"], accn, os.path.join(work, "cover"))
    if not ratio and form == "10-K":                     # a 10-K cover with no listed class (registered under 12(g)): the share itself trades
        ratio = 1.0
    if not ratio:
        rec["why"] = "What trades in New York is a depositary receipt, and its annual report does not say how many of the company's shares stand behind each one."
        return None
    rec["years"] = years
    rec["foreign"] = {"currency": cur, "fx": fx, "fx_date": fx_day, "ratio": ratio, "basis": "IFRS" if ns == "ifrs-full" else "US GAAP", "form": form}
    return ratio


def form_of(g, tags, cur, accn):
    """The form of the latest annual report used: 20-F, 40-F or 10-K."""
    forms = [f.get("form", "").split("/")[0] for t in tags for f in g.get(t, {}).get("units", {}).get(cur, []) if f.get("accn") == accn]
    return next((x for x in ("10-K", "40-F", "20-F") if x in forms), "20-F")


def shares_from_eps(rec, doc):
    """Shares in millions as profit over profit a share, in the latest year, when the cover's count cannot be read."""
    f = rec.get("foreign") or {}
    cur = f.get("currency")
    for ns, pat_tags, eps_tags in (("ifrs-full", I_OWN_PAT, ["BasicEarningsLossPerShare", "DilutedEarningsLossPerShare"]),
                                   ("us-gaap", B.NET, ["EarningsPerShareBasic", "EarningsPerShareDiluted"])):
        g = doc.get("facts", {}).get(ns, {})
        pat = {}
        for t in pat_tags:
            pat.update({k: v for k, v in _annual(g, t, cur).items() if k not in pat})
        for t in eps_tags:
            eps = _annual(g, t, f"{cur}/shares")
            both = sorted(set(pat) & set(eps))
            if both and eps[both[-1]][0] and pat[both[-1]][0] / eps[both[-1]][0] > 0:
                return pat[both[-1]][0] / eps[both[-1]][0] / B.M, both[-1], "its profit over its profit a share in the latest year"
    return None, None, None

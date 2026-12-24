"""Step 2 for US companies. Each company's 10-K figures (SEC companyfacts, US GAAP) are put on the same lines the Indian
filings use, so one pipeline models both. Amounts are in US$ million and shares in millions, which keeps
price x shares in the same unit as the statements, exactly as rupees and crore do for India.

Only annual figures from 10-K reports are used. When a later 10-K restates a year, the later figure wins, so the years
compare like for like. US banks, insurers, REITs and funds are kept with no model, as their accounts need their own.

    python -m tools.us.build WORKDIR      writes data/us/*.json.gz
"""
import collections
import datetime as dt
import gzip
import json
import math
import os
import sys
import zipfile

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "us")
SHARDS = 16
M = 1e6

# first tag with a figure for the year wins
REV = ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet",
       "SalesRevenueGoodsNet", "RevenuesNetOfInterestExpense"]
COGS = ["CostOfGoodsAndServicesSold", "CostOfRevenue", "CostOfGoodsSold", "CostOfGoodsAndServiceExcludingDepreciationDepletionAndAmortization", "CostOfServices"]
OPINC = ["OperatingIncomeLoss"]
COSTS = ["CostsAndExpenses", "OperatingCostsAndExpenses"]
DEP = ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization", "DepreciationAmortizationAndAccretionNet", "DepreciationAmortizationAndOther",
       "DepreciationDepletionAndAmortizationPropertyPlantAndEquipment"]
DEP_PARTS = (["Depreciation", "DepreciationNonproduction"], ["AmortizationOfIntangibleAssets"])
AMORT = ["AmortizationOfIntangibleAssets", "AmortizationOfAcquiredIntangibleAssets"]
INT = ["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt", "InterestAndDebtExpense", "InterestExpenseOperating",
       "InterestPaidNet", "InterestPaid"]                # some stopped showing the charge; the cash paid stands in
TAX = ["IncomeTaxExpenseBenefit"]
ASSOC = ["IncomeLossFromEquityMethodInvestments"]
NET = ["NetIncomeLoss"]
WHOLE = ["ProfitLoss"]
NCI = ["NetIncomeLossAttributableToNoncontrollingInterest", "MinorityInterestInNetIncomeLossOfConsolidatedEntities"]
DISC = ["IncomeLossFromDiscontinuedOperationsNetOfTax", "IncomeLossFromDiscontinuedOperationsNetOfTaxAttributableToReportingEntity"]
STAFF = ["LaborAndRelatedExpense"]
CFO = ["NetCashProvidedByUsedInOperatingActivities"]
CFI = ["NetCashProvidedByUsedInInvestingActivities"]
CFF = ["NetCashProvidedByUsedInFinancingActivities"]
CAPEX = ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"]
SOFT = ["PaymentsToAcquireIntangibleAssets", "PaymentsToDevelopSoftware"]
DIV = ["PaymentsOfDividends", "PaymentsOfDividendsCommonStock"]
BORROW = ["ProceedsFromIssuanceOfLongTermDebt", "ProceedsFromIssuanceOfDebt", "ProceedsFromIssuanceOfSeniorLongTermDebt"]
REPAY = ["RepaymentsOfLongTermDebt", "RepaymentsOfDebt", "RepaymentsOfSeniorDebt"]
BUYBACK = ["PaymentsForRepurchaseOfCommonStock", "PaymentsForRepurchaseOfEquity"]
ISSUE = ["ProceedsFromIssuanceOfCommonStock", "ProceedsFromStockOptionsExercised"]
SHORTNET = ["ProceedsFromRepaymentsOfShortTermDebt", "ProceedsFromRepaymentsOfCommercialPaper"]
CHG = ["CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecreaseExcludingExchangeRateEffect",
       "CashAndCashEquivalentsPeriodIncreaseDecreaseExcludingExchangeRateEffect",
       "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecreaseIncludingExchangeRateEffect", "CashAndCashEquivalentsPeriodIncreaseDecrease"]
FX = ["EffectOfExchangeRateOnCashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", "EffectOfExchangeRateOnCashAndCashEquivalents",
      "EffectOfExchangeRateOnCashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsIncludingDisposalGroupAndDiscontinuedOperations"]

ASSETS = ["Assets"]
TOTAL = ["LiabilitiesAndStockholdersEquity"]
LIAB = ["Liabilities"]
OWN = ["StockholdersEquity"]
EQ = ["StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"]
MIN = ["MinorityInterest"]
CASH = ["CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsAndShortTermInvestments", "Cash"]
STI = ["ShortTermInvestments", "MarketableSecuritiesCurrent", "AvailableForSaleSecuritiesDebtSecuritiesCurrent", "OtherShortTermInvestments"]
LTI = ["MarketableSecuritiesNoncurrent", "LongTermInvestments", "AvailableForSaleSecuritiesDebtSecuritiesNoncurrent", "OtherLongTermInvestments"]
REC = ["AccountsReceivableNetCurrent", "ReceivablesNetCurrent", "AccountsNotesAndLoansReceivableNetCurrent"]
INV = ["InventoryNet", "InventoryFinishedGoodsNetOfReserves"]
PPE = ["PropertyPlantAndEquipmentNet", "PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization"]
INTANG = ["IntangibleAssetsNetExcludingGoodwill", "FiniteLivedIntangibleAssetsNet"]
GOOD = ["Goodwill"]
EQM = ["EquityMethodInvestments", "LongTermInvestmentsAndReceivablesNet"]
CA, CL = ["AssetsCurrent"], ["LiabilitiesCurrent"]
PAY = ["AccountsPayableCurrent", "AccountsPayableAndAccruedLiabilitiesCurrent", "AccountsPayableTradeCurrent"]
LTD = ["LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations", "LongTermDebtNoncurrentAndFinanceLeaseLiabilityNoncurrent", "SeniorLongTermNotes"]
LTD_ALL = ["LongTermDebt", "DebtAndCapitalLeaseObligations"]
LTD_CUR = ["LongTermDebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent", "DebtCurrent"]
STD = ["CommercialPaper", "ShortTermBorrowings", "OtherShortTermBorrowings"]
LEASE = ["OperatingLeaseLiabilityNoncurrent"]
LEASE_FIN = ["FinanceLeaseLiabilityNoncurrent"]
CAPSTOCK = ["CommonStockValue"]
TEMP = ["TemporaryEquityCarryingAmountAttributableToParent", "RedeemableNoncontrollingInterestEquityCarryingAmount", "TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterests"]

# SIC codes whose accounts need their own model
FINANCE = {**{c: "bank" for c in range(6000, 6200)}, **{c: "insurer" for c in range(6300, 6412)}, 6726: "fund", 6798: "REIT", 6792: "fund", 6799: "fund",
           6211: "broker", 6282: "asset manager", 6221: "broker", 6770: "blank cheque company"}


def facts_of(doc):
    g = doc.get("facts", {}).get("us-gaap", {})
    return g, doc.get("facts", {}).get("dei", {})


def annual(g, tag, unit="USD"):
    """{fiscal year end: (value, accession, filed)} from 10-K reports, durations of about a year, the latest filing winning."""
    out = {}
    for f in g.get(tag, {}).get("units", {}).get(unit, []):
        if not f.get("form", "").startswith("10-K") or "start" not in f:
            continue
        d = (dt.date.fromisoformat(f["end"]) - dt.date.fromisoformat(f["start"])).days
        if not 350 <= d <= 380:
            continue
        k = f["end"]
        if k not in out or f["filed"] > out[k][2]:
            out[k] = (f["val"], f["accn"], f["filed"])
    return out


def instant(g, tag, unit="USD"):
    out = {}
    for f in g.get(tag, {}).get("units", {}).get(unit, []):
        if not f.get("form", "").startswith("10-K") or "start" in f:
            continue
        k = f["end"]
        if k not in out or f["filed"] > out[k][2]:
            out[k] = (f["val"], f["accn"], f["filed"])
    return out


class Book:
    def __init__(self, g):
        self.g, self.cache = g, {}

    def _s(self, tag, dur):
        if (tag, dur) not in self.cache:
            self.cache[(tag, dur)] = (annual if dur else instant)(self.g, tag)
        return self.cache[(tag, dur)]

    def one(self, tags, end, dur=True):
        """(value in US$ million, tag) or (None, None)."""
        for t in tags:
            v = self._s(t, dur).get(end)
            if v is not None:
                return v[0] / M, t
        return None, None

    def v(self, tags, end, dur=True, default=0.0):
        x, _ = self.one(tags, end, dur)
        return default if x is None else x


def year(b: Book, end: str):
    v = lambda tags, d=True: b.v(tags, end, d)
    rev, _ = b.one(REV, end)
    if rev is None:
        return None
    op, _ = b.one(OPINC, end)
    costs, _ = b.one(COSTS, end)
    whole, _ = b.one(WHOLE, end)
    net, _ = b.one(NET, end)
    nci = v(NCI)
    if whole is None and net is None:
        return None
    pat = whole if whole is not None else net + nci
    tax, assoc, disc, fin = v(TAX), v(ASSOC), v(DISC), v(INT)
    dep, _t = b.one(DEP, end)
    if dep is None:                                      # some file the two halves apart
        dep = v(DEP_PARTS[0]) + v(DEP_PARTS[1])
    if op is None:
        op = rev - costs if costs is not None else pat + tax - assoc - disc + fin
    # Intangibles bought with other companies wear off in the accounts but are never bought again. Their amortisation is
    # set apart as a one-off, and the intangibles sit with goodwill, so the rules do not plan to replace them.
    amort, _a = b.one(AMORT, end)
    amort = amort if amort is not None and 0 < amort < dep else 0.0
    pbt = pat + tax - assoc - disc                       # before tax and before the share of associates, from the profit itself
    oth = pbt - op + fin                                 # everything between operating profit and profit before tax, interest put back
    dep -= amort
    total_cost = rev - op - amort                        # every operating cost, depreciation included, amortisation of what was bought not
    goods = min(v(COGS), total_cost)
    staff = 0.0
    other = total_cost - goods - dep
    if other < 0:                                        # depreciation sits inside cost of sales
        goods, other = max(0.0, goods + other), 0.0
    P = {"RevenueFromOperations": rev, "CostOfMaterialsConsumed": goods, "EmployeeBenefitExpense": staff, "OtherExpenses": other,
         "DepreciationDepletionAndAmortisationExpense": dep, "OtherIncome": oth, "FinanceCosts": fin, "ProfitBeforeTax": pbt + assoc + disc,
         "ShareOfProfitLossOfAssociatesAndJointVenturesAccountedForUsingEquityMethod": assoc, "ProfitLossFromDiscontinuedOperationsAfterTax": disc,
         "ExceptionalItemsBeforeTax": -amort, "TaxExpense": tax, "ProfitLossForPeriod": pat, "ProfitOrLossAttributableToOwnersOfParent": pat - nci,
         "ProfitOrLossAttributableToNonControllingInterests": nci,
         "CashFlowsFromUsedInOperatingActivities": v(CFO), "CashFlowsFromUsedInInvestingActivities": v(CFI), "CashFlowsFromUsedInFinancingActivities": v(CFF),
         "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities": -v(CAPEX), "PurchaseOfIntangibleAssetsClassifiedAsInvestingActivities": -v(SOFT),
         "ProceedsFromBorrowingsClassifiedAsFinancingActivities": v(BORROW) + max(0.0, v(SHORTNET)),
         "RepaymentsOfBorrowingsClassifiedAsFinancingActivities": v(REPAY) + max(0.0, -v(SHORTNET)),
         "DividendsPaidClassifiedAsFinancingActivities": -v(DIV), "PaymentsToAcquireOrRedeemEntitysShares": -v(BUYBACK), "ProceedsFromIssuingShares": v(ISSUE)}
    chg, _ = b.one(CHG, end)
    if chg is not None:
        P["IncreaseDecreaseInCashAndCashEquivalentsBeforeEffectOfExchangeRateChanges"] = chg if "Excluding" in _ else chg - v(FX)
    w = lambda tags: b.v(tags, end, False)
    assets, _ = b.one(ASSETS, end, False)
    if not assets:
        return None
    own = w(OWN)
    eq, _ = b.one(EQ, end, False)
    mi = w(MIN)
    eq = eq if eq is not None else own + mi
    temp = w(TEMP)                                       # redeemable shares between debt and equity: counted with liabilities
    total = b.v(TOTAL, end, False, assets)
    liab, _ = b.one(LIAB, end, False)
    lt, _ = b.one(LTD, end, False)
    cur = w(LTD_CUR) + w(STD)
    if lt is None:
        lt = max(0.0, w(LTD_ALL) - w(LTD_CUR))
    B = {"Assets": assets, "EquityAndLiabilities": total, "Equity": eq, "EquityAttributableToOwnersOfParent": own, "NonControllingInterest": mi,
         "Liabilities": liab if liab is not None else total - eq, "CashAndCashEquivalents": w(CASH), "CurrentInvestments": w(STI),
         "NoncurrentInvestments": w(LTI), "TradeReceivablesCurrent": w(REC), "Inventories": w(INV), "PropertyPlantAndEquipment": w(PPE),
         "OtherIntangibleAssets": 0.0 if amort else w(INTANG), "Goodwill": w(GOOD) + (w(INTANG) if amort else 0.0), "InvestmentsAccountedForUsingEquityMethod": w(EQM), "CurrentAssets": w(CA),
         "CurrentLiabilities": w(CL), "TradePayablesCurrent": w(PAY), "BorrowingsCurrent": cur, "BorrowingsNoncurrent": lt + w(LEASE_FIN),
         "OtherNoncurrentFinancialLiabilities": w(LEASE), "EquityShareCapital": w(CAPSTOCK), "OtherEquity": own - w(CAPSTOCK)}
    if liab is not None and temp and abs(liab + eq + temp - total) < abs(liab + eq - total):
        B["Liabilities"] = liab + temp
    B = {k: round(x, 3) for k, x in B.items()}
    P = {k: round(x, 3) for k, x in P.items()}
    return P, B


def shares(dei, g):
    """Shares outstanding on the cover of the latest report, every class added up, in millions."""
    rows = dei.get("EntityCommonStockSharesOutstanding", {}).get("units", {}).get("shares", [])
    where = "the cover of its latest SEC report"
    if not rows:                                     # some put each class on the cover separately, which these files leave out
        rows = g.get("CommonStockSharesOutstanding", {}).get("units", {}).get("shares", [])
        where = "the balance sheet of its latest SEC report"
    if not rows:                                     # every class apart there too: the average count of the latest quarter
        rows = [f for f in g.get("WeightedAverageNumberOfDilutedSharesOutstanding", {}).get("units", {}).get("shares", [])
                if "start" in f and 80 <= (dt.date.fromisoformat(f["end"]) - dt.date.fromisoformat(f["start"])).days <= 100]
        where = "the average count, after options, in the latest quarter it reported"
    if not rows:
        return None, None, None
    last = max(rows, key=lambda f: (f["end"], f["filed"]))
    tot = sum(f["val"] for f in rows if f["accn"] == last["accn"] and f["end"] == last["end"])
    return tot / M, last["end"], where


def market(px, gspc_weeks, today):
    """Yahoo weekly chart -> the market record the model reads."""
    r = px["chart"]["result"][0]
    meta, ts, q = r["meta"], r.get("timestamp") or [], r["indicators"]["quote"][0]
    adj = (r["indicators"].get("adjclose") or [{}])[0].get("adjclose")
    closes = q["close"]
    wk = {dt.datetime.utcfromtimestamp(t).date().isoformat(): c for t, c in zip(ts, closes) if c is not None}
    divs = sorted((dt.datetime.utcfromtimestamp(d["date"]).date().isoformat(), round(d["amount"], 4)) for d in (r.get("events", {}).get("dividends") or {}).values())
    splits = sorted((dt.datetime.utcfromtimestamp(s["date"]).date().isoformat(), s["numerator"] / s["denominator"], f"{s['numerator']:g}-for-{s['denominator']:g} split")
                    for s in (r.get("events", {}).get("splits") or {}).values())
    date = dt.datetime.utcfromtimestamp(meta["regularMarketTime"]).date().isoformat()
    return {"date": date, "price": round(meta["regularMarketPrice"], 2), "hi": meta.get("fiftyTwoWeekHigh"), "lo": meta.get("fiftyTwoWeekLow"),
            "divs": [list(d) for d in divs], "splits": [list(s) for s in splits], "wk_map": wk}


def beta(wk, idx):
    days = sorted(set(wk) & set(idx))
    pairs = []
    for a, b in zip(days, days[1:]):
        if (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days <= 11:
            pairs.append((wk[b] / wk[a] - 1, idx[b] / idx[a] - 1))
    if len(pairs) < 52:
        return None, len(pairs)
    mx, my = sum(p[1] for p in pairs) / len(pairs), sum(p[0] for p in pairs) / len(pairs)
    cov = sum((p[0] - my) * (p[1] - mx) for p in pairs)
    var = sum((p[1] - mx) ** 2 for p in pairs)
    return round(cov / var, 3), len(pairs)


SMALL = {"Inc", "Corp", "Co", "Ltd", "Plc", "Llc", "Lp", "Nv", "Sa", "Ag", "Se", "Of", "And", "The", "De"}
TITLE = {"CO", "INC", "COM", "THE", "AND", "OF", "DE", "LTD", "NEW", "LLC", "ONE", "OIL", "GAS", "ELI", "BIO", "AIR", "CAT", "CAP", "FOX", "BOX", "ICE", "SUN", "RED", "WEB"}
FIXED = {"JPMORGAN": "JPMorgan", "MCDONALDS": "McDonald's", "MCKESSON": "McKesson", "PAYPAL": "PayPal", "ADP": "ADP", "PEPSICO": "PepsiCo", "EBAY": "eBay"}
KEEP = {"AT&T", "IBM", "3M", "CVS", "UPS", "HCA", "AMD", "NVIDIA", "PG&E", "II", "III", "USA", "US", "NV", "SA", "AG", "SE", "PLC", "LP", "L.P.", "PJSC"}


def tidy(name: str) -> str:
    """SEC names often come in capitals: MICROSOFT CORP becomes Microsoft Corp. Short known forms stay as they are."""
    import re
    name = re.sub(r"\s*/[A-Za-z]{2,3}/?$", "", name.strip()).strip(" /")
    out = []
    for w in name.split():
        if w in FIXED:
            out.append(FIXED[w])
        elif w in KEEP or not w.isupper() or (len(w) <= 3 and w.isalpha() and w not in TITLE):
            out.append(w)
        else:
            out.append(w.title().replace("'S", "'s").replace("’S", "’s"))
        if len(out) > 1 and out[-1].lower() in ("of", "and", "the", "for"):
            out[-1] = out[-1].lower()
    return " ".join(out)


def industry(sic: str) -> str:
    s = (sic or "").title().replace(", Nec", "").replace(" Nec", "").replace(", Etc.", "").replace("Etc.", "").strip(" ,")
    s = s.replace("Services-", "").replace("Retail-", "Retail, ").replace("Wholesale-", "Wholesale, ")
    return s or None


def main() -> None:
    work = sys.argv[1]
    pick = json.load(open(os.path.join(work, "pick.json")))
    z = zipfile.ZipFile(os.path.join(work, "companyfacts.zip"))
    names = set(z.namelist())
    g0 = json.load(open(os.path.join(work, "px", "_GSPC.json")))["chart"]["result"][0]
    idx = {dt.datetime.utcfromtimestamp(t).date().isoformat(): c for t, c in zip(g0["timestamp"], g0["indicators"]["quote"][0]["close"]) if c is not None}
    weeks = sorted(idx)
    shards, stats = collections.defaultdict(dict), collections.Counter()
    for c in pick:
        sub = json.load(open(os.path.join(work, "sub", f"{c['cik']}.json")))
        fn = f"CIK{c['cik']:010d}.json"
        rec = {"id": "us-" + c["ticker"].lower().replace(".", "-"), "sym": c["ticker"], "name": tidy(sub.get("name") or c["name"]), "industry": industry(sub.get("sicDescription")),
               "listed": None, "basis": "C", "kind": None, "years": [], "cc": "US", "cik": c["cik"], "exchange": c["exchange"]}
        sic = int(sub.get("sic") or 0)
        rec["finance"] = FINANCE.get(sic)
        doc = json.loads(z.read(fn)) if fn in names else {}
        g, dei = facts_of(doc)
        if not g:
            rec["why"] = "It files its accounts with the SEC under IFRS or as a foreign issuer, not in the US GAAP 10-K form these models read."
            stats["no us-gaap"] += 1
        else:
            b = Book(g)
            ends = sorted(set(annual(g, "NetIncomeLoss")) | set(annual(g, "ProfitLoss")))
            ends = [e for e in ends if e >= "2020-06-30"][-5:]
            for e in ends:
                got = year(b, e)
                if got is None:
                    continue
                P, B = got
                accn = (annual(g, "NetIncomeLoss").get(e) or annual(g, "ProfitLoss").get(e))[1]
                rec["years"].append({"end": e, "P": P, "B": B, "days": (dt.date.fromisoformat(e) - dt.date.fromisoformat(e)).days or 365, "aud": "A",
                                     "url": f"https://www.sec.gov/Archives/edgar/data/{c['cik']}/{accn.replace('-', '')}/"})
            if not rec["years"] and not rec["finance"]:
                forms = {f.get("form") for t in list(g.values())[:40] for u in t.get("units", {}).values() for f in u}
                rec["why"] = ("It reports to the SEC as a foreign company, on form 20-F or 40-F, not the 10-K these models read." if forms & {"20-F", "40-F", "20-F/A", "6-K"}
                              else "The SEC holds no full-year 10-K figures for it in the standard form.")
            if rec["finance"]:
                rec["years"] = []                    # their accounts do not fit the lines an industrial company files
            rec["kind"] = None if rec["finance"] or not rec["years"] else "ordinary"
            sh, sh_date, sh_src = shares(dei, g)
            pxp = os.path.join(work, "px", c["ticker"] + ".json")
            files_10k = bool(annual(g, "NetIncomeLoss") or annual(g, "ProfitLoss"))
            if not files_10k and not rec.get("why"):
                rec["why"] = "It reports to the SEC as a foreign company, on form 20-F or 40-F, not the 10-K these models read."
            if sh and files_10k and os.path.exists(pxp):     # a foreign company's share count is of its home shares, not of what trades here
                try:
                    mk = market(json.load(open(pxp)), weeks, None)
                except (KeyError, TypeError, IndexError):
                    mk = None
                if mk:
                    wk = mk.pop("wk_map")
                    bt, nweeks = beta(wk, idx)
                    mk.update(beta=bt, weeks=nweeks, shares=round(sh, 4), shares_date=sh_date, shares_src=sh_src, face=None, wk=[wk.get(d) for d in weeks])
                    rec["m"] = mk
        stats[rec["kind"] or rec["finance"] or "none"] += 1
        shards[sum(map(ord, rec["id"])) % SHARDS][rec["id"]] = rec
    os.makedirs(OUT, exist_ok=True)
    for i in range(SHARDS):
        with open(os.path.join(OUT, f"{i:02d}.json.gz"), "wb") as f:
            f.write(gzip.compress(json.dumps(shards[i], separators=(",", ":")).encode(), 9, mtime=0))
    json.dump({"weeks": weeks, "index": [idx[d] for d in weeks], "index_name": "S&P 500"}, open(os.path.join(OUT, "market.json"), "w"))
    print(dict(stats))


if __name__ == "__main__":
    main()

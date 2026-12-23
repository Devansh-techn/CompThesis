"""CompThesis web API (FastAPI).

Thin layer over the engine: every number comes from the same functions as the Excel model and the PDF report.
Run:  uvicorn api.app:app --reload        (from the project root; serves web/dist at / when it has been built)
"""
from __future__ import annotations

import csv
import dataclasses
import datetime as dt
import json
import os
import tempfile
from functools import lru_cache
from typing import Dict, List, Optional

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from compthesis.analytics import implied_growth_cagr, implied_terminal_growth, implied_wacc
from compthesis.forecast import forecast
from compthesis.ratios import ratios
from compthesis.reported import tieout_failures
from compthesis.schema import load_project, validate
from compthesis.valuation import DEFAULT_SCENARIOS, Scenario, apply_scenario, run_dcf, run_scenarios

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.environ.get("COMPTHESIS_DATA", os.path.join(ROOT, "data"))
OUT = os.environ.get("COMPTHESIS_OUT", os.path.join(ROOT, "out"))
# Public hosting: no uploads from strangers and no calls to a local model.
PUBLIC = os.environ.get("COMPTHESIS_PUBLIC", "").lower() in ("1", "true", "yes")

app = FastAPI(title="CompThesis API", version="0.11")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def headers(request, call_next):
    r = await call_next(request)
    r.headers.setdefault("X-Content-Type-Options", "nosniff")
    r.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    r.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    if request.url.path.startswith("/assets/"):          # file names carry a content hash
        r.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return r


# ------------------------------------------------------------------ helpers
def _company_dirs() -> Dict[str, str]:
    out = {}
    for d in sorted(os.listdir(DATA)):
        if os.path.isfile(os.path.join(DATA, d, "project.json")):
            out[d] = os.path.join(DATA, d)
    return out


def _dir(cid: str) -> str:
    dirs = _company_dirs()
    if cid not in dirs:
        raise HTTPException(404, f"Unknown company '{cid}'")
    return dirs[cid]


@lru_cache(maxsize=16)
def _engine(cid: str, mtime: float):
    """Load and run a project once per file version (mtime is part of the cache key)."""
    p = load_project(os.path.join(_dir(cid), "project.json"))
    fin = forecast(p.hist, p.drivers)
    res = run_dcf(fin, p.valuation)
    scen, weighted = run_scenarios(p.hist, p.drivers, p.valuation, p.scenarios or DEFAULT_SCENARIOS)
    return p, fin, res, scen, weighted


def _engine_kind(cid: str) -> str:
    raw = json.load(open(os.path.join(_dir(cid), "project.json"), encoding="utf-8"))
    return raw.get("company", {}).get("engine", "fcff")


def _content(c: Dict, fill) -> Dict:
    """Report narrative with its {{placeholders}} filled from the model run."""
    return {"headline": fill(c.get("headline", "")), "subtitle": c.get("subtitle"), "sector": c.get("sector"),
            "short_name": c.get("short_name"),
            "thesis": [{"title": t["title"], "text": fill(t["text"])} for t in c.get("thesis", [])],
            "risks_upside": [fill(x) for x in c.get("risks_upside", [])],
            "risks_downside": [fill(x) for x in c.get("risks_downside", [])]}


@lru_cache(maxsize=16)
def _bank(cid: str, mtime: float):
    from compthesis.bank import (implied_cost_of_equity, implied_long_run_roe, load_bank, sensitivity,
                                 value_bank)
    path = os.path.join(_dir(cid), "project.json")
    raw, h, d, vi = load_bank(path)
    r = value_bank(h, d, vi)
    content = {}
    if os.path.exists(os.path.join(_dir(cid), "report_content.json")):
        from compthesis.bank_report import BankReportData
        try:
            rd = BankReportData(path)
            content = _content(rd.content, rd.fill)
        except Exception as e:
            content = {"error": str(e)}
    return (raw, h, d, vi, r, sensitivity(h, d, vi), implied_long_run_roe(h, d, vi), implied_cost_of_equity(h, d, vi), content)


def _bank_stamp(cid: str) -> float:
    base = _dir(cid)
    return max(os.path.getmtime(os.path.join(base, f)) for f in os.listdir(base) if f.endswith(".json"))


def _bank_payload(cid: str) -> Dict:
    raw, h, d, vi, r, sens, imp, imp_ke, content = _bank(cid, _bank_stamp(cid))
    der = h.derived()
    return {"id": cid, "engine": "bank", "name": raw["company"]["name"], "ticker": raw["company"]["ticker"],
            "hist_years": h.years, "years": r.years,
            "history": {k: [_r(x, 4) for x in v] for k, v in der.items()},
            "forecast": {k: [_r(x, 4) for x in v] for k, v in r.rows.items()},
            "drivers": d, "driver_notes": raw.get("assumption_notes", {}), "valuation_notes": raw.get("valuation_notes", {}),
            "valuation": {"value_per_share": _r(r.value_per_share, 2), "value_per_share_fye": _r(r.value_per_share_fye, 2),
                          "price": r.price, "upside": _r(r.upside), "rating": r.rating, "ke": _r(r.ke),
                          "terminal_growth": vi.terminal_growth, "long_run_roe": vi.long_run_roe, "beta": vi.beta,
                          "risk_free_rate": vi.risk_free_rate,
                          "bv0": _r(r.bv0, 1), "pv_ri": _r(r.pv_ri, 1), "pv_terminal_premium": _r(r.pv_terminal_premium, 1),
                          "bank_equity_value": _r(r.bank_equity_value, 1), "subsidiaries_value": _r(r.subsidiaries_value, 1),
                          "subsidiaries": r.subsidiaries_detail, "holdco_discount": vi.holdco_discount,
                          "equity_value": _r(r.equity_value, 1), "pb_at_price": _r(r.pb_implied_by_price, 3),
                          "justified_pb": _r(r.justified_pb_lr, 3), "implied_long_run_roe": _r(imp), "implied_ke": _r(imp_ke),
                          "warnings": r.warnings},
            "sensitivity": {"ke": sens["ke"], "roe_lr": sens["roe_lr"], "grid": [[_r(x, 1) for x in row] for row in sens["grid"]]},
            "market": _market(_dir(cid)), "files": _files(cid, raw["company"]["ticker"]), "peers": _bank_peers(cid, vi),
            "content": content}


def _bank_peers(cid: str, vi) -> Optional[Dict]:
    from compthesis.bank_peers import load_peers, metrics
    pr = load_peers(_dir(cid))
    if not pr:
        return None
    m = metrics(pr, vi.risk_free_rate, vi.equity_risk_premium, vi.terminal_growth)
    keep = ("ticker", "name", "mcap", "pb", "pe", "roe", "gnpa", "beta", "ke_capm", "ke_implied")
    return {"subject": pr["subject"], "basis": pr["basis"], "rows": [{k: r[k] for k in keep} for r in m["rows"]],
            "median": m["median"], "implied": m["implied"]}


def _run(cid: str):
    base = _dir(cid)
    stamp = max(os.path.getmtime(os.path.join(base, f)) for f in os.listdir(base) if f.endswith(".json"))
    return _engine(cid, stamp)


def _r(x, d=4):
    return None if x is None else round(float(x), d)


def _valuation_block(res, vi) -> Dict:
    return {
        "value_per_share": _r(res.value_per_share, 2), "value_per_share_fye": _r(res.value_per_share_fye, 2),
        "price": res.price, "upside": _r(res.upside), "rating": res.rating,
        "wacc": _r(res.wacc), "ke": _r(res.ke), "terminal_growth": _r(res.terminal_growth), "ronic": _r(res.ronic),
        "beta": vi.beta, "risk_free_rate": vi.risk_free_rate, "equity_risk_premium": vi.equity_risk_premium,
        "enterprise_value": _r(res.enterprise_value, 1), "equity_value": _r(res.equity_value, 1),
        "pv_explicit": _r(res.sum_pv_fcff, 1), "pv_fade": _r(getattr(res, "pv_stage2", 0.0), 1),
        "pv_terminal": _r(res.pv_terminal_value, 1),
        "bridge": {"debt": _r(-res.total_debt, 1), "cash_and_investments": _r(res.cash + res.investments, 1),
                   "associates": _r(res.investments_in_associates, 1), "minority_interest": _r(-res.minority_interest, 1),
                   "other_debt_like": _r(-res.other_debt_like, 1)},
        "beyond_forecast_share": _r(res.tv_share_of_ev), "terminal_only_share": _r(getattr(res, "terminal_only_share", None)),
        "shares": res.shares, "warnings": res.warnings,
    }


# ------------------------------------------------------------------ endpoints
@app.get("/api/health")
def health():
    return {"ok": True, "companies": len(_company_dirs()), "features": {"extract": not PUBLIC, "local_ai": not PUBLIC}}


@app.get("/api/companies")
def companies() -> List[Dict]:
    out = []
    for cid in _company_dirs():
        try:
            if _engine_kind(cid) == "bank":
                b = _bank_payload(cid)
                v = b["valuation"]
                out.append({"id": cid, "name": b["name"], "ticker": b["ticker"], "price": v["price"], "engine": "bank",
                            "method": "Residual income", "price_date": _price_date(cid, v["price"]),
                            "value_per_share": v["value_per_share"], "upside": v["upside"], "rating": v["rating"], "weighted": None,
                            "low": b["sensitivity"]["grid"][2][4], "high": b["sensitivity"]["grid"][2][0], **_card(cid, b["files"])})
                continue
            p, fin, res, scen, weighted = _run(cid)
            out.append({"id": cid, "name": p.company, "ticker": p.ticker, "price": res.price,
                        "method": "Three-stage DCF", "price_date": _price_date(cid, res.price),
                        "value_per_share": _r(res.value_per_share, 2), "upside": _r(res.upside), "rating": res.rating,
                        "weighted": _r(weighted, 2), "low": _r(min(o.dcf.value_per_share for o in scen), 2),
                        "high": _r(max(o.dcf.value_per_share for o in scen), 2), **_card(cid, _files(cid, p))})
        except Exception as e:  # a broken project must not hide the others
            out.append({"id": cid, "error": str(e)})
    return out


@app.get("/api/companies/{cid}")
def company(cid: str) -> Dict:
    if _engine_kind(cid) == "bank":
        return _bank_payload(cid)
    p, fin, res, scen, weighted = _run(cid)
    base = _dir(cid)
    rat = ratios(fin)
    H = fin.n_hist
    keys = ["revenue", "ebitda", "ebit", "net_income", "net_income_owners", "cfo", "capex", "cash", "investments",
            "total_debt", "equity", "nwc", "net_ppe"]
    fin_rows = {k: [_r(v, 2) for v in fin.r[k]] for k in keys if k in fin.r}
    fin_rows["fcf"] = [_r(fin.r["cfo"][i] - fin.r["capex"][i], 2) for i in range(fin.n)]
    fin_rows["eps"] = [_r(fin.r["net_income_owners"][i] / res.shares, 2) for i in range(fin.n)]
    ratio_rows = {k: [_r(v) for v in rat[k]] for k in ("gross_margin", "ebitda_margin", "roe", "roce", "receivable_days",
                                                       "inventory_days", "payable_days", "net_debt_to_ebitda") if k in rat}
    issues = [str(i) for i in validate(p.hist)]
    tie = tieout_failures(p.reported, p.hist) if p.reported else []
    seg = None
    if p.segments:
        fc = p.segments.forecast(p.hist.r["revenue"][-1])
        seg = {"names": p.segments.names, "base_year": max(next(iter(p.segments.history.values()))),
               "history": p.segments.history, "forecast": {n: [_r(v, 1) for v in fc[n]] for n in p.segments.names},
               "growth": {n: [_r(v) for v in p.segments.segment_growth(n)] for n in p.segments.names}}
    content = {}
    cpath = os.path.join(base, "report_content.json")
    if os.path.exists(cpath):
        c = json.load(open(cpath, encoding="utf-8"))
        from compthesis.report import ReportData
        try:
            rd = ReportData(os.path.join(base, "project.json"))
            content = _content(c, rd.fill)
        except Exception as e:
            content = {"error": str(e)}
    return {
        "id": cid, "name": p.company, "ticker": p.ticker, "unit": p.unit, "currency": p.currency,
        "years": fin.years, "n_hist": H, "financials": fin_rows, "ratios": ratio_rows,
        "valuation": _valuation_block(res, p.valuation),
        "scenarios": [{"name": o.scenario.name, "probability": o.scenario.probability,
                       "growth_delta": o.scenario.growth_delta, "cogs_delta": o.scenario.cogs_delta,
                       "wacc_delta": o.scenario.wacc_delta, "tg_delta": o.scenario.tg_delta,
                       "value_per_share": _r(o.dcf.value_per_share, 2), "upside": _r(o.dcf.upside)} for o in scen],
        "weighted": _r(weighted, 2),
        "implied": {"wacc": _r(implied_wacc(fin, p.valuation)), "terminal_growth": _r(implied_terminal_growth(fin, p.valuation)),
                    "revenue_cagr_10y": _r(implied_growth_cagr(p.hist, p.drivers, p.valuation, 10))},
        "sensitivity": {"waccs": [_r(x) for x in res.sensitivity_waccs], "gs": [_r(x) for x in res.sensitivity_gs],
                        "grid": [[_r(v, 1) for v in row] for row in res.sensitivity]},
        "drivers": {k: [_r(v) for v in vals] for k, vals in p.drivers.values.items()},
        "driver_notes": p.notes, "segments": seg,
        "checks": {"validation": issues, "tieout_failures": tie},
        "market": _market(base), "content": content, "files": _files(cid, p),
    }


def _market(base: str) -> Dict:
    mk = os.path.join(base, "market")
    out = {}
    if os.path.exists(os.path.join(mk, "market_meta.json")):
        m = json.load(open(os.path.join(mk, "market_meta.json"), encoding="utf-8"))
        out["meta"] = {k: v for k, v in m.items()}
    pf = os.path.join(mk, "prices_daily.csv")
    if os.path.exists(pf):
        rows = list(csv.DictReader(open(pf, encoding="utf-8")))
        col = "close" if "close" in rows[0] else [k for k in rows[0] if k not in ("date", "nifty50_close")][0]
        last = dt.date.fromisoformat(rows[-1]["date"])
        start = last - dt.timedelta(days=365)
        out["prices"] = [{"date": r["date"], "close": float(r[col]),
                          "index": float(r["nifty50_close"]) if r.get("nifty50_close") else None}
                         for r in rows if dt.date.fromisoformat(r["date"]) >= start]
    return out


def _price_date(cid: str, price: float) -> Optional[str]:
    """Date of the valuation price, only when the stored price history confirms it."""
    prices = _market(_dir(cid)).get("prices") or []
    return prices[-1]["date"] if prices and abs(prices[-1]["close"] - price) < 0.06 else None


def _card(cid: str, files: Dict) -> Dict:
    """Names and links the coverage page needs."""
    c, path = {}, os.path.join(_dir(cid), "report_content.json")
    if os.path.exists(path):
        c = json.load(open(path, encoding="utf-8"))
    return {"short_name": c.get("short_name"), "subtitle": c.get("subtitle"), "sector": c.get("sector"),
            "cover": files.get("cover"), "report": files.get("report")}


def _files(cid: str, p) -> Dict[str, Optional[str]]:
    stem = ((p if isinstance(p, str) else p.ticker) or cid).replace(" ", "_")
    out = {}
    for kind, name in (("model", f"{stem}_CompThesis_model.xlsx"), ("report", f"{stem}_Research_Report.pdf"),
                       ("onepager", f"{stem}_One_Pager.pdf"), ("cover", f"{stem}_Cover.png")):
        path = next((os.path.join(d, name) for d in (_dir(cid), OUT) if os.path.exists(os.path.join(d, name))), None)
        out[kind] = f"/api/companies/{cid}/files/{kind}" if path else None
    return out


@app.get("/api/companies/{cid}/files/{kind}")
def download(cid: str, kind: str):
    if _engine_kind(cid) == "bank":
        stem = json.load(open(os.path.join(_dir(cid), "project.json"), encoding="utf-8"))["company"]["ticker"]
    else:
        stem = (_run(cid)[0].ticker or cid).replace(" ", "_")
    names = {"model": f"{stem}_CompThesis_model.xlsx", "report": f"{stem}_Research_Report.pdf", "onepager": f"{stem}_One_Pager.pdf",
             "cover": f"{stem}_Cover.png"}
    if kind not in names:
        raise HTTPException(404, "Unknown file")
    for d in (_dir(cid), OUT):
        path = os.path.join(d, names[kind])
        if os.path.exists(path):
            if kind == "cover":
                return FileResponse(path, headers={"Cache-Control": "public, max-age=3600"})
            return FileResponse(path, filename=names[kind])
    raise HTTPException(404, "File not generated yet; run the CLI first")


@app.get("/api/companies/{cid}/flags")
def company_flags(cid: str, ai: bool = False, model: str = "llama3.1") -> Dict:
    """Unusual movements in the historical statements (deterministic). With ai=true, a local Ollama model words
    them; its text is discarded if it contains any figure that is not in the flags."""
    from compthesis.commentary import ai_commentary, flags, summary, to_dict
    p, fin = _run(cid)[:2]
    fl = flags(fin)
    host = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
    comm = ai_commentary(fl, p.company, model=model, host=host) if ai and not PUBLIC else {"text": summary(fl, p.company), "source": "rules"}
    return {"flags": to_dict(fl), "commentary": comm}


class Overrides(BaseModel):
    growth_delta: float = Field(0.0, ge=-0.2, le=0.2, description="added to every forecast year's revenue growth")
    cogs_delta: float = Field(0.0, ge=-0.2, le=0.2, description="added to every forecast year's COGS % of revenue")
    wacc_delta: float = Field(0.0, ge=-0.08, le=0.08)
    terminal_growth: Optional[float] = Field(None, ge=0.0, le=0.12)
    ronic: Optional[float] = Field(None, ge=0.05, le=1.0)
    fade_years: Optional[int] = Field(None, ge=0, le=15)


class BankOverrides(BaseModel):
    ke_delta: float = Field(0.0, ge=-0.05, le=0.05)
    long_run_roe: Optional[float] = Field(None, ge=0.05, le=0.30)
    terminal_growth: Optional[float] = Field(None, ge=0.0, le=0.07)
    growth_delta: float = Field(0.0, ge=-0.08, le=0.08)          # advances and deposits together
    nim_delta: float = Field(0.0, ge=-0.01, le=0.01)
    credit_cost_delta: float = Field(0.0, ge=-0.005, le=0.02)


@app.post("/api/companies/{cid}/revalue-bank")
def revalue_bank(cid: str, o: BankOverrides) -> Dict:
    """What-if valuation for banks: the residual-income engine with the user's overrides. Nothing is saved."""
    from compthesis.bank import BankDataError, value_bank
    if _engine_kind(cid) != "bank":
        raise HTTPException(400, "Not a bank: use /revalue")
    raw, h, d, vi = _bank(cid, _bank_stamp(cid))[:4]
    d2 = {k: list(v) for k, v in d.items()}
    for k, delta in (("advances_growth", o.growth_delta), ("deposits_growth", o.growth_delta), ("nim", o.nim_delta),
                     ("credit_cost", o.credit_cost_delta)):
        d2[k] = [x + delta for x in d2[k]]
    changes = {}
    if o.terminal_growth is not None:
        changes["terminal_growth"] = o.terminal_growth
    if o.long_run_roe is not None:
        changes["long_run_roe"] = o.long_run_roe
    try:
        r = value_bank(h, d2, dataclasses.replace(vi, **changes), ke_delta=o.ke_delta)
    except BankDataError as e:
        raise HTTPException(422, f"Invalid combination: {e}")
    return {"value_per_share": _r(r.value_per_share, 2), "upside": _r(r.upside), "rating": r.rating, "ke": _r(r.ke),
            "justified_pb": _r(r.justified_pb_lr, 3), "roe_last": _r(r.rows["roe"][-1]), "pat_last": _r(r.rows["pat"][-1], 1),
            "warnings": r.warnings}


@app.post("/api/companies/{cid}/revalue")
def revalue(cid: str, o: Overrides) -> Dict:
    """What-if valuation: the same engine with the user's overrides. Nothing is saved."""
    if _engine_kind(cid) == "bank":
        raise HTTPException(400, "Bank: use /revalue-bank")
    p = _run(cid)[0]
    vi = p.valuation
    changes = {}
    if o.terminal_growth is not None:
        changes["terminal_growth"] = o.terminal_growth
    if o.ronic is not None:
        changes["ronic"] = o.ronic
    if o.fade_years is not None:
        changes["fade_years"] = o.fade_years
    vi2 = dataclasses.replace(vi, **changes) if changes else vi
    fin = forecast(p.hist, apply_scenario(p.drivers, Scenario("What-if", o.growth_delta, o.cogs_delta, o.wacc_delta, 0.0, 1.0)))
    try:
        res = run_dcf(fin, vi2, o.wacc_delta, 0.0)
    except Exception as e:
        raise HTTPException(422, f"Invalid combination: {e}")
    return {"valuation": _valuation_block(res, vi2),
            "revenue": [_r(v, 1) for v in fin.r["revenue"]],
            "ebitda_margin": [_r(fin.r["ebitda"][i] / fin.r["revenue"][i]) for i in range(fin.n)]}


@app.post("/api/extract")
async def extract_pdf(file: UploadFile = File(...)) -> Dict:
    """Upload a consolidated-statements PDF (or a full annual report): returns the draft line items and checks."""
    from compthesis.extract import extract
    if PUBLIC:
        raise HTTPException(403, "PDF upload is switched off on the public site; run CompThesis locally to use it")
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(400, "Upload a PDF")
    data = await file.read()
    if len(data) > 80 * 1024 * 1024:
        raise HTTPException(413, "PDF larger than 80 MB")
    with tempfile.TemporaryDirectory() as t:
        path = os.path.join(t, "upload.pdf")
        open(path, "wb").write(data)
        try:
            ex = extract(path)
        except ValueError as e:
            raise HTTPException(422, str(e))
    return {
        "years": list(ex.years), "unit": "lakh → crore" if "lakh" in ex.unit else ("million → crore" if "million" in ex.unit else "crore"),
        "pages": ex.pages,
        "checks": [{"label": lab, "ok": ok, "detail": det} for lab, ok, det in ex.checks],
        "statements": {kind: [{"key": k, "label": it.label, "page": it.page, "current": _r(it.current, 2), "prior": _r(it.prior, 2)}
                              for k, it in items.items() if k != "profit_before_exceptional"]
                       for kind, items in ex.items.items()},
        "unmatched": {kind: len(v) for kind, v in ex.unmatched.items()},
    }


DIST = os.path.join(ROOT, "web", "dist")
if os.path.isdir(DIST):
    app.mount("/", StaticFiles(directory=DIST, html=True), name="web")

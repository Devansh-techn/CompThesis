"""CompThesis web API (FastAPI).

Thin layer over compthesis.workspace: every number comes from the same functions as the Excel model and the PDF report.
Run:  uvicorn api.app:app --reload        (from the project root; serves the site too, once web/ has been built)
"""
from __future__ import annotations

import copy
import html
import json
import os
import tempfile
from functools import lru_cache
from typing import Dict, List, Optional

from fastapi import Depends, FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.exception_handlers import http_exception_handler
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from api import accounts, usage
from compthesis import universe
from compthesis.workspace import Case, CaseError, company_workspace, is_bank

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.environ.get("COMPTHESIS_DATA", os.path.join(ROOT, "data"))
OUT = os.environ.get("COMPTHESIS_OUT", os.path.join(ROOT, "out"))
# Public hosting: no uploads from strangers and no calls to a local model. Vercel sets VERCEL by itself.
PUBLIC = os.environ.get("COMPTHESIS_PUBLIC", "").lower() in ("1", "true", "yes") or bool(os.environ.get("VERCEL"))
FRONT = "asian_paints"                             # the company the landing page follows
SHARED = {"/", "/api/landing", "/api/companies", "/api/universe"}   # and each company's own page, added below
MEMBERS = [Depends(accounts.signed_in)]            # files and uploads need an account; looking around does not

app = FastAPI(title="CompThesis API", version="0.18")
app.add_middleware(GZipMiddleware, minimum_size=2000)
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
    elif PUBLIC and request.method == "GET" and r.status_code == 200 and (request.url.path in SHARED or _company_page(request.url.path)):
        # The same for every visitor until the next deployment, so the network edge may answer.
        r.headers["Cache-Control"] = "public, max-age=0, s-maxage=86400"
    return r


def _company_page(path: str) -> bool:
    """/api/companies/<id> and nothing below it: a published model, the same for everyone."""
    parts = path.split("/")
    return len(parts) == 4 and parts[:3] == ["", "api", "companies"]


# ------------------------------------------------------------------ helpers
def _company_dirs() -> Dict[str, str]:
    return {d: os.path.join(DATA, d) for d in sorted(os.listdir(DATA)) if os.path.isfile(os.path.join(DATA, d, "project.json"))}


def _dir(cid: str) -> str:
    dirs = _company_dirs()
    if cid not in dirs:
        raise HTTPException(404, f"Unknown company '{cid}'")
    return dirs[cid]


def _stamp(base: str) -> float:
    return max(os.path.getmtime(os.path.join(base, f)) for f in os.listdir(base) if f.endswith(".json"))


@lru_cache(maxsize=32)
def _loaded(base: str, stamp: float):
    """Parsed inputs, once per file version."""
    if is_bank(base):
        from compthesis.bank import load_bank
        return load_bank(os.path.join(base, "project.json"))
    from compthesis.schema import load_project
    return load_project(os.path.join(base, "project.json"))


@lru_cache(maxsize=32)
def _published(base: str, stamp: float) -> Dict:
    """The published model of a company, every part of it, once per file version."""
    return company_workspace(base, None, True, _loaded(base, stamp))


def _workspace(cid: str) -> Dict:
    base = _dir(cid)
    w = copy.copy(_published(base, _stamp(base)))
    w["files"] = _files(cid, w["ticker"])
    w["price_date"] = _price_date(w)
    return w


def _price_date(w: Dict) -> Optional[str]:
    """Date of the valuation price, only when the stored price history confirms it."""
    prices = w.get("market", {}).get("prices") or []
    return prices[-1]["date"] if prices and abs(prices[-1]["close"] - w["result"]["price"]) < 0.06 else None


NAMES = {"model": "{}_CompThesis_model.xlsx", "report": "{}_Research_Report.pdf", "onepager": "{}_One_Pager.pdf", "cover": "{}_Cover.png"}


def _file_path(cid: str, ticker: str, kind: str) -> Optional[str]:
    name = NAMES[kind].format((ticker or cid).replace(" ", "_"))
    return next((os.path.join(d, name) for d in (_dir(cid), OUT) if os.path.exists(os.path.join(d, name))), None)


def _files(cid: str, ticker: str) -> Dict[str, Optional[str]]:
    return {k: f"/api/companies/{cid}/files/{k}" if _file_path(cid, ticker, k) else None for k in NAMES}


def _by_rule(cid: str) -> bool:
    """An NSE company nobody has researched by hand: its model is built when it is opened."""
    return cid not in _company_dirs() and universe.record(cid) is not None


@lru_cache(maxsize=64)
def _built(cid: str) -> Dict:
    w = universe.workspace(cid)
    w["files"] = {k: None for k in NAMES} | ({"model": f"/api/companies/{cid}/files/model"} if w["engine"] in ("fcff", "equity") and w["result"]["value"] is not None else {}) | ({"onepager": f"/api/companies/{cid}/files/onepager"} if w.get("glance") else {})
    return w


# ------------------------------------------------------------------ endpoints
@app.get("/api/health")
def health():
    return {"ok": True, "companies": len(_company_dirs()), "features": {"extract": not PUBLIC, "local_ai": not PUBLIC}, "accounts": accounts.public_config()}


class Token(BaseModel):
    token: str = Field(max_length=8192)


@app.post("/api/session")
def open_session(body: Token, request: Request, response: Response) -> Dict:
    """Swap the browser's Supabase token for a cookie that scripts cannot read."""
    if not accounts.enabled():
        raise HTTPException(404, "This copy has no accounts")
    return accounts.start(body.token, request, response)


@app.delete("/api/session")
def close_session(request: Request, response: Response) -> Dict:
    accounts.end(request.cookies.get(accounts.COOKIE), response)
    return {"ok": True}


# ------------------------------------------------------------------ the landing page: open to everyone
@lru_cache(maxsize=4)
def _story(base: str, stamp: float) -> Dict:
    from compthesis.landing import story
    return story(_published(base, stamp), _loaded(base, stamp))


@app.get("/api/landing")
def landing() -> Dict:
    from compthesis.landing import READER
    cos = []
    for cid in _company_dirs():
        try:
            w = _workspace(cid)
            cos.append({"id": cid, "name": w["content"].get("short_name") or w["name"], "price": w["result"]["price"], "value": w["result"]["value"],
                        "method": w["method"], "cover": f"/api/landing/covers/{cid}" if w["files"]["cover"] else None})
        except Exception:  # one broken project must not take the front page down
            continue
    base = _dir(FRONT)
    return {"story": _story(base, _stamp(base)), "companies": cos, "reader": READER}


@app.get("/api/landing/covers/{cid}")
def landing_cover(cid: str):
    path = _file_path(cid, _workspace(cid)["ticker"], "cover")
    if not path:
        raise HTTPException(404, "No cover for this company")
    return FileResponse(path, headers={"Cache-Control": "public, max-age=3600"})


# ------------------------------------------------------------------ the app


@app.get("/api/companies")
def companies() -> List[Dict]:
    out = []
    for cid in _company_dirs():
        try:
            w = _workspace(cid)
            c = w.get("content", {})
            out.append({"id": cid, "engine": w["engine"], "name": w["name"], "ticker": w["ticker"], "method": w["method"], "short_name": c.get("short_name"),
                        "subtitle": c.get("subtitle"), "sector": c.get("sector"), "price_date": w["price_date"], "cover": f"/api/landing/covers/{cid}" if w["files"]["cover"] else None,
                        "report": w["files"]["report"], "chain": w["chain"], **w["result"]})
        except Exception as e:  # a broken project must not hide the others
            out.append({"id": cid, "error": str(e)})
    return out


@app.get("/api/companies/{cid}")
def company(cid: str) -> Dict:
    """Every model for one company: filings, ratios, drivers, statements, valuation, cases, peers and checks."""
    return _built(cid) if _by_rule(cid) else _workspace(cid)


@app.get("/api/universe")
def every_company() -> Dict:
    """One short row for every company covered (the NSE's main board, then the largest Nasdaq and NYSE companies), largest first: enough to search, list and compare."""
    keep = ("id", "sym", "name", "ind", "kind", "price", "value", "mcap", "need", "cc", "date")
    ours = {}
    for cid in universe.FULL.values():                  # where someone has done the research, theirs is the value shown
        if cid in _company_dirs():
            r = _workspace(cid)["result"]
            ours[cid] = {"id": cid, "value": r["value"], "price": r["price"], "need": None}
    rows = [[{**r, **ours.get(universe.FULL.get(r["id"], ""), {}), "cc": "US" if r.get("cc") == "US" else None, "date": r.get("date") if r.get("cc") == "US" else None}.get(k) for k in keep] for r in universe.index()]
    return {"cols": keep, "rows": rows, "date": universe.price_date(), "full": list(ours), "middle": universe.middle(), "middle_us": universe.middle("US"), "models": sum(r["engine"] != "none" for r in universe.index())}


class CaseBody(BaseModel):
    levers: Dict[str, float] = Field(default_factory=dict, max_length=10, description="quick changes, such as wacc_delta")
    drivers: Dict[str, List[float]] = Field(default_factory=dict, max_length=60, description="yearly assumptions, five values each")
    inputs: Dict[str, float] = Field(default_factory=dict, max_length=20, description="valuation inputs, such as beta")


@app.post("/api/companies/{cid}/case")
def run_case(cid: str, body: CaseBody) -> Dict:
    """Re-run every model with the reader's own assumptions. Nothing is saved."""
    ruled = _by_rule(cid)
    base = None if ruled else _dir(cid)
    try:
        if ruled:
            return universe.workspace(cid, Case(body.levers, body.drivers, body.inputs), False)
        return company_workspace(base, Case(body.levers, body.drivers, body.inputs), False, _loaded(base, _stamp(base)))
    except (CaseError, ValueError, OverflowError, ZeroDivisionError) as e:
        raise HTTPException(422, str(e) or "These assumptions do not work together")


def _made(cid: str, kind: str) -> Response:
    """The workbook of a company modelled by rule, written on request and not kept."""
    if kind not in ("model", "onepager") or not _built(cid)["files"].get(kind):
        raise HTTPException(404, "There is no such file for this company")
    if kind == "onepager":
        from compthesis.summary_pdf import build
        with tempfile.TemporaryDirectory() as t:
            with open(build(universe.workspace(cid), os.path.join(t, "s.pdf")), "rb") as f:
                body = f.read()
        name = NAMES["onepager"].format(_built(cid)["ticker"].replace("&", "_and_").replace(" ", "_")).replace("One_Pager", "Summary")
        return Response(body, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}"'})
    with tempfile.TemporaryDirectory() as t:
        path = universe.workbook(cid, os.path.join(t, "model.xlsx"))
        with open(path, "rb") as f:
            body = f.read()
    name = NAMES["model"].format(_built(cid)["ticker"].replace("&", "_and_").replace(" ", "_"))
    return Response(body, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f'attachment; filename="{name}"'})


class CountBody(BaseModel):
    kind: str = Field(max_length=10)
    company: str = Field(max_length=40)


@app.post("/api/count", status_code=204)
def count_event(body: CountBody, request: Request) -> Response:
    """A company page opened, or a company picked from search. Nothing about the reader is kept."""
    if usage.human(request.headers.get("user-agent")) and body.kind in ("open", "search") and (universe.record(body.company) or body.company in _company_dirs()):
        usage.count(body.kind, body.company)
    return Response(status_code=204)


@app.get("/api/stats")
def stats(days: int = 30) -> Dict:
    """How often company pages were opened and files downloaded, by day and by company."""
    return usage.counts(days)


@app.get("/api/companies/{cid}/files/{kind}", dependencies=MEMBERS)
def download(cid: str, kind: str, request: Request):
    if kind not in NAMES:
        raise HTTPException(404, "Unknown file")
    if kind != "cover" and usage.human(request.headers.get("user-agent")):
        usage.count("download", cid, kind)
    if _by_rule(cid):
        return _made(cid, kind)
    path = _file_path(cid, _workspace(cid)["ticker"], kind)
    if not path:
        raise HTTPException(404, "File not generated yet; run the CLI first")
    if kind == "cover":
        return FileResponse(path, headers={"Cache-Control": "private, max-age=3600"})
    kinds = {".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", ".pdf": "application/pdf"}
    return FileResponse(path, filename=os.path.basename(path), media_type=kinds.get(os.path.splitext(path)[1].lower()))


@app.get("/api/companies/{cid}/commentary", dependencies=MEMBERS)
def commentary(cid: str, model: str = "llama3.1") -> Dict:
    """A local Ollama model words the unusual movements; its text is discarded if it holds any figure that is not in them."""
    from compthesis.commentary import ai_commentary, flags
    from compthesis.forecast import forecast
    if PUBLIC:
        raise HTTPException(403, "The local AI is switched off on the public site")
    if _by_rule(cid):
        raise HTTPException(400, "The local AI only words the companies researched by hand")
    base = _dir(cid)
    if is_bank(base):
        raise HTTPException(400, "Movement rules cover industrial companies only")
    p = _loaded(base, _stamp(base))
    return ai_commentary(flags(forecast(p.hist, p.drivers)), p.company, model=model, host=os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434"))


def _r(x, d=4):
    return None if x is None else round(float(x), d)


@app.post("/api/extract", dependencies=MEMBERS)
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


# ------------------------------------------------------------------ the pages
HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(ROOT, "public")               # scripts, fonts and pictures, built by web/


def _page(name: str) -> Optional[str]:
    path = os.path.join(HERE, name)
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as f:
        return f.read()


PAGE, LOST = _page("page.html"), _page("404.html")


@app.get("/", include_in_schema=False)
def front_page(request: Request) -> HTMLResponse:
    """Link previews need the picture's full address, which depends on where the site is running."""
    if PAGE is None:
        raise HTTPException(503, "The site has not been built. Run: cd web && npm install && npm run build")
    proto = request.headers.get("x-forwarded-proto", request.url.scheme).split(",")[0]
    here = html.escape(f"{proto}://{request.url.netloc}", quote=True)
    return HTMLResponse(PAGE.replace('content="/share.png"', f'content="{here}/share.png"').replace('content="/"', f'content="{here}/"'))


@app.exception_handler(404)
async def not_found(request: Request, e: HTTPException):
    if request.url.path.startswith("/api/") or LOST is None:
        return await http_exception_handler(request, e)
    return HTMLResponse(LOST, 404)


if os.path.isdir(SITE):                            # on Vercel its own network serves these, and the folder is not here
    app.mount("/", StaticFiles(directory=SITE), name="site")

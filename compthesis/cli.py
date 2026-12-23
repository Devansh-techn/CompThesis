"""Command line: ``python -m compthesis run <project.json> [--out DIR] [--scenario-check]``."""
from __future__ import annotations

import argparse
import os
import sys

from .analytics import implied_growth_cagr, implied_terminal_growth, implied_wacc, operating_grid
from .excel import export_workbook
from .forecast import default_drivers, forecast
from .schema import DataError, load_project, validate
from .valuation import DEFAULT_SCENARIOS, run_dcf, run_scenarios


def _is_bank(path: str) -> bool:
    import json
    try:
        return json.load(open(path, encoding="utf-8")).get("company", {}).get("engine") == "bank"
    except (OSError, ValueError):
        return False


def _bank_cmd(args) -> int:
    """Banks: residual-income engine, workbook and report."""
    import json
    from .bank import BankDataError, implied_long_run_roe, load_bank, value_bank
    if args.cmd == "report":
        from .bank_report import build
        for k, v in build(args.project, args.out).items():
            print(f"{k}: {v}")
        return 0
    from .bank_excel import export_bank_workbook
    try:
        raw, h, d, vi = load_bank(args.project)
        r = value_bank(h, d, vi)
    except BankDataError as e:
        print(f"Input error: {e}", file=sys.stderr)
        return 2
    os.makedirs(args.out, exist_ok=True)
    rep = json.load(open(os.path.join(os.path.dirname(os.path.abspath(args.project)), raw["historical"]["reported"]), encoding="utf-8"))
    raw["_sources"] = {y: v.get("source", "") for y, v in rep["years"].items()}
    from .bank_peers import load_peers
    raw["_peers"] = load_peers(os.path.dirname(os.path.abspath(args.project)))
    xl = os.path.join(args.out, f"{raw['company']['ticker']}_CompThesis_model.xlsx")
    export_bank_workbook(xl, raw, h, d, vi)
    for w in r.warnings:
        print("WARNING:", w)
    imp = implied_long_run_roe(h, d, vi)
    print(f"{raw['company']['name']}: value per share {r.value_per_share:,.2f} vs price {r.price:,.2f} "
          f"({r.upside:+.1%}) -> {r.rating}; Ke {r.ke:.2%}; price implies long-run ROE "
          + (f"{imp:.1%}" if imp is not None else "n/a"))
    print(f"Workbook: {xl}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="compthesis")
    sub = ap.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run", help="validate, forecast, value and export a project")
    run.add_argument("project", help="project JSON file")
    run.add_argument("--out", default="out", help="output directory")
    rep = sub.add_parser("report", help="build the PDF research report and one-pager")
    rep.add_argument("project", help="project JSON file")
    rep.add_argument("--out", default="out", help="output directory")
    if argv is None:
        import sys
        argv = sys.argv[1:]
    if argv and argv[0] == "extract":
        from .extract import main as extract_main
        return extract_main(argv[1:])
    if argv and argv[0] == "benchmark-extract":
        from .extract_eval import benchmark, summary
        print(summary(benchmark(argv[1:] or ["data/asian_paints", "data/pidilite"])))
        return 0
    args = ap.parse_args(argv)
    if _is_bank(args.project):
        return _bank_cmd(args)
    if args.cmd == "report":
        from .report import build
        for k, v in build(args.project, args.out).items():
            print(f"{k}: {v}")
        return 0

    try:
        p = load_project(args.project)
    except (DataError, KeyError) as e:
        print(f"Input error: {e}", file=sys.stderr)
        return 2

    issues = validate(p.hist)
    for i in issues:
        print(i)
    if any(i.level == "error" for i in issues):
        print("Historical data failed integrity checks; fix the inputs. Nothing was estimated or exported.", file=sys.stderr)
        return 1
    if p.valuation is None:
        print("Project has no 'valuation' block; cannot run DCF.", file=sys.stderr)
        return 2

    drivers = p.drivers
    if drivers is None:
        drivers = default_drivers(p.hist)
        print("NOTE: no drivers supplied; using mechanical defaults from history. Review them before relying on output.")
    fin = forecast(p.hist, drivers)
    res = run_dcf(fin, p.valuation)
    scenarios = p.scenarios or DEFAULT_SCENARIOS
    outs, weighted = run_scenarios(p.hist, drivers, p.valuation, scenarios)
    engine_checks = {
        "operating_grid": operating_grid(p.hist, drivers, p.valuation),
        "implied_wacc": implied_wacc(fin, p.valuation),
        "implied_cagr": implied_growth_cagr(p.hist, drivers, p.valuation, 10),
        "implied_g": implied_terminal_growth(fin, p.valuation),
        "cagr_years": 10,
        "price_at_export": p.valuation.price,
    }
    peers = None
    if p.peers_path:
        from .comps import load_peers, medians, implied_values, peer_rows, subject_row
        peers = load_peers(p.peers_path)

    os.makedirs(args.out, exist_ok=True)
    safe = "".join(c if c.isalnum() else "_" for c in (p.ticker or p.company))
    path = os.path.join(args.out, f"{safe}_CompThesis_model.xlsx")
    export_workbook(path, p.company, p.ticker, p.unit, fin, p.valuation, scenarios, outs, weighted,
                    notes=p.notes, reported=p.reported, engine_checks=engine_checks, segments=p.segments, peers=peers)

    print(f"\n{p.company}  |  INR {p.unit}")
    print(f"WACC {res.wacc:.2%}  g {res.terminal_growth:.2%}  EV {res.enterprise_value:,.1f}  Equity {res.equity_value:,.1f}")
    print(f"DCF value/share {res.value_per_share:,.2f}  price {res.price:,.2f}  upside {res.upside:+.1%}  -> {res.rating}")
    for o in outs:
        print(f"  {o.scenario.name:<5} {o.dcf.value_per_share:>10,.2f}  ({o.dcf.upside:+.1%})  p={o.scenario.probability:.0%}")
    print(f"  Probability-weighted value/share {weighted:,.2f}")
    g_imp = engine_checks["implied_g"]
    if peers:
        sub = subject_row(p.company, fin, res, peers["statutory_tax_rate_for_normalisation"])
        med = medians(peer_rows(peers))
        iv = implied_values(sub, med, res)
        print(f"Peers (median EV/EBITDA {med['ev_ebitda']:.1f}x, P/E {med['pe']:.1f}x) imply "
              f"{iv['ev_ebitda']:,.0f} / {iv['pe']:,.0f} per share; {p.company} trades at "
              f"{sub.ev_ebitda:.1f}x / {sub.pe:.1f}x")
    print(f"Price implies: terminal growth {g_imp:.2%} (WACC held)"
          + (f", or WACC {engine_checks['implied_wacc']:.2%} (g held)" if engine_checks["implied_wacc"] else "")
          + (f", or {engine_checks['implied_cagr']:.1%} revenue CAGR for 10 years" if engine_checks["implied_cagr"] else ""))
    for w in res.warnings:
        print(f"WARNING: {w}")
    print(f"\nWorkbook: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

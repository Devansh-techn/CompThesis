"""Take excise duty out of sales in the records already built, from the raw filings they came from (see xbrl.duty).

Run once after the change; later builds do it themselves. Safe to run twice: a year that already shows ExciseDuty is left alone."""
import gzip
import json
import os

from compthesis.universe import SHARDS

from .common import OUT, at, safe
from .xbrl import duty, net_of_duty, parse


def main() -> None:
    changed = []
    for i in range(SHARDS):
        p = os.path.join(OUT, f"{i:02d}.json.gz")
        recs = json.loads(gzip.open(p).read())
        hit = False
        for rec in recs.values():
            if rec.get("kind") != "ordinary":
                continue
            for y, half in [(y, False) for y in rec["years"]] + ([(rec["half"], True)] if rec.get("half") else []):
                if "ExciseDuty" in y["P"] or "NONINDAS" in y.get("url", ""):
                    continue
                raw = at("raw", f"{safe(rec['sym'])}__{y['end']}{rec.get('basis', 'C')}{'q' if half else ''}.xml.gz")
                if not os.path.exists(raw):
                    continue
                c = parse(gzip.open(raw).read())
                d = duty(c, "FourD" if not half or "FourD" in c else "OneD")
                before = y["P"].get("RevenueFromOperations")
                net_of_duty(y["P"], d)
                if y["P"].get("RevenueFromOperations") != before:
                    hit = True
                    changed.append((rec["sym"], y["end"], d))
        if hit:
            z = gzip.compress(json.dumps(recs, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0)
            open(p, "wb").write(z)
    print(len(changed), "years net of excise duty;", len({c[0] for c in changed}), "companies:", sorted({c[0] for c in changed}))


if __name__ == "__main__":
    main()

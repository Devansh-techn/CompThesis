"""Step 6. Run every company through its model once and write the one-line index that search, the list and the peer tables use."""
import collections
import gzip
import json
import os
import traceback
from concurrent.futures import ProcessPoolExecutor

from compthesis import universe

from .common import OUT


def one(rec):
    try:
        return universe.summary(rec), None
    except Exception:
        return None, f"{rec['sym']}: {traceback.format_exc()[-600:]}"


def main() -> None:
    path = os.path.join(OUT, "index.json.gz")
    recs = [r for i in range(universe.SHARDS) for r in universe._load(i, OUT).values()]      # through the same door as the site, so corrections count
    if os.path.exists(path):
        os.remove(path)                              # so no model can lean on last time's index
    with ProcessPoolExecutor() as ex:
        done = list(ex.map(one, recs, chunksize=20))
    failed = [e for _, e in done if e]
    if failed:
        raise SystemExit("\n".join(failed[:5]) + f"\n{len(failed)} models failed; nothing was written")
    rows = sorted((r for r, _ in done), key=lambda r: (-(r.get("mcap") or 0), r["id"]))
    with open(path, "wb") as f:
        f.write(gzip.compress(json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))
    print("companies", len(rows), "with a value", sum(bool(r["value"]) for r in rows), dict(collections.Counter(r["engine"] for r in rows)))


if __name__ == "__main__":
    main()

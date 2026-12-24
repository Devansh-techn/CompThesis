"""Step 3 for US companies. Run each through its model once and write the one-line index for search, the list and peers."""
import collections
import gzip
import json
import os
import traceback

from compthesis import universe


def one(rec):
    try:
        return universe.summary(rec), None
    except Exception:
        return None, f"{rec['sym']}: {traceback.format_exc()[-800:]}"


def main() -> None:
    path = os.path.join(universe.US_DATA, "index.json.gz")
    if os.path.exists(path):
        os.remove(path)
    universe.index.cache_clear()
    universe._ratios.cache_clear()
    done = [one(r) for r in universe.us_records()]
    failed = [e for _, e in done if e]
    if failed:
        raise SystemExit("\n".join(failed[:5]) + f"\n{len(failed)} models failed; nothing was written")
    rows = sorted((r for r, _ in done), key=lambda r: (-(r.get("mcap") or 0), r["id"]))
    with open(path, "wb") as f:
        f.write(gzip.compress(json.dumps(rows, separators=(",", ":")).encode(), 9, mtime=0))
    print("companies", len(rows), "with a value", sum(bool(r["value"]) for r in rows), dict(collections.Counter(r["engine"] for r in rows)))


if __name__ == "__main__":
    main()

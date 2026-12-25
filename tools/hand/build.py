"""Write companies built by hand into data/universe/annual.json, keeping the ones already there.

    cd tools/hand && python build.py timex          builds tools/hand/timex.py into the file under its id
"""
import importlib
import json
import os
import sys

OUT = os.path.join(os.path.dirname(__file__), "..", "..", "data", "universe", "annual.json")
IDS = {"timex": ("timex", "S"), "mcx": ("mcx", "C"), "abbott": ("abbotindia", "S"), "bayer": ("bayercrop", "S"), "elantas": ("elantas", "S"), "kovai": ("kovai", "S"), "kennametal": ("kennamet", "S"), "kirlfer": ("kirlfer", "C"), "nirlon": ("nirlon", "S"), "hawkins": ("hawkincook", "S")}

if __name__ == "__main__":
    have = json.load(open(OUT))
    for name in sys.argv[1:]:
        m = importlib.import_module(name)
        cid, basis = IDS[name]
        have[cid] = {"basis": basis, "kind": "ordinary", "note": m.NOTE, "years": m.YEARS}
        print(cid, len(m.YEARS), "years")
    json.dump(have, open(OUT, "w"), ensure_ascii=False, indent=1)

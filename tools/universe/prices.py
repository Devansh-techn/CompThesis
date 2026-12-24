"""Step 3. Two years of the exchange's daily price files, the Nifty 50's closing levels, and every corporate action in that time."""
import csv
import datetime as dt
import gzip
import io
import json
import os
import zipfile

from .common import DAY, FILES, LISTS, at, get, get_json

START = DAY - dt.timedelta(days=733)


def day(d: dt.date):
    z = get(f"{FILES}/content/cm/BhavCopy_NSE_CM_0_0_0_{d:%Y%m%d}_F_0000.csv.zip")
    if not z:
        return None                                  # a holiday
    f, px = zipfile.ZipFile(io.BytesIO(z)), {}
    for x in csv.DictReader(io.TextIOWrapper(f.open(f.namelist()[0]), "utf-8")):
        if x["FinInstrmTp"] == "STK" and x["SctySrs"] in ("EQ", "BE", "BZ"):
            px.setdefault(x["TckrSymb"], [float(x[k]) for k in ("ClsPric", "PrvsClsgPric", "HghPric", "LwPric", "TtlTrfVal")])
    i, level = get(f"{FILES}/content/indices/ind_close_all_{d:%d%m%Y}.csv"), None
    for x in csv.DictReader(io.StringIO((i or b"").decode("utf-8", "ignore"))):
        if x["Index Name"].strip().lower() == "nifty 50":
            level = float(x["Closing Index Value"])
    return {"nifty": level, "px": px}


def main() -> None:
    d = START
    while d <= DAY:
        p = at("px", f"{d}.json.gz")
        if not os.path.exists(p) and (d.weekday() < 5 or (d.month, d.day) == (2, 1)):      # the budget is read on 1 February, whatever the day
            x = day(d)
            if x:
                with gzip.open(p, "wt") as f:
                    json.dump(x, f)
        d += dt.timedelta(1)
    acts, a = [], START
    while a <= DAY:
        b = min(a + dt.timedelta(180), DAY)
        acts += get_json(f"{LISTS}/corporates-corporateActions?index=equities&from_date={a:%d-%m-%Y}&to_date={b:%d-%m-%Y}")
        a = b + dt.timedelta(1)
    json.dump(acts, open(at("actions.json"), "w"))
    print("trading days", len(os.listdir(at("px", ""))), "corporate actions", len(acts))


if __name__ == "__main__":
    main()

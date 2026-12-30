"""Validate July 2025 observed station data and independently recalculate the report."""
import csv
import json
import hashlib
from datetime import date, timedelta
from pathlib import Path
from decimal import Decimal
from metrics import summarize
ROOT = Path(__file__).resolve().parent
STATIONS = ("USW00094728", "USW00094789")
DAYS = {(date(2025,7,1)+timedelta(days=i)).strftime("%Y%m%d") for i in range(31)}
ELEMENTS = {"TMAX","TMIN","PRCP"}
def verify(source_dir: Path):
    actual = {}
    dates = {}
    for station in STATIONS:
        path = source_dir / f"{station}.csv"
        rows = list(csv.DictReader(path.open()))
        assert len(rows) == 93
        assert all(r["station"] == station and not r["qflag"] and r["value"] != "-9999" for r in rows)
        keyed = {(r["date"],r["element"]):r for r in rows}
        assert len(keyed) == len(rows) and set(keyed) == {(d,e) for d in DAYS for e in ELEMENTS}
        # Independent arithmetic in integer twentieths of a degree-day.
        cdd20 = sum(max(0, int(keyed[d,"TMAX"]["value"])+int(keyed[d,"TMIN"]["value"])-360) for d in DAYS)
        precipitation = [keyed[d,"PRCP"] for d in sorted(DAYS)]
        value = {"days":len(DAYS),"cdd18":cdd20/20,
                 "precip_mm":sum(int(r["value"]) for r in precipitation)/10,
                 "wet_days":sum(int(r["value"])>=10 for r in precipitation),
                 "trace_days":sum(r["mflag"]=="T" for r in precipitation)}
        bounded = summarize(path)
        assert bounded.pop("source_sha256") == hashlib.sha256(path.read_bytes()).hexdigest()
        assert bounded == value
        actual[station] = value
        dates[station] = {r["date"] for r in rows}
    actual.update(matched_days=len(set.intersection(*dates.values())),
        cdd_difference=float(abs(Decimal(str(actual[STATIONS[0]]["cdd18"]))-Decimal(str(actual[STATIONS[1]]["cdd18"])))),
        higher_station=max(STATIONS,key=lambda st:actual[st]["cdd18"]))
    return actual

if __name__ == "__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-dir",type=Path,default=ROOT/"sources")
    args=parser.parse_args()
    result=verify(args.source_dir)
    assert result == json.loads((ROOT/"oracle.json").read_text()), result
    print(json.dumps(result,indent=2))

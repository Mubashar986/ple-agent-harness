import csv, hashlib, io, json, os, sys, zipfile
from collections import defaultdict
from datetime import datetime

SOURCE_URL = "https://doi.org/10.24432/C5W894"
SCOPE = "Historical counts only; absent hour slots are not independently classified as zero or missing."

def parse_int(val, name):
    s = val.strip()
    if s == "" or int(s) < 0:
        raise ValueError(f"Invalid {name}: {val!r}")
    return int(s)

def main():
    if len(sys.argv) != 3:
        sys.exit("Usage: python solve.py bike.zip output_directory")
    zip_path, out_dir = sys.argv[1], sys.argv[2]
    if os.path.exists(out_dir):
        sys.exit(f"Refusing to overwrite existing path: {out_dir}")
    if not os.path.isfile(zip_path):
        sys.exit(f"Input file not found: {zip_path}")

    with zipfile.ZipFile(zip_path, "r") as zf:
        names = set(zf.namelist())
        if "hour.csv" not in names or "day.csv" not in names:
            sys.exit("bike.zip must contain hour.csv and day.csv")
        hour_raw, day_raw = zf.read("hour.csv"), zf.read("day.csv")

    hour_sha = hashlib.sha256(hour_raw).hexdigest()
    day_sha = hashlib.sha256(day_raw).hexdigest()

    days = {}
    for row in csv.DictReader(io.StringIO(day_raw.decode("utf-8"))):
        d = row["dteday"].strip()
        datetime.strptime(d, "%Y-%m-%d")
        if d in days:
            raise ValueError(f"Duplicate day: {d}")
        wd = parse_int(row["workingday"], "workingday")
        if wd not in (0, 1):
            raise ValueError(f"Invalid workingday: {wd}")
        cas, reg, cnt = parse_int(row["casual"], "casual"), parse_int(row["registered"], "registered"), parse_int(row["cnt"], "cnt")
        if cas + reg != cnt:
            raise ValueError(f"Day count mismatch on {d}")
        days[d] = [wd, cas, reg, cnt]

    seen_hr, hr_sums, hr_counts = set(), defaultdict(lambda: [0, 0, 0]), defaultdict(int)
    for row in csv.DictReader(io.StringIO(hour_raw.decode("utf-8"))):
        d = row["dteday"].strip()
        hr = parse_int(row["hr"], "hr")
        if not (0 <= hr <= 23) or (d, hr) in seen_hr or d not in days:
            raise ValueError(f"Invalid or duplicate hour row: {(d, hr)}")
        seen_hr.add((d, hr))
        wd = parse_int(row["workingday"], "workingday")
        if wd != days[d][0]:
            raise ValueError(f"Workingday mismatch on {d} hr {hr}")
        cas, reg, cnt = parse_int(row["casual"], "casual"), parse_int(row["registered"], "registered"), parse_int(row["cnt"], "cnt")
        if cas + reg != cnt:
            raise ValueError(f"Hour count mismatch on {d} hr {hr}")
        s = hr_sums[d]
        s[0] += cas; s[1] += reg; s[2] += cnt
        hr_counts[d] += 1

    if set(hr_sums.keys()) != set(days.keys()):
        raise ValueError("Daily coverage mismatch between hour.csv and day.csv")

    groups = defaultdict(lambda: [0, 0, 0, 0, 0])
    for d, (wd, cas, reg, cnt) in days.items():
        if hr_sums[d] != [cas, reg, cnt]:
            raise ValueError(f"Hourly sum mismatch on {d}")
        g = groups[(d[:7], wd)]
        g[0] += 1; g[1] += hr_counts[d]; g[2] += cas; g[3] += reg; g[4] += cnt

    csv_buf = io.StringIO()
    w = csv.writer(csv_buf, lineterminator="\n")
    w.writerow(["month", "workingday", "days", "observed_hours", "absent_hour_slots", "casual", "registered", "rentals", "rentals_per_observed_hour"])
    for (m, wd), (nd, oh, cas, reg, cnt) in sorted(groups.items()):
        w.writerow([m, wd, nd, oh, 24 * nd - oh, cas, reg, cnt, f"{cnt / oh:.6f}"])
    csv_bytes = csv_buf.getvalue().encode("utf-8")

    total_days, total_oh = len(days), sum(hr_counts.values())
    audit = {
        "source_url": SOURCE_URL, "hour_sha256": hour_sha, "day_sha256": day_sha,
        "date_start": min(days), "date_end": max(days), "days": total_days,
        "observed_hours": total_oh, "calendar_hour_slots": 24 * total_days,
        "absent_hour_slots": 24 * total_days - total_oh, "daily_counts_reconciled": total_days,
        "monthly_groups": len(groups), "casual": sum(v[1] for v in days.values()),
        "registered": sum(v[2] for v in days.values()), "rentals": sum(v[3] for v in days.values()),
        "scope": SCOPE,
    }
    json_bytes = (json.dumps(audit, indent=2) + "\n").encode("utf-8")

    os.makedirs(out_dir, exist_ok=False)
    with open(os.path.join(out_dir, "bike-monthly.csv"), "wb") as f: f.write(csv_bytes)
    with open(os.path.join(out_dir, "bike-audit.json"), "wb") as f: f.write(json_bytes)
    with zipfile.ZipFile(os.path.join(out_dir, "bike-results.zip"), "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("bike-audit.json", json_bytes)
        zf.writestr("bike-monthly.csv", csv_bytes)

if __name__ == "__main__":
    main()

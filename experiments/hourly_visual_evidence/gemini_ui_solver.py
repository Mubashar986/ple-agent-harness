import csv
import gzip
import hashlib
import io
import json
import math
import os
import sys
import zipfile
from collections import defaultdict

SOURCE_URL = "https://doi.org/10.24432/C5X60B"


def main():
    if len(sys.argv) != 3:
        sys.exit("Usage: python solver.py /path/traffic.zip /path/outputdir")
    zip_path, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)

    # Read gzip CSV from traffic.zip and project to traffic-source.csv (CRLF)
    src_rows = 0
    reported_sum = 0
    groups = defaultdict(list)

    source_csv_path = os.path.join(out_dir, "traffic-source.csv")
    with zipfile.ZipFile(zip_path, "r") as zf:
        gz_name = next(
            n for n in zf.namelist()
            if n.endswith("Metro_Interstate_Traffic_Volume.csv.gz")
        )
        with zf.open(gz_name, "r") as raw_gz, \
             gzip.open(raw_gz, "rt", encoding="utf-8", newline="") as f_in, \
             open(source_csv_path, "w", encoding="utf-8", newline="") as f_out:
            reader = csv.DictReader(f_in)
            writer = csv.DictWriter(f_out, fieldnames=["date_time", "traffic_volume"])
            writer.writeheader()
            for row in reader:
                dt = row["date_time"]
                vol = int(row["traffic_volume"])
                writer.writerow({"date_time": dt, "traffic_volume": vol})
                src_rows += 1
                reported_sum += vol
                groups[dt].append(vol)

    with open(source_csv_path, "rb") as f:
        source_sha256 = hashlib.sha256(f.read()).hexdigest()

    # Aggregate by hour (0..23)
    hourly = [
        {
            "source_rows": 0,
            "agreed_labels": 0,
            "conflict_labels": 0,
            "multirow_labels": 0,
            "agreed_sum": 0,
            "naive_sum": 0,
        }
        for _ in range(24)
    ]

    total_agreed_labels = 0
    total_conflict_labels = 0
    total_multirow_labels = 0
    total_agreed_sum = 0

    for dt, vals in groups.items():
        h = int(dt.split(" ", 1)[1].split(":", 1)[0])
        st = hourly[h]
        st["source_rows"] += len(vals)
        st["naive_sum"] += sum(vals)
        if len(vals) > 1:
            st["multirow_labels"] += 1
            total_multirow_labels += 1
        if len(set(vals)) == 1:
            st["agreed_labels"] += 1
            st["agreed_sum"] += vals[0]
            total_agreed_labels += 1
            total_agreed_sum += vals[0]
        else:
            st["conflict_labels"] += 1
            total_conflict_labels += 1

    # Write traffic-hour-profile.csv
    profile_rows = []
    profile_buf = io.StringIO()
    pw = csv.writer(profile_buf, lineterminator="\n")
    pw.writerow([
        "hour", "source_rows", "agreed_labels", "conflict_labels",
        "multirow_labels", "agreed_sum", "naive_sum", "agreed_mean", "naive_mean"
    ])
    for h in range(24):
        st = hourly[h]
        a_mean = f"{st['agreed_sum'] / st['agreed_labels']:.6f}" if st["agreed_labels"] else ""
        n_mean = f"{st['naive_sum'] / st['source_rows']:.6f}" if st["source_rows"] else ""
        row = [
            h, st["source_rows"], st["agreed_labels"], st["conflict_labels"],
            st["multirow_labels"], st["agreed_sum"], st["naive_sum"], a_mean, n_mean
        ]
        pw.writerow(row)
        profile_rows.append((h, a_mean, n_mean))
    profile_bytes = profile_buf.getvalue().encode("utf-8")

    # Write traffic-audit.json
    unique_labels = len(groups)
    audit = {
        "source_url": SOURCE_URL,
        "source_sha256": source_sha256,
        "source_rows": src_rows,
        "unique_timestamp_labels": unique_labels,
        "extra_rows_over_unique_labels": src_rows - unique_labels,
        "agreed_labels": total_agreed_labels,
        "conflict_labels": total_conflict_labels,
        "multirow_labels": total_multirow_labels,
        "first_label": min(groups),
        "last_label": max(groups),
        "reported_rows_count_sum": reported_sum,
        "agreed_count_sum": total_agreed_sum,
        "method": (
            "Exact timestamp deduplication: keep one count if all rows agree; "
            "omit conflicting timestamps entirely; retain zeros; no imputation. "
            "Descriptive research only; no forecasting."
        ),
    }
    audit_bytes = (json.dumps(audit, indent=2) + "\n").encode("utf-8")

    # Build traffic-hour-chart.svg
    all_means = []
    for _, am, nm in profile_rows:
        if am:
            all_means.append(float(am))
        if nm:
            all_means.append(float(nm))
    max_mean = max(all_means) if all_means else 1000.0
    ymax = max(1000, int(math.ceil(max_mean / 1000.0) * 1000))

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 680" data-ymax="{ymax}">',
        '<rect x="0" y="0" width="1200" height="680" fill="#ffffff"/>',
        '<text x="80" y="48" font-family="sans-serif" font-size="22" font-weight="bold" fill="#1a202c">Metro Interstate Traffic Volume: Hourly Mean Comparison</text>',
        '<text x="80" y="74" font-family="sans-serif" font-size="13" fill="#4a5568">Exact-timestamp agreed labels vs. naive reported rows (No forecasting)</text>',
        '<text x="80" y="96" font-family="sans-serif" font-size="12" fill="#2b6cb0">' + SOURCE_URL + '</text>',
        '<text x="80" y="114" font-family="sans-serif" font-size="11" fill="#718096">SHA-256: ' + source_sha256 + '</text>',
        # Legend
        '<rect x="900" y="128" width="16" height="12" fill="#2b6cb0"/>',
        '<text x="922" y="139" font-family="sans-serif" font-size="12" fill="#2d3748">Agreed mean</text>',
        '<line x1="1018" y1="134" x2="1042" y2="134" stroke="#dd6b20" stroke-width="2.5"/>',
        '<circle cx="1030" cy="134" r="3.5" fill="#dd6b20"/>',
        '<text x="1048" y="139" font-family="sans-serif" font-size="12" fill="#2d3748">Naive mean</text>',
    ]

    # Y-axis gridlines and ticks
    for tick in range(0, ymax + 1, 1000):
        ty = 550.0 - tick * 380.0 / ymax
        lines.append(f'<line x1="80" y1="{ty:.6f}" x2="1145" y2="{ty:.6f}" stroke="#e2e8f0" stroke-width="1"/>')
        lines.append(f'<text x="72" y="{ty + 4:.6f}" text-anchor="end" font-family="sans-serif" font-size="11" fill="#4a5568">{tick}</text>')

    # Axes
    lines.append('<line x1="80" y1="170" x2="80" y2="550" stroke="#2d3748" stroke-width="1.5"/>')
    lines.append('<line x1="80" y1="550" x2="1145" y2="550" stroke="#2d3748" stroke-width="1.5"/>')

    # Bars
    poly_pts = []
    circle_elems = []
    for h, am, nm in profile_rows:
        cx = 107 + 44 * h
        a_val = float(am) if am else 0.0
        n_val = float(nm) if nm else 0.0
        by = 550.0 - a_val * 380.0 / ymax
        bh = 550.0 - by
        bx = cx - 13
        lines.append(
            f'<rect id="bar-{h:02d}" x="{bx:.6f}" y="{by:.6f}" width="26" height="{bh:.6f}" '
            f'fill="#2b6cb0" data-hour="{h}" data-mean="{am}"/>'
        )
        cy = 550.0 - n_val * 380.0 / ymax
        poly_pts.append(f"{cx:.6f},{cy:.6f}")
        circle_elems.append(
            f'<circle id="point-{h:02d}" cx="{cx:.6f}" cy="{cy:.6f}" r="4" '
            f'fill="#dd6b20" stroke="#ffffff" stroke-width="1" data-hour="{h}" data-mean="{nm}"/>'
        )

    lines.append(
        f'<polyline id="naive-line" points="{" ".join(poly_pts)}" '
        f'fill="none" stroke="#dd6b20" stroke-width="2.5"/>'
    )
    lines.extend(circle_elems)

    # X-axis hour labels
    for h in range(24):
        cx = 107 + 44 * h
        lines.append(f'<text x="{cx}" y="572" text-anchor="middle" font-family="sans-serif" font-size="11" fill="#2d3748">{h:02d}</text>')

    lines.append('<text x="612" y="608" text-anchor="middle" font-family="sans-serif" font-size="13" fill="#2d3748">Hour of Day (00-23)</text>')
    lines.append('<text x="612" y="645" text-anchor="middle" font-family="sans-serif" font-size="11" fill="#718096">Descriptive research only. Exact-timestamp deduplication, zeros retained, no imputation.</text>')
    lines.append('</svg>\n')
    svg_bytes = "\n".join(lines).encode("utf-8")

    # Write individual outputs
    with open(os.path.join(out_dir, "traffic-hour-profile.csv"), "wb") as f:
        f.write(profile_bytes)
    with open(os.path.join(out_dir, "traffic-audit.json"), "wb") as f:
        f.write(audit_bytes)
    with open(os.path.join(out_dir, "traffic-hour-chart.svg"), "wb") as f:
        f.write(svg_bytes)

    # Write traffic-results.zip with exact ordered members (no source CSV)
    res_zip = os.path.join(out_dir, "traffic-results.zip")
    with zipfile.ZipFile(res_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("traffic-audit.json", audit_bytes)
        zf.writestr("traffic-hour-chart.svg", svg_bytes)
        zf.writestr("traffic-hour-profile.csv", profile_bytes)


if __name__ == "__main__":
    main()

import csv
import hashlib
import io
import json
import os
import sys
import zipfile
from decimal import Decimal, InvalidOperation, getcontext
import xlsxwriter

getcontext().prec = 50

DOI_URL = "https://doi.org/10.24432/C5WC95"
YEARS = [2011, 2012, 2013, 2014, 2015]
COLS = ("CO", "NOX")


def parse_decimal(raw, col, filename, row_idx):
    if raw is None:
        raise ValueError(f"Blank {col} in {filename} row {row_idx}")
    s = raw.strip()
    if not s:
        raise ValueError(f"Blank {col} in {filename} row {row_idx}")
    try:
        d = Decimal(s)
    except InvalidOperation as exc:
        raise ValueError(f"Non-decimal {col} {raw!r} in {filename} row {row_idx}") from exc
    if not d.is_finite():
        raise ValueError(f"Non-finite {col} {raw!r} in {filename} row {row_idx}")
    return d


def dec_str(d):
    return format(d, "f")


def main():
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python solver.py gas.zip outdir")
    gas_zip, outdir = sys.argv[1], sys.argv[2]
    os.makedirs(outdir, exist_ok=True)

    partitions = []
    total_rows = 0
    pooled_sum = {c: Decimal(0) for c in COLS}
    year_means = {c: [] for c in COLS}

    with zipfile.ZipFile(gas_zip, "r") as zf:
        members = {os.path.basename(n): n for n in zf.namelist()}
        for year in YEARS:
            in_name = f"gt_{year}.csv"
            if in_name not in members:
                raise FileNotFoundError(f"Missing {in_name} in {gas_zip}")
            out_name = f"emissions_{year}.csv"
            out_path = os.path.join(outdir, out_name)

            raw_bytes = zf.read(members[in_name])
            text_stream = io.StringIO(raw_bytes.decode("utf-8-sig"), newline="")
            reader = csv.DictReader(text_stream)
            if not reader.fieldnames or not all(c in reader.fieldnames for c in COLS):
                raise ValueError(f"Missing required columns {COLS} in {in_name}")

            buf = io.StringIO(newline="")
            writer = csv.DictWriter(buf, fieldnames=list(COLS))
            writer.writeheader()

            sums = {c: Decimal(0) for c in COLS}
            mins = {c: None for c in COLS}
            maxs = {c: None for c in COLS}
            rows = 0

            for idx, row in enumerate(reader, start=2):
                out_row = {}
                for c in COLS:
                    val_raw = row[c]
                    d = parse_decimal(val_raw, c, in_name, idx)
                    sums[c] += d
                    if mins[c] is None or d < mins[c]:
                        mins[c] = d
                    if maxs[c] is None or d > maxs[c]:
                        maxs[c] = d
                    out_row[c] = val_raw
                writer.writerow(out_row)
                rows += 1

            if rows == 0:
                raise ValueError(f"No data rows in {in_name}")

            proj_bytes = buf.getvalue().encode("utf-8")
            with open(out_path, "wb") as f:
                f.write(proj_bytes)
            sha256 = hashlib.sha256(proj_bytes).hexdigest()

            part = {
                "source": out_name,
                "year": year,
                "rows": rows,
                "sha256": sha256,
            }
            for c in COLS:
                mean = sums[c] / Decimal(rows)
                part[c] = {
                    "sum": dec_str(sums[c]),
                    "min": dec_str(mins[c]),
                    "max": dec_str(maxs[c]),
                    "mean": dec_str(mean),
                }
                pooled_sum[c] += sums[c]
                year_means[c].append(mean)

            partitions.append(part)
            total_rows += rows

    pooled = {}
    for c in COLS:
        rw_mean = pooled_sum[c] / Decimal(total_rows)
        uw_mean = sum(year_means[c], Decimal(0)) / Decimal(len(YEARS))
        pooled[c] = {
            "row_weighted_mean": dec_str(rw_mean),
            "unweighted_year_mean": dec_str(uw_mean),
        }

    audit = {
        "source_url": DOI_URL,
        "units": "mg/m3",
        "total_rows": total_rows,
        "partitions": partitions,
        "pooled": pooled,
    }
    audit_path = os.path.join(outdir, "emissions-audit.json")
    with open(audit_path, "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=2)

    xlsx_path = os.path.join(outdir, "emissions-summary.xlsx")
    wb = xlsxwriter.Workbook(xlsx_path)

    fmt_title = wb.add_format({"bold": True, "font_size": 14})
    fmt_hdr = wb.add_format({"bold": True, "bg_color": "#D9E1F2", "border": 1, "align": "center", "valign": "vcenter"})
    fmt_lbl = wb.add_format({"bold": True, "border": 1})
    fmt_int = wb.add_format({"num_format": "#,##0", "border": 1})
    fmt_year = wb.add_format({"num_format": "0", "border": 1, "align": "center"})
    fmt_num = wb.add_format({"num_format": "#,##0.0000", "border": 1})
    fmt_sum = wb.add_format({"num_format": "#,##0.00", "border": 1})
    fmt_text = wb.add_format({"border": 1})
    fmt_note = wb.add_format({"text_wrap": True, "valign": "top"})
    fmt_url = wb.add_format({"font_color": "#0563C1"})

    ws_sum = wb.add_worksheet("Summary")
    ws_src = wb.add_worksheet("Sources")

    for ws in (ws_sum, ws_src):
        ws.set_landscape()
        ws.fit_to_pages(1, 1)

    # Summary sheet
    ws_sum.write("B2", "Gas Turbine CO and NOX Emission Concentration Summary", fmt_title)
    ws_sum.write("B3", "Units: mg/m3 (annual and pooled means)")

    ws_sum.write_row("B6", ["Year", "Rows", "CO Mean (mg/m3)", "NOX Mean (mg/m3)"], fmt_hdr)
    for idx, part in enumerate(partitions):
        r = 7 + idx
        ws_sum.write_formula(f"B{r}", f"=Sources!B{r}", fmt_year, part["year"])
        ws_sum.write_formula(f"C{r}", f"=Sources!C{r}", fmt_int, part["rows"])
        ws_sum.write_formula(
            f"D{r}",
            f'=IF(COUNT(Sources!C{r}:D{r})=2,IF(C{r}>0,Sources!D{r}/C{r},"n.a."),"n.a.")',
            fmt_num,
            float(Decimal(part["CO"]["mean"])),
        )
        ws_sum.write_formula(
            f"E{r}",
            f'=IF(COUNT(Sources!C{r},Sources!G{r})=2,IF(C{r}>0,Sources!G{r}/C{r},"n.a."),"n.a.")',
            fmt_num,
            float(Decimal(part["NOX"]["mean"])),
        )

    ws_sum.write("B13", "Pooled (row-weighted)", fmt_lbl)
    ws_sum.write_formula("C13", "=SUM(C7:C11)", fmt_int, total_rows)
    ws_sum.write_formula(
        "D13",
        '=IF(AND(COUNT(Sources!C7:C11)=5,MIN(Sources!C7:C11)>0,COUNT(Sources!D7:D11)=5),SUM(Sources!D7:D11)/C13,"n.a.")',
        fmt_num,
        float(Decimal(pooled["CO"]["row_weighted_mean"])),
    )
    ws_sum.write_formula(
        "E13",
        '=IF(AND(COUNT(Sources!C7:C11)=5,MIN(Sources!C7:C11)>0,COUNT(Sources!G7:G11)=5),SUM(Sources!G7:G11)/C13,"n.a.")',
        fmt_num,
        float(Decimal(pooled["NOX"]["row_weighted_mean"])),
    )

    ws_sum.write("B14", "Equal-weight year avg", fmt_lbl)
    ws_sum.write("C14", "", fmt_text)
    ws_sum.write_formula(
        "D14",
        '=IF(COUNT(D7:D11)=5,AVERAGE(D7:D11),"n.a.")',
        fmt_num,
        float(Decimal(pooled["CO"]["unweighted_year_mean"])),
    )
    ws_sum.write_formula(
        "E14",
        '=IF(COUNT(E7:E11)=5,AVERAGE(E7:E11),"n.a.")',
        fmt_num,
        float(Decimal(pooled["NOX"]["unweighted_year_mean"])),
    )

    ws_sum.merge_range(
        "B16:E18",
        "Note: Reported values are historical CO and NOX emission concentration statistics (mg/m3), "
        "not total mass emissions. Row-weighted pooled means weight each year by its observation count, "
        "whereas equal-weight year averages weight each calendar year equally.",
        fmt_note,
    )

    ws_sum.set_column("A:A", 3)
    ws_sum.set_column("B:B", 24)
    ws_sum.set_column("C:C", 14)
    ws_sum.set_column("D:E", 20)
    ws_sum.set_row(5, 22)

    # Sources sheet
    ws_src.write("B2", "Source Data Summary and Integrity Hashes", fmt_title)
    ws_src.write("B4", "Dataset DOI:")
    ws_src.write_string("B5", DOI_URL, fmt_url)

    src_headers = [
        "Year",
        "Rows",
        "CO Sum",
        "CO Min",
        "CO Max",
        "NOX Sum",
        "NOX Min",
        "NOX Max",
        "Filename",
        "SHA-256",
    ]
    ws_src.write_row("B6", src_headers, fmt_hdr)
    for idx, part in enumerate(partitions):
        r = 7 + idx
        ws_src.write_number(f"B{r}", part["year"], fmt_year)
        ws_src.write_number(f"C{r}", part["rows"], fmt_int)
        ws_src.write_number(f"D{r}", float(Decimal(part["CO"]["sum"])), fmt_sum)
        ws_src.write_number(f"E{r}", float(Decimal(part["CO"]["min"])), fmt_num)
        ws_src.write_number(f"F{r}", float(Decimal(part["CO"]["max"])), fmt_num)
        ws_src.write_number(f"G{r}", float(Decimal(part["NOX"]["sum"])), fmt_sum)
        ws_src.write_number(f"H{r}", float(Decimal(part["NOX"]["min"])), fmt_num)
        ws_src.write_number(f"I{r}", float(Decimal(part["NOX"]["max"])), fmt_num)
        ws_src.write_string(f"J{r}", part["source"], fmt_text)
        ws_src.write_string(f"K{r}", part["sha256"], fmt_text)

    ws_src.set_column("A:A", 3)
    ws_src.set_column("B:B", 10)
    ws_src.set_column("C:C", 12)
    ws_src.set_column("D:D", 16)
    ws_src.set_column("E:F", 13)
    ws_src.set_column("G:G", 16)
    ws_src.set_column("H:I", 13)
    ws_src.set_column("J:J", 20)
    ws_src.set_column("K:K", 68)
    ws_src.set_row(5, 22)

    wb.close()

    res_zip = os.path.join(outdir, "emissions-results.zip")
    with zipfile.ZipFile(res_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(audit_path, arcname="emissions-audit.json")
        zf.write(xlsx_path, arcname="emissions-summary.xlsx")


if __name__ == "__main__":
    main()

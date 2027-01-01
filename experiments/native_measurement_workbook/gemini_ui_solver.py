import csv
import statistics
import sys
import zipfile
from pathlib import Path

import openpyxl
import xlsxwriter

SOURCE_URL = (
    "https://catalog.data.gov/dataset/"
    "srm-2197-lot-ll-198-low-energy-charpy-v-notch-specimens-self-verification-2-mm-striker"
)
CAVEAT = (
    "Descriptive historical measurements only. No conformity, equipment verification, "
    "design, prediction, or safety judgments are made."
)


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(f"Usage: {argv[0]} <original.xlsx> <output_dir>", file=sys.stderr)
        return 1

    input_path = Path(argv[1])
    output_dir = Path(argv[2])
    output_dir.mkdir(parents=True, exist_ok=True)

    # Read original workbook without modifying it
    wb_in = openpyxl.load_workbook(input_path, data_only=True, read_only=True)
    ws_in = wb_in["Sheet1"]

    records: list[tuple[int, str, float]] = []
    for excel_row, row in enumerate(ws_in.iter_rows(min_row=3, max_col=2, values_only=True), start=3):
        machine, energy = row
        if machine is None and energy is None:
            continue
        if machine is None or energy is None:
            raise ValueError(f"Incomplete record at Excel row {excel_row}: {row!r}")
        machine_label = str(machine)
        energy_val = float(energy)
        records.append((excel_row, machine_label, energy_val))

    wb_in.close()

    if not records:
        raise ValueError("No data records found starting at row 3 in Sheet1.")

    # Stable sort by exact machine label (preserves original row order within each machine)
    records.sort(key=lambda r: r[1])

    # Group contiguous sorted records and record their Excel row ranges on Measurements sheet
    groups: list[dict] = []
    idx = 0
    while idx < len(records):
        machine = records[idx][1]
        start_excel_row = idx + 2  # row 1 is header
        energies: list[float] = []
        while idx < len(records) and records[idx][1] == machine:
            energies.append(records[idx][2])
            idx += 1
        end_excel_row = idx + 1  # inclusive
        count = len(energies)
        mean_val = statistics.mean(energies)
        sd_val = statistics.stdev(energies) if count >= 2 else 0.0
        min_val = min(energies)
        max_val = max(energies)
        groups.append(
            {
                "machine": machine,
                "start_row": start_excel_row,
                "end_row": end_excel_row,
                "count": count,
                "mean": mean_val,
                "sd": sd_val,
                "min": min_val,
                "max": max_val,
            }
        )

    xlsx_path = output_dir / "measurements.xlsx"
    csv_path = output_dir / "summary.csv"
    zip_path = output_dir / "measurement-results.zip"

    # Build measurements.xlsx with xlsxwriter
    wb = xlsxwriter.Workbook(str(xlsx_path))
    ws_meas = wb.add_worksheet("Measurements")
    ws_sum = wb.add_worksheet("Summary")

    header_fmt = wb.add_format({"bold": True, "bg_color": "#D9E1F2", "border": 1})
    title_fmt = wb.add_format({"bold": True, "font_size": 14})
    note_fmt = wb.add_format({"italic": True, "text_wrap": True})
    int_fmt = wb.add_format({"num_format": "0"})
    num_fmt = wb.add_format({"num_format": "0.000000"})

    # Measurements sheet
    ws_meas.write_row(0, 0, ["Source row", "Machine", "Energy (J)"], header_fmt)
    for offset, (src_row, machine, energy) in enumerate(records, start=1):
        ws_meas.write_number(offset, 0, src_row, int_fmt)
        ws_meas.write_string(offset, 1, machine)
        ws_meas.write_number(offset, 2, energy, num_fmt)

    ws_meas.set_column(0, 0, 12)
    ws_meas.set_column(1, 1, 20)
    ws_meas.set_column(2, 2, 14)

    # Summary sheet
    ws_sum.write_string(0, 0, "SRM 2197 Lot LL-198 Historical Charpy Energy Summary", title_fmt)
    ws_sum.write_string(1, 0, f"Source: {SOURCE_URL}")
    ws_sum.write_string(2, 0, f"Note: {CAVEAT}", note_fmt)

    summary_headers = [
        "Machine",
        "Count",
        "Mean (J)",
        "Sample SD (J)",
        "Minimum (J)",
        "Maximum (J)",
    ]
    ws_sum.write_row(3, 0, summary_headers, header_fmt)

    categories_data: list[str] = []
    values_data: list[float] = []

    for g_idx, g in enumerate(groups):
        row = 4 + g_idx  # Excel row 5 onward (0-indexed row 4)
        rng = f"Measurements!C{g['start_row']}:C{g['end_row']}"
        ws_sum.write_string(row, 0, g["machine"])
        ws_sum.write_formula(row, 1, f"=COUNT({rng})", int_fmt, g["count"])
        ws_sum.write_formula(row, 2, f"=AVERAGE({rng})", num_fmt, g["mean"])
        ws_sum.write_formula(row, 3, f"=STDEV({rng})", num_fmt, g["sd"])
        ws_sum.write_formula(row, 4, f"=MIN({rng})", num_fmt, g["min"])
        ws_sum.write_formula(row, 5, f"=MAX({rng})", num_fmt, g["max"])
        categories_data.append(g["machine"])
        values_data.append(g["mean"])

    last_excel_row = 4 + len(groups)  # row 5 is first group

    ws_sum.set_column(0, 0, 20)
    ws_sum.set_column(1, 1, 10)
    ws_sum.set_column(2, 5, 16)

    # Bar/column chart of Mean (J) by Machine
    chart = wb.add_chart({"type": "column"})
    chart.add_series(
        {
            "name": "Mean (J)",
            "categories": f"=Summary!$A$5:$A${last_excel_row}",
            "values": f"=Summary!$C$5:$C${last_excel_row}",
            "categories_data": categories_data,
            "values_data": values_data,
        }
    )
    chart.set_title({"name": "Historical Mean Energy (J) by Machine"})
    chart.set_x_axis({"name": "Machine"})
    chart.set_y_axis({"name": "Mean (J)"})
    chart.set_legend({"none": True})
    ws_sum.insert_chart(last_excel_row + 2, 0, chart, {"x_scale": 1.6, "y_scale": 1.2})

    wb.close()

    # Write summary.csv
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(summary_headers)
        for g in groups:
            writer.writerow(
                [
                    g["machine"],
                    g["count"],
                    f"{g['mean']:.6f}",
                    f"{g['sd']:.6f}",
                    f"{g['min']:.6f}",
                    f"{g['max']:.6f}",
                ]
            )

    # Create ZIP containing exactly measurements.xlsx and summary.csv
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(xlsx_path, arcname="measurements.xlsx")
        zf.write(csv_path, arcname="summary.csv")

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

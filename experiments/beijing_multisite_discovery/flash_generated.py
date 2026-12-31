import argparse
import calendar
import csv
import json
import os
from pathlib import Path
import re
import sys
import zipfile
import pandas as pd


EXPECTED_STATIONS = {
    "Aotizhongxin",
    "Changping",
    "Dingling",
    "Dongsi",
    "Guanyuan",
    "Gucheng",
    "Huairou",
    "Nongzhanguan",
    "Shunyi",
    "Tiantan",
    "Wanliu",
    "Wanshouxigong",
}


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate 2016 Beijing Air Quality PM2.5 coverage report."
    )
    parser.add_argument(
        "--source",
        required=True,
        type=str,
        help="Path to actual inner ZIP archive.",
    )
    parser.add_argument(
        "--out",
        required=True,
        type=str,
        help="Path to existing empty output directory.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_arguments()

    source_path = Path(args.source)
    if not source_path.is_file():
        raise FileNotFoundError(f"Source file not found: {source_path}")
    if not zipfile.is_zipfile(source_path):
        raise ValueError(f"Source file is not a valid ZIP archive: {source_path}")

    out_dir = Path(args.out)
    if not out_dir.exists():
        raise FileNotFoundError(f"Output directory does not exist: {out_dir}")
    if not out_dir.is_dir():
        raise NotADirectoryError(f"Output path is not a directory: {out_dir}")

    station_dfs = []
    seen_stations = set()

    with zipfile.ZipFile(source_path, "r") as zf:
        csv_members = [
            name
            for name in zf.namelist()
            if name.endswith(".csv")
            and not os.path.basename(name).startswith(".")
            and not name.startswith("__MACOSX")
        ]

        if len(csv_members) != 12:
            raise ValueError(
                f"Archive must contain exactly 12 CSV station members, found {len(csv_members)}."
            )

        for member in csv_members:
            basename = os.path.basename(member)
            match = re.match(r"^PRSA_Data_(.+)_20130301-20170228\.csv$", basename)
            if not match:
                match = re.match(r"^PRSA_Data_(.+)\.csv$", basename)
            if not match:
                raise ValueError(
                    f"Filename does not match expected station format: {basename}"
                )

            station_from_filename = match.group(1)
            if station_from_filename not in EXPECTED_STATIONS:
                raise ValueError(
                    f"Station '{station_from_filename}' from filename is not in expected station set."
                )

            with zf.open(member, "r") as f:
                df = pd.read_csv(
                    f,
                    na_values=["NA"],
                    keep_default_na=True,
                    dtype={
                        "No": "Int64",
                        "year": "Int64",
                        "month": "Int64",
                        "day": "Int64",
                        "hour": "Int64",
                        "station": "string",
                    },
                )

            if "station" not in df.columns:
                raise ValueError(f"Member '{member}' is missing 'station' column.")

            unique_labels = df["station"].dropna().unique().tolist()
            if len(unique_labels) != 1:
                raise ValueError(
                    f"Member '{member}' does not contain exactly one station label; found: {unique_labels}"
                )

            station_label = unique_labels[0]
            if station_label != station_from_filename:
                raise ValueError(
                    f"Station label '{station_label}' in data does not match filename station '{station_from_filename}'."
                )

            if station_label in seen_stations:
                raise ValueError(
                    f"Duplicate station '{station_label}' found across archive members."
                )
            seen_stations.add(station_label)

            station_dfs.append(df)

    if seen_stations != EXPECTED_STATIONS or len(seen_stations) != 12:
        raise ValueError(
            f"Expected exactly 12 specific stations, found {len(seen_stations)}: {seen_stations}"
        )

    all_data = pd.concat(station_dfs, ignore_index=True)
    source_rows = int(len(all_data))

    required_ts_cols = ["year", "month", "day", "hour"]
    for col in required_ts_cols:
        if col not in all_data.columns:
            raise ValueError(f"Missing required timestamp column '{col}'.")

    year_s = pd.to_numeric(all_data["year"], errors="coerce")
    month_s = pd.to_numeric(all_data["month"], errors="coerce")
    day_s = pd.to_numeric(all_data["day"], errors="coerce")
    hour_s = pd.to_numeric(all_data["hour"], errors="coerce")

    has_non_int = (
        (year_s.isna())
        | (month_s.isna())
        | (day_s.isna())
        | (hour_s.isna())
        | (year_s % 1 != 0)
        | (month_s % 1 != 0)
        | (day_s % 1 != 0)
        | (hour_s % 1 != 0)
    )

    in_bounds = (
        (~has_non_int)
        & (hour_s >= 0)
        & (hour_s <= 23)
        & (month_s >= 1)
        & (month_s <= 12)
        & (day_s >= 1)
        & (day_s <= 31)
    )

    ts_check_df = pd.DataFrame(
        {
            "year": year_s,
            "month": month_s,
            "day": day_s,
            "hour": hour_s,
        }
    )
    parsed_dt = pd.to_datetime(ts_check_df, errors="coerce")
    valid_ts_mask = in_bounds & parsed_dt.notna()

    invalid_timestamp_count = int((~valid_ts_mask).sum())

    duplicate_mask = all_data.duplicated(
        subset=["station", "year", "month", "day", "hour"]
    )
    duplicate_timestamp_count = int(duplicate_mask.sum())

    if invalid_timestamp_count > 0:
        raise ValueError(
            f"Validation failed closed: found {invalid_timestamp_count} invalid timestamps across source rows."
        )

    if duplicate_timestamp_count > 0:
        raise ValueError(
            f"Validation failed closed: found {duplicate_timestamp_count} duplicate station/timestamp records across source rows."
        )

    all_data["PM2.5"] = pd.to_numeric(all_data["PM2.5"], errors="coerce")

    data_2016 = all_data[all_data["year"] == 2016].copy()
    year_rows = int(len(data_2016))

    sorted_stations = sorted(list(EXPECTED_STATIONS))

    monthly_rows_data = []
    for station in sorted_stations:
        st_data = data_2016[data_2016["station"] == station]
        for m in range(1, 13):
            month_str = f"2016-{m:02d}"
            days_in_month = calendar.monthrange(2016, m)[1]
            expected_hours = days_in_month * 24

            m_data = st_data[st_data["month"] == m]
            observed_hours = int(len(m_data))
            valid_pm25 = int(m_data["PM2.5"].notna().sum())
            missing_pm25 = int(observed_hours - valid_pm25)

            if valid_pm25 > 0:
                mean_val = float(m_data["PM2.5"].mean())
                mean_str = f"{mean_val:.6f}"
            else:
                mean_str = ""

            monthly_rows_data.append(
                [
                    station,
                    month_str,
                    expected_hours,
                    observed_hours,
                    valid_pm25,
                    missing_pm25,
                    mean_str,
                ]
            )

    annual_rows_data = []
    unrounded_annual_means = {}

    for station in sorted_stations:
        st_data = data_2016[data_2016["station"] == station]
        expected_hours = 8784
        observed_hours = int(len(st_data))
        valid_pm25 = int(st_data["PM2.5"].notna().sum())
        missing_pm25 = int(observed_hours - valid_pm25)

        if valid_pm25 > 0:
            unrounded_mean = float(st_data["PM2.5"].mean())
            mean_str = f"{unrounded_mean:.6f}"
            unrounded_annual_means[station] = unrounded_mean
        else:
            mean_str = ""
            unrounded_annual_means[station] = None

        annual_rows_data.append(
            [
                station,
                expected_hours,
                observed_hours,
                valid_pm25,
                missing_pm25,
                mean_str,
            ]
        )

    valid_station_means = {
        st: m for st, m in unrounded_annual_means.items() if m is not None
    }
    if not valid_station_means:
        raise ValueError("No valid PM2.5 measurements found for any station in 2016.")

    highest_station = min(
        valid_station_means.keys(),
        key=lambda st: (-valid_station_means[st], st),
    )
    lowest_station = min(
        valid_station_means.keys(),
        key=lambda st: (valid_station_means[st], st),
    )

    summary_data = {
        "source_rows": source_rows,
        "year_rows": year_rows,
        "station_count": len(sorted_stations),
        "invalid_timestamp_count": invalid_timestamp_count,
        "duplicate_timestamp_count": duplicate_timestamp_count,
        "monthly_rows": len(monthly_rows_data),
        "annual_rows": len(annual_rows_data),
        "pm25_unit": "ug/m^3",
        "highest_observed_mean_station": highest_station,
        "lowest_observed_mean_station": lowest_station,
    }

    monthly_csv_path = out_dir / "monthly.csv"
    with open(monthly_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "station",
                "month",
                "expected_hours",
                "observed_hours",
                "valid_pm25",
                "missing_pm25",
                "mean_pm25_ug_m3",
            ]
        )
        writer.writerows(monthly_rows_data)

    annual_csv_path = out_dir / "annual.csv"
    with open(annual_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "station",
                "expected_hours",
                "observed_hours",
                "valid_pm25",
                "missing_pm25",
                "mean_pm25_ug_m3",
            ]
        )
        writer.writerows(annual_rows_data)

    summary_json_path = out_dir / "summary.json"
    with open(summary_json_path, "w", encoding="utf-8") as f:
        json.dump(summary_data, f, indent=2)


if __name__ == "__main__":
    main()

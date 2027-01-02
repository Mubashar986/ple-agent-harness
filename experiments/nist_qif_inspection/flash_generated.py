import csv
from decimal import Decimal
import json
import os
import sys
import xml.etree.ElementTree as ET

NS = {"q": "http://qifstandards.org/xsd/qif2"}


def main():
    if len(sys.argv) != 3:
        sys.exit(1)
    in_path, out_dir = sys.argv[1], sys.argv[2]
    abs_in = os.path.abspath(in_path)
    csv_path = os.path.join(out_dir, "measurements.csv")
    json_path = os.path.join(out_dir, "summary.json")
    if abs_in in (os.path.abspath(out_dir), os.path.abspath(csv_path), os.path.abspath(json_path)):
        raise ValueError("Output paths cannot overwrite raw source")

    root = ET.parse(in_path).getroot()

    unit_elem = root.find(".//q:FileUnits/q:PrimaryUnits/q:LinearUnit/q:UnitName", NS)
    if unit_elem is None or not unit_elem.text or not unit_elem.text.strip():
        raise ValueError("Missing or invalid LinearUnit UnitName")
    linear_unit = unit_elem.text.strip()

    char_items = {}
    ci_elem = root.find(".//q:Characteristics/q:CharacteristicItems", NS)
    if ci_elem is not None:
        for child in ci_elem:
            cid = child.get("id")
            if not cid or cid in char_items:
                raise ValueError(f"Duplicate or missing CharacteristicItem id: {cid}")
            name_elem = child.find("q:Name", NS)
            if name_elem is None or name_elem.text is None:
                raise ValueError(f"Missing Name in CharacteristicItem {cid}")
            char_items[cid] = name_elem.text.strip()

    comps = {}
    for comp in root.findall(".//q:MeasurementsResults/q:ActualComponentSets/q:ActualComponentSet/q:ActualComponent", NS):
        cid = comp.get("id")
        if not cid or cid in comps:
            raise ValueError(f"Duplicate or missing ActualComponent id: {cid}")
        sn_elem = comp.find("q:SerialNumber", NS)
        comps[cid] = sn_elem.text.strip() if (sn_elem is not None and sn_elem.text and sn_elem.text.strip()) else ""

    rows, status_counts, groups_map, groups = [], {}, {}, []
    seen_meas_ids, seen_actual_ids = set(), set()

    for meas in root.findall(".//q:MeasurementsResults/q:MeasurementResultsSet/q:MeasurementResults", NS):
        mid = meas.get("id")
        if not mid or mid in seen_meas_ids:
            raise ValueError(f"Duplicate or missing MeasurementResults id: {mid}")
        seen_meas_ids.add(mid)

        act_comps = meas.findall("q:ActualComponentIds/q:Id", NS)
        if len(act_comps) != 1:
            raise ValueError(f"MeasurementResults {mid} must reference exactly one ActualComponent")
        cid = act_comps[0].text.strip() if act_comps[0].text else ""
        if cid not in comps:
            raise ValueError(f"Unresolved component_id: {cid}")
        serial = comps[cid]

        fa_map = {}
        fa_parent = meas.find("q:MeasuredFeatures/q:FeatureActuals", NS)
        if fa_parent is not None:
            for fa in fa_parent:
                fa_id = fa.get("id")
                if not fa_id or fa_id in fa_map:
                    raise ValueError(f"Duplicate or missing FeatureActual id: {fa_id}")
                fi_elem = fa.find("q:FeatureItemId", NS)
                if fi_elem is None or not fi_elem.text or not fi_elem.text.strip():
                    raise ValueError(f"FeatureActual {fa_id} missing FeatureItemId")
                fa_map[fa_id] = fi_elem.text.strip()

        ca_parent = meas.find("q:MeasuredCharacteristics/q:CharacteristicActuals", NS)
        if ca_parent is not None:
            for ca in ca_parent:
                ca_id = ca.get("id")
                if not ca_id or ca_id in seen_actual_ids:
                    raise ValueError(f"Duplicate or missing actual_id: {ca_id}")
                seen_actual_ids.add(ca_id)

                ci_elem = ca.find("q:CharacteristicItemId", NS)
                if ci_elem is None or not ci_elem.text or not ci_elem.text.strip():
                    raise ValueError(f"CharacteristicActual {ca_id} missing CharacteristicItemId")
                item_id = ci_elem.text.strip()
                if item_id not in char_items:
                    raise ValueError(f"Unresolved CharacteristicItemId: {item_id}")

                feat_item_ids = []
                for fid_elem in ca.findall("q:FeatureActualIds/q:Id", NS):
                    if fid_elem.text is None:
                        raise ValueError(f"Empty FeatureActualId in actual {ca_id}")
                    fid = fid_elem.text.strip()
                    if fid not in fa_map:
                        raise ValueError(f"Unresolved FeatureActualId: {fid}")
                    feat_item_ids.append(fa_map[fid])
                feature_item_ids_str = ";".join(feat_item_ids)

                val_elem = ca.find("q:Value", NS)
                if val_elem is None or val_elem.text is None:
                    raise ValueError(f"Missing Value in actual {ca_id}")
                val_text = val_elem.text.strip()
                try:
                    dec = Decimal(val_text)
                    if not dec.is_finite():
                        raise ValueError()
                except Exception:
                    raise ValueError(f"Invalid numeric value in actual {ca_id}: {val_text}")

                stat_elem = ca.find("q:Status/q:CharacteristicStatusEnum", NS)
                if stat_elem is None or not stat_elem.text or not stat_elem.text.strip():
                    raise ValueError(f"Missing CharacteristicStatusEnum in actual {ca_id}")
                status_str = stat_elem.text.strip()

                row = {
                    "result_id": mid,
                    "component_id": cid,
                    "serial": serial,
                    "actual_id": ca_id,
                    "item_id": item_id,
                    "item_name": char_items[item_id],
                    "feature_item_ids": feature_item_ids_str,
                    "value": val_text,
                    "status": status_str,
                    "unit": linear_unit,
                }
                rows.append(row)

                status_counts[status_str] = status_counts.get(status_str, 0) + 1
                group_key = (item_id, feature_item_ids_str)
                if group_key not in groups_map:
                    g_obj = {
                        "item_id": item_id,
                        "item_name": char_items[item_id],
                        "feature_item_ids": feature_item_ids_str,
                        "status_counts": {},
                    }
                    groups_map[group_key] = g_obj
                    groups.append(g_obj)
                g_sc = groups_map[group_key]["status_counts"]
                g_sc[status_str] = g_sc.get(status_str, 0) + 1

    os.makedirs(out_dir, exist_ok=True)
    cols = ["result_id", "component_id", "serial", "actual_id", "item_id", "item_name", "feature_item_ids", "value", "status", "unit"]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=cols)
        writer.writeheader()
        writer.writerows(rows)

    summary_data = {
        "rows": len(rows),
        "components": len(comps),
        "missing_serial_components": sum(1 for s in comps.values() if not s),
        "status_counts": status_counts,
        "groups": groups,
    }
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(summary_data, f, indent=2)


if __name__ == "__main__":
    main()

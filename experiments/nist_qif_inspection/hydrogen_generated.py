from __future__ import annotations
import csv
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

NS = "http://qifstandards.org/xsd/qif2"

def q(tag: str) -> str:
    return f"{{{NS}}}{tag}"

def find_one(el: ET.Element, *tags: str) -> ET.Element:
    cur = el
    for tag in tags:
        matches = cur.findall(q(tag))
        if len(matches) != 1:
            raise ValueError(f"Expected 1 {tag}, found {len(matches)}")
        cur = matches[0]
    return cur

def opt_one(el: ET.Element, tag: str) -> ET.Element | None:
    matches = el.findall(q(tag))
    if len(matches) > 1:
        raise ValueError(f"Ambiguous {tag}: {len(matches)}")
    return matches[0] if matches else None

def req_text(el: ET.Element) -> str:
    txt = (el.text or "").strip()
    if not txt:
        raise ValueError(f"Missing text for {el.tag}")
    return txt

def req_id(el: ET.Element) -> str:
    val = (el.attrib.get("id") or "").strip()
    if not val:
        raise ValueError(f"Missing id on {el.tag}")
    return val

def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(2)
    in_path, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
    if not in_path.is_file() or out_dir.exists():
        raise SystemExit(1)
    root = ET.parse(in_path).getroot()
    if not root.tag.startswith(f"{{{NS}}}"):
        raise ValueError("Invalid XML namespace")
    unit = req_text(find_one(root, "FileUnits", "PrimaryUnits", "LinearUnit", "UnitName"))
    char_items: dict[str, str] = {}
    for ch in find_one(root, "Characteristics", "CharacteristicItems"):
        cid = req_id(ch)
        if cid in char_items:
            raise ValueError(f"Duplicate characteristic item id: {cid}")
        char_items[cid] = req_text(find_one(ch, "Name"))
    mr_root = find_one(root, "MeasurementsResults")
    components: dict[str, str] = {}
    for ac in find_one(mr_root, "ActualComponentSets").findall(f"{q('ActualComponentSet')}/{q('ActualComponent')}"):
        comp_id = req_id(ac)
        if comp_id in components:
            raise ValueError(f"Duplicate component id: {comp_id}")
        sn_el = opt_one(ac, "SerialNumber")
        components[comp_id] = (sn_el.text or "").strip() if sn_el is not None else ""
    rows: list[dict[str, str]] = []
    status_counts: dict[str, int] = {}
    groups_map: dict[tuple[str, str], dict[str, object]] = {}
    seen_results: set[str] = set()
    seen_actuals: set[str] = set()
    for mr in find_one(mr_root, "MeasurementResultsSet").findall(q("MeasurementResults")):
        result_id = req_id(mr)
        if result_id in seen_results:
            raise ValueError(f"Duplicate measurement result id: {result_id}")
        seen_results.add(result_id)
        comp_id = req_text(find_one(mr, "ActualComponentIds", "Id"))
        if comp_id not in components:
            raise ValueError(f"Unresolved component id: {comp_id}")
        serial = components[comp_id]
        feature_actuals: dict[str, str] = {}
        mf_el = opt_one(mr, "MeasuredFeatures")
        fa_container = opt_one(mf_el, "FeatureActuals") if mf_el is not None else None
        if fa_container is not None:
            for fa in fa_container:
                fa_id = req_id(fa)
                if fa_id in feature_actuals:
                    raise ValueError(f"Duplicate feature actual id: {fa_id}")
                feature_actuals[fa_id] = req_text(find_one(fa, "FeatureItemId"))
        mc_el = opt_one(mr, "MeasuredCharacteristics")
        ca_container = opt_one(mc_el, "CharacteristicActuals") if mc_el is not None else None
        if ca_container is None:
            continue
        for ca in ca_container:
            actual_id = req_id(ca)
            if actual_id in seen_actuals:
                raise ValueError(f"Duplicate characteristic actual id: {actual_id}")
            seen_actuals.add(actual_id)
            item_id = req_text(find_one(ca, "CharacteristicItemId"))
            if item_id not in char_items:
                raise ValueError(f"Unresolved characteristic item id: {item_id}")
            item_name = char_items[item_id]
            fids: list[str] = []
            fai_el = opt_one(ca, "FeatureActualIds")
            if fai_el is not None:
                for id_el in fai_el.findall(q("Id")):
                    fa_ref = req_text(id_el)
                    if fa_ref not in feature_actuals:
                        raise ValueError(f"Unresolved feature actual id: {fa_ref}")
                    fids.append(feature_actuals[fa_ref])
            feature_item_ids = ";".join(fids)
            val_text = req_text(find_one(ca, "Value"))
            try:
                dec = Decimal(val_text)
            except InvalidOperation as exc:
                raise ValueError(f"Invalid decimal value: {val_text}") from exc
            if not dec.is_finite():
                raise ValueError(f"Non-finite decimal value: {val_text}")
            status = req_text(find_one(ca, "Status", "CharacteristicStatusEnum"))
            rows.append({
                "result_id": result_id, "component_id": comp_id, "serial": serial,
                "actual_id": actual_id, "item_id": item_id, "item_name": item_name,
                "feature_item_ids": feature_item_ids, "value": val_text,
                "status": status, "unit": unit,
            })
            status_counts[status] = status_counts.get(status, 0) + 1
            gkey = (item_id, feature_item_ids)
            if gkey not in groups_map:
                groups_map[gkey] = {"item_id": item_id, "item_name": item_name, "feature_item_ids": feature_item_ids, "status_counts": {}}
            gcounts = groups_map[gkey]["status_counts"]
            assert isinstance(gcounts, dict)
            gcounts[status] = gcounts.get(status, 0) + 1
    out_dir.mkdir(parents=True, exist_ok=False)
    fields = ["result_id", "component_id", "serial", "actual_id", "item_id", "item_name", "feature_item_ids", "value", "status", "unit"]
    with (out_dir / "measurements.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    summary = {
        "rows": len(rows), "components": len(components),
        "missing_serial_components": sum(1 for s in components.values() if not s),
        "status_counts": status_counts, "groups": list(groups_map.values()),
    }
    with (out_dir / "summary.json").open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

if __name__ == "__main__":
    main()

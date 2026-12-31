import argparse
import json
import math
import sys
from pathlib import Path

import cadquery as cq


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Partition a single-solid STEP model into NE, NW, SE, SW STEP quadrants."
    )
    parser.add_argument("--source", required=True, help="Path to source STEP file.")
    parser.add_argument("--out", required=True, help="Path to existing empty output directory.")
    return parser.parse_args()


def bbox_to_list(bb: cq.BoundBox) -> list[float]:
    return [
        float(bb.xmin),
        float(bb.ymin),
        float(bb.zmin),
        float(bb.xmax),
        float(bb.ymax),
        float(bb.zmax),
    ]


def validate_bounds(bounds: list[float]) -> None:
    if len(bounds) != 6 or not all(math.isfinite(v) for v in bounds):
        raise ValueError("Invalid non-finite bounding box.")
    if bounds[3] <= bounds[0] or bounds[4] <= bounds[1] or bounds[5] <= bounds[2]:
        raise ValueError("Degenerate bounding box.")


def main() -> int:
    args = parse_args()
    source_path = Path(args.source)
    out_dir = Path(args.out)

    if not source_path.is_file():
        print(f"Error: source file does not exist: {source_path}", file=sys.stderr)
        return 1

    if not out_dir.is_dir():
        print(f"Error: output directory does not exist: {out_dir}", file=sys.stderr)
        return 1

    if any(out_dir.iterdir()):
        print(f"Error: output directory is not empty: {out_dir}", file=sys.stderr)
        return 1

    created_files: list[Path] = []

    try:
        imported = cq.importers.importStep(str(source_path))
        source_solids = imported.solids().vals()
        if len(source_solids) != 1:
            raise ValueError(
                f"Expected exactly 1 solid in source STEP, found {len(source_solids)}."
            )

        source_solid = source_solids[0]
        if not source_solid.isValid():
            raise ValueError("Source solid is invalid.")

        source_volume = float(source_solid.Volume())
        if not math.isfinite(source_volume) or source_volume <= 0.0:
            raise ValueError(f"Source solid must have positive volume, got {source_volume}.")

        bb = source_solid.BoundingBox()
        validate_bounds(bbox_to_list(bb))

        split_x = 0.5 * (float(bb.xmin) + float(bb.xmax))
        split_y = 0.5 * (float(bb.ymin) + float(bb.ymax))

        margin = max(10.0, float(bb.xlen), float(bb.ylen), float(bb.zlen))
        xmin_ext = float(bb.xmin) - margin
        xmax_ext = float(bb.xmax) + margin
        ymin_ext = float(bb.ymin) - margin
        ymax_ext = float(bb.ymax) + margin
        zmin_ext = float(bb.zmin) - margin
        z_height = (float(bb.zmax) + margin) - zmin_ext

        quadrant_boxes = {
            "NE": cq.Solid.makeBox(
                xmax_ext - split_x,
                ymax_ext - split_y,
                z_height,
                cq.Vector(split_x, split_y, zmin_ext),
            ),
            "NW": cq.Solid.makeBox(
                split_x - xmin_ext,
                ymax_ext - split_y,
                z_height,
                cq.Vector(xmin_ext, split_y, zmin_ext),
            ),
            "SE": cq.Solid.makeBox(
                xmax_ext - split_x,
                split_y - ymin_ext,
                z_height,
                cq.Vector(split_x, ymin_ext, zmin_ext),
            ),
            "SW": cq.Solid.makeBox(
                split_x - xmin_ext,
                split_y - ymin_ext,
                z_height,
                cq.Vector(xmin_ext, ymin_ext, zmin_ext),
            ),
        }

        parts_report: dict[str, dict[str, object]] = {}
        sum_volume = 0.0
        bbox_tol = 0.05

        for name in ("NE", "NW", "SE", "SW"):
            cutter = quadrant_boxes[name]
            intersected = source_solid.intersect(cutter)
            part_solids = cq.Workplane(obj=intersected).solids().vals()
            if not part_solids:
                raise ValueError(f"Quadrant {name} produced no solids.")

            for s in part_solids:
                if not s.isValid() or s.Volume() <= 0.0:
                    raise ValueError(f"Quadrant {name} contains an invalid or empty solid.")

            export_shape = (
                part_solids[0]
                if len(part_solids) == 1
                else cq.Compound.makeCompound(part_solids)
            )
            if not export_shape.isValid():
                raise ValueError(f"Quadrant {name} compound shape is invalid.")

            filename = f"{name}.step"
            step_path = out_dir / filename
            created_files.append(step_path)
            cq.exporters.export(cq.Workplane(obj=export_shape), str(step_path), exportType="STEP")

            reimported = cq.importers.importStep(str(step_path))
            re_solids = reimported.solids().vals()
            if not re_solids:
                raise ValueError(f"Reimported {filename} contains no solids.")

            part_vol = 0.0
            for s in re_solids:
                if not s.isValid():
                    raise ValueError(f"Reimported {filename} contains an invalid solid.")
                v = float(s.Volume())
                if not math.isfinite(v) or v <= 0.0:
                    raise ValueError(f"Reimported {filename} contains a non-positive volume solid.")
                part_vol += v

            re_compound = (
                re_solids[0]
                if len(re_solids) == 1
                else cq.Compound.makeCompound(re_solids)
            )
            part_bounds = bbox_to_list(re_compound.BoundingBox())
            validate_bounds(part_bounds)

            if "E" in name and part_bounds[0] < split_x - bbox_tol:
                raise ValueError(f"Quadrant {name} violates x >= split_x bound.")
            if "W" in name and part_bounds[3] > split_x + bbox_tol:
                raise ValueError(f"Quadrant {name} violates x <= split_x bound.")
            if "N" in name and part_bounds[1] < split_y - bbox_tol:
                raise ValueError(f"Quadrant {name} violates y >= split_y bound.")
            if "S" in name and part_bounds[4] > split_y + bbox_tol:
                raise ValueError(f"Quadrant {name} violates y <= split_y bound.")

            sum_volume += part_vol
            parts_report[name] = {
                "file": filename,
                "volume_mm3": part_vol,
                "bounds_mm": part_bounds,
                "solid_count": len(re_solids),
            }

        residual = sum_volume - source_volume
        if abs(residual) > 0.02:
            raise ValueError(
                f"Volume conservation check failed: residual {residual:.6f} mm^3 exceeds 0.02 mm^3."
            )

        report = {
            "source_volume_mm3": source_volume,
            "split_x_mm": split_x,
            "split_y_mm": split_y,
            "parts": parts_report,
            "sum_volume_mm3": sum_volume,
            "residual_mm3": residual,
        }

        report_path = out_dir / "report.json"
        created_files.append(report_path)
        with report_path.open("w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)

    except Exception as exc:
        for path in created_files:
            try:
                if path.exists():
                    path.unlink()
            except OSError:
                pass
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())

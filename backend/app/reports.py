"""CSV and multi-sheet Excel (.xlsx) report generator."""

from __future__ import annotations

import csv
import io
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from . import database

CSV_COLUMNS = [
    "inspection_id",
    "batch_id",
    "batch_name",
    "depot",
    "inspector",
    "vehicle_plate",
    "fleet_group",
    "mileage_km",
    "filename",
    "is_damaged",
    "damage_count",
    "severity_score",
    "priority_tier",
    "primary_damage",
    "detected_damages_csv",
    "is_flagged",
    "repair_status",
    "notes",
    "inspected_at",
]

DETECTION_COLUMNS = [
    "detection_id",
    "inspection_id",
    "batch_id",
    "vehicle_plate",
    "damage_class",
    "probability",
    "threshold",
    "detected",
    "bbox_x",
    "bbox_y",
    "bbox_w",
    "bbox_h",
    "area_pct",
]

DISPATCH_COLUMNS = [
    "dispatch_id",
    "inspection_id",
    "batch_id",
    "vehicle_plate",
    "fleet_group",
    "depot",
    "priority_tier",
    "severity_score",
    "primary_damage",
    "detected_damages_csv",
    "assigned_to",
    "status",
    "created_at",
    "updated_at",
    "notes",
]


def _filter_inspections_data(
    batch_id: int | None, classes: list[str]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Fetch filtered inspections, detections, dispatches, and summary metrics."""
    inspections = database.list_inspections(batch_id=batch_id)
    inspection_ids = {item["inspection_id"] for item in inspections}
    plate_by_insp = {item["inspection_id"]: item["vehicle_plate"] for item in inspections}
    batch_by_insp = {item["inspection_id"]: item["batch_id"] for item in inspections}

    detections: list[dict[str, Any]] = []
    for item in inspections:
        iid = item["inspection_id"]
        bid = batch_by_insp[iid]
        plate = plate_by_insp[iid]
        for det in item["detections"]:
            detections.append(
                {
                    "detection_id": det["detection_id"],
                    "inspection_id": iid,
                    "batch_id": bid,
                    "vehicle_plate": plate,
                    "damage_class": det["damage_class"],
                    "probability": det["probability"],
                    "threshold": det["threshold"],
                    "detected": det["detected"],
                    "bbox_x": det["bbox_x"],
                    "bbox_y": det["bbox_y"],
                    "bbox_w": det["bbox_w"],
                    "bbox_h": det["bbox_h"],
                    "area_pct": det["area_pct"],
                }
            )

    all_dispatches = database.list_dispatches()
    dispatches = (
        [d for d in all_dispatches if d["inspection_id"] in inspection_ids]
        if batch_id is not None
        else all_dispatches
    )

    total_vehicles = len(inspections)
    damaged_vehicles = sum(1 for i in inspections if i["is_damaged"])
    healthy_vehicles = total_vehicles - damaged_vehicles
    damage_rate_pct = round((damaged_vehicles / total_vehicles) * 100.0, 1) if total_vehicles else 0.0
    avg_severity = (
        round(sum(i["severity_score"] for i in inspections) / total_vehicles, 1)
        if total_vehicles
        else 0.0
    )

    tier_counts = {
        tier: sum(1 for i in inspections if i["priority_tier"] == tier)
        for tier in ("Critical", "High", "Medium", "Low", "No Damage")
    }
    open_dispatches = sum(1 for d in dispatches if d["status"] != "Resolved")

    class_stats: list[dict[str, Any]] = []
    for cls in classes:
        cls_dets = [d for d in detections if d["damage_class"] == cls]
        confirmed = sum(1 for d in cls_dets if d["detected"])
        avg_prob = round(sum(d["probability"] for d in cls_dets) / len(cls_dets), 4) if cls_dets else 0.0
        class_stats.append(
            {
                "damage_class": cls,
                "confirmed_detections": confirmed,
                "avg_probability": avg_prob,
            }
        )

    batch_info = database.get_batch_by_id(batch_id) if batch_id is not None else None
    summary = {
        "generated_at": database.utc_now_iso(),
        "scope": batch_info["batch_name"] if batch_info else "All Batches",
        "total_batches": 1 if batch_info else len(database.list_batches()),
        "total_vehicles": total_vehicles,
        "damaged_vehicles": damaged_vehicles,
        "healthy_vehicles": healthy_vehicles,
        "damage_rate_pct": damage_rate_pct,
        "critical_count": tier_counts["Critical"],
        "high_count": tier_counts["High"],
        "medium_count": tier_counts["Medium"],
        "low_count": tier_counts["Low"],
        "no_damage_count": tier_counts["No Damage"],
        "open_dispatches": open_dispatches,
        "avg_severity": avg_severity,
        "class_stats": class_stats,
    }
    return inspections, detections, dispatches, summary


def build_csv_bytes(batch_id: int | None, classes: list[str]) -> bytes:
    """Render vehicle inspections report as UTF-8 CSV bytes."""
    inspections, _, _, _ = _filter_inspections_data(batch_id, classes)
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_COLUMNS, extrasaction="ignore")
    writer.writeheader()
    for row in inspections:
        writer.writerow({col: row.get(col, "") for col in CSV_COLUMNS})
    return buf.getvalue().encode("utf-8-sig")


def _style_table_sheet(ws: Any, headers: list[str], rows: list[list[Any]]) -> None:
    """Populate and style a structured Excel worksheet."""
    header_fill = PatternFill(start_color="1E3A5F", end_color="1E3A5F", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_align = Alignment(horizontal="left", vertical="center")

    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = header_align

    for row_vals in rows:
        ws.append(row_vals)

    ws.freeze_panes = "A2"
    for col_idx, header in enumerate(headers, start=1):
        max_len = len(str(header))
        for r_idx in range(2, len(rows) + 2):
            val = ws.cell(row=r_idx, column=col_idx).value
            if val is not None:
                max_len = max(max_len, len(str(val)))
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max(max_len + 4, 12), 48)


def build_xlsx_bytes(batch_id: int | None, classes: list[str]) -> bytes:
    """Render 4-sheet Excel workbook matching locked sheet names."""
    inspections, detections, dispatches, summary = _filter_inspections_data(batch_id, classes)

    wb = Workbook()

    # Sheet 1: Executive Summary
    ws_summary = wb.active
    ws_summary.title = "Executive Summary"
    summary_rows = [
        ["Generated At (UTC)", summary["generated_at"]],
        ["Report Scope", summary["scope"]],
        ["Total Batches", summary["total_batches"]],
        ["Total Vehicles Inspected", summary["total_vehicles"]],
        ["Damaged Vehicles", summary["damaged_vehicles"]],
        ["Healthy Vehicles", summary["healthy_vehicles"]],
        ["Damage Rate (%)", summary["damage_rate_pct"]],
        ["Critical Priority Count", summary["critical_count"]],
        ["High Priority Count", summary["high_count"]],
        ["Medium Priority Count", summary["medium_count"]],
        ["Low Priority Count", summary["low_count"]],
        ["No Damage Count", summary["no_damage_count"]],
        ["Open Repair Dispatches", summary["open_dispatches"]],
        ["Average Severity Score", summary["avg_severity"]],
    ]
    _style_table_sheet(ws_summary, ["Metric", "Value"], summary_rows)

    start_row = len(summary_rows) + 3
    sub_fill = PatternFill(start_color="3F72AF", end_color="3F72AF", fill_type="solid")
    sub_font = Font(bold=True, color="FFFFFF", size=11)
    class_headers = ["Damage Class", "Confirmed Detections", "Average Probability"]
    for idx, text in enumerate(class_headers, start=1):
        cell = ws_summary.cell(row=start_row, column=idx, value=text)
        cell.fill = sub_fill
        cell.font = sub_font

    for offset, cstat in enumerate(summary["class_stats"], start=1):
        ws_summary.cell(row=start_row + offset, column=1, value=cstat["damage_class"])
        ws_summary.cell(row=start_row + offset, column=2, value=cstat["confirmed_detections"])
        ws_summary.cell(row=start_row + offset, column=3, value=cstat["avg_probability"])

    ws_summary.column_dimensions["A"].width = 30
    ws_summary.column_dimensions["B"].width = 26
    ws_summary.column_dimensions["C"].width = 22

    # Sheet 2: Vehicle Inspections
    ws_insp = wb.create_sheet(title="Vehicle Inspections")
    insp_rows = [[row.get(col, "") for col in CSV_COLUMNS] for row in inspections]
    _style_table_sheet(ws_insp, CSV_COLUMNS, insp_rows)

    # Sheet 3: Damage Detections
    ws_det = wb.create_sheet(title="Damage Detections")
    det_rows = [[row.get(col, "") for col in DETECTION_COLUMNS] for row in detections]
    _style_table_sheet(ws_det, DETECTION_COLUMNS, det_rows)

    # Sheet 4: Repair Dispatches
    ws_disp = wb.create_sheet(title="Repair Dispatches")
    disp_rows = [[row.get(col, "") for col in DISPATCH_COLUMNS] for row in dispatches]
    _style_table_sheet(ws_disp, DISPATCH_COLUMNS, disp_rows)

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()

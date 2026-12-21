"""FastAPI application for Fleet Vehicle Damage Inspection, Grad-CAM, SQLite, Reports, and Power BI."""

from __future__ import annotations

import io
import json
import re
import uuid
import zipfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps
from pydantic import BaseModel, Field

from . import database, demo_generator, model_engine, reports

ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


class InspectionPatchRequest(BaseModel):
    vehicle_plate: str | None = None
    fleet_group: str | None = None
    mileage_km: int | None = Field(default=None, ge=0)
    notes: str | None = None


class DispatchCreateRequest(BaseModel):
    inspection_id: int
    assigned_to: str = ""
    notes: str = ""


class DispatchPatchRequest(BaseModel):
    status: str | None = None
    assigned_to: str | None = None
    notes: str | None = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Ensure SQLite tables and deterministic CNN engine are ready on startup."""
    database.ensure_storage_dirs()
    database.init_db()
    model_engine.get_engine()
    yield


database.ensure_storage_dirs()
database.init_db()

app = FastAPI(
    title="Fleet Vehicle Damage Inspection & Dispatch API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
        "http://localhost:3002",
        "http://127.0.0.1:3002",
        "http://localhost:3003",
        "http://127.0.0.1:3003",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/storage", StaticFiles(directory=str(database.STORAGE_DIR)), name="storage")


def _sanitize_stem(name: str) -> str:
    stem = Path(name).stem or "vehicle"
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_")
    return (cleaned or "vehicle")[:48]


def _default_plate_from_filename(filename: str, index: int) -> str:
    stem = Path(filename).stem.strip()
    cleaned = re.sub(r"[^A-Za-z0-9-]+", "-", stem).strip("-").upper()
    if 3 <= len(cleaned) <= 16:
        return cleaned
    return f"VEH-{index:03d}"


def _unpack_uploaded_images(upload_items: list[tuple[str, bytes]]) -> list[tuple[str, bytes]]:
    """Extract individual image payloads from direct image files and/or .zip archives."""
    extracted: list[tuple[str, bytes]] = []
    for raw_name, raw_bytes in upload_items:
        filename = Path(raw_name or "upload.jpg").name
        ext = Path(filename).suffix.lower()
        if ext == ".zip":
            try:
                with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
                    for info in zf.infolist():
                        if info.is_dir():
                            continue
                        member_name = Path(info.filename).name
                        if not member_name or member_name.startswith(".") or "__MACOSX" in info.filename:
                            continue
                        if Path(member_name).suffix.lower() in ALLOWED_IMAGE_EXTS:
                            extracted.append((member_name, zf.read(info.filename)))
            except zipfile.BadZipFile as exc:
                raise HTTPException(status_code=400, detail=f"Invalid ZIP archive '{filename}': {exc}") from exc
        elif ext in ALLOWED_IMAGE_EXTS:
            extracted.append((filename, raw_bytes))
    return extracted


def _build_metadata_lookup(metadata_json: str) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Parse metadata_json array safely and build filename lookup maps."""
    try:
        parsed = json.loads(metadata_json or "[]")
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid metadata_json: {exc}") from exc

    if not isinstance(parsed, list):
        raise HTTPException(status_code=400, detail="metadata_json must be a JSON array")

    by_name: dict[str, dict[str, Any]] = {}
    ordered: list[dict[str, Any]] = []
    for entry in parsed:
        if not isinstance(entry, dict):
            continue
        ordered.append(entry)
        fname = str(entry.get("filename") or "").strip()
        if fname:
            by_name[fname] = entry
            by_name[Path(fname).name] = entry
            by_name[Path(fname).name.lower()] = entry
    return by_name, ordered


def _run_batch_pipeline(
    *,
    batch_name: str,
    depot: str,
    inspector: str,
    image_records: list[dict[str, Any]],
) -> dict[str, Any]:
    """Persist originals, run CNN + Grad-CAM inference, store SQLite rows, and return batch summary."""
    engine = model_engine.get_engine()
    analyzed_items: list[dict[str, Any]] = []

    for rec in image_records:
        uid = uuid.uuid4().hex[:12]
        safe_stem = _sanitize_stem(rec["filename"])
        orig_filename = f"{uid}_{safe_stem}.png"
        heatmap_filename = f"{uid}_{safe_stem}_gradcam.png"

        rgb_img: Image.Image = rec["image"]
        orig_path = database.UPLOADS_DIR / orig_filename
        rgb_img.save(orig_path, format="PNG")

        inference = engine.analyze_image(rgb_img, heatmap_filename=heatmap_filename)
        analyzed_items.append(
            {
                **rec,
                "original_url": f"/storage/uploads/{orig_filename}",
                "heatmap_url": inference["heatmap_url"],
                "inference": inference,
            }
        )

    dispatches_created = 0
    created_inspection_ids: list[int] = []
    with database.get_connection() as conn:
        batch_id = database.create_batch(
            conn,
            batch_name=batch_name,
            depot=depot,
            inspector=inspector,
        )
        for item in analyzed_items:
            insp_id, disp_id = database.insert_inspection_with_detections(
                conn,
                batch_id=batch_id,
                filename=item["filename"],
                vehicle_plate=item["vehicle_plate"],
                fleet_group=item["fleet_group"],
                mileage_km=item["mileage_km"],
                original_url=item["original_url"],
                heatmap_url=item["heatmap_url"],
                inference_result=item["inference"],
            )
            created_inspection_ids.append(insp_id)
            if disp_id is not None:
                dispatches_created += 1

    batch_summary = database.get_batch_by_id(batch_id)
    inspections = database.list_inspections(batch_id=batch_id)
    return {
        "batch": batch_summary,
        "inspections": inspections,
        "dispatches_created": dispatches_created,
    }


@app.get("/api/health")
def get_health() -> dict[str, Any]:
    """Health check with model status, thresholds, and current DB row counts."""
    engine = model_engine.get_engine()
    return {
        "status": "ok",
        "model_loaded": engine.model_loaded,
        "model_name": engine.model_name,
        "keras_version": engine.keras_version,
        "classes": engine.classes,
        "thresholds": engine.thresholds,
        "image_size": engine.image_size,
        "db_backend": database.get_db_backend_info()["backend"],
        "db_counts": database.get_db_counts(),
    }


@app.post("/api/batches/analyze")
async def analyze_batch(
    batch_name: str = Form("Inspection Batch"),
    depot: str = Form("Main Depot"),
    inspector: str = Form("Fleet Coordinator"),
    metadata_json: str = Form("[]"),
    files: list[UploadFile] = File(...),
) -> dict[str, Any]:
    """Analyze uploaded vehicle images and/or .zip archives through the deterministic CNN pipeline."""
    meta_by_name, meta_ordered = _build_metadata_lookup(metadata_json)

    raw_uploads: list[tuple[str, bytes]] = []
    for upload in files:
        content = await upload.read()
        if content:
            raw_uploads.append((upload.filename or "upload.jpg", content))

    unpacked = _unpack_uploaded_images(raw_uploads)
    if not unpacked:
        raise HTTPException(
            status_code=400,
            detail="No supported image files (.jpg, .jpeg, .png, .webp) found in upload.",
        )

    image_records: list[dict[str, Any]] = []
    for idx, (filename, img_bytes) in enumerate(unpacked, start=1):
        try:
            pil_img = Image.open(io.BytesIO(img_bytes))
            pil_img = ImageOps.exif_transpose(pil_img).convert("RGB")
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Corrupt or unreadable image '{filename}': {exc}") from exc

        meta = (
            meta_by_name.get(filename)
            or meta_by_name.get(filename.lower())
            or (meta_ordered[idx - 1] if idx - 1 < len(meta_ordered) else {})
        )
        plate = str(meta.get("vehicle_plate") or "").strip() or _default_plate_from_filename(filename, idx)
        fleet_group = str(meta.get("fleet_group") or "").strip() or "General"
        try:
            mileage_km = max(0, int(meta.get("mileage_km") or 0))
        except (TypeError, ValueError):
            mileage_km = 0

        image_records.append(
            {
                "filename": filename,
                "vehicle_plate": plate,
                "fleet_group": fleet_group,
                "mileage_km": mileage_km,
                "image": pil_img,
            }
        )

    return _run_batch_pipeline(
        batch_name=batch_name,
        depot=depot,
        inspector=inspector,
        image_records=image_records,
    )


@app.get("/api/batches")
def list_batches() -> list[dict[str, Any]]:
    """List all inspection batches with aggregate counts."""
    return database.list_batches()


@app.delete("/api/batches/{batch_id}")
def delete_batch(batch_id: int) -> dict[str, Any]:
    """Delete a batch, cascade DB records, and clean stored upload/heatmap assets."""
    result = database.delete_batch(batch_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Batch {batch_id} not found")
    return result


@app.post("/api/demo/seed-sample-batch")
def seed_sample_batch() -> dict[str, Any]:
    """Generate 6 synthetic vehicle images and run them through the real CNN + Grad-CAM + DB pipeline."""
    samples = demo_generator.generate_sample_vehicles()
    return _run_batch_pipeline(
        batch_name="Sample Verification Batch",
        depot="Main Depot",
        inspector="System Verification",
        image_records=samples,
    )


def _parse_optional_int(val: str | None, name: str) -> int | None:
    """Accept omitted, empty, 'all', or integer query values without 422 errors."""
    if val is None:
        return None
    stripped = val.strip()
    if not stripped or stripped.lower() == "all":
        return None
    try:
        return int(stripped)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid integer for '{name}': {val}") from exc


@app.get("/api/inspections")
def list_inspections(
    batch_id: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    damaged_only: bool = Query(default=False),
    damage_class: str | None = Query(default=None),
    search: str | None = Query(default=None),
) -> list[dict[str, Any]]:
    """List inspections with optional filtering and nested detection arrays."""
    parsed_batch_id = _parse_optional_int(batch_id, "batch_id")
    return database.list_inspections(
        batch_id=parsed_batch_id,
        priority=priority,
        damaged_only=damaged_only,
        damage_class=damage_class,
        search=search,
    )


@app.get("/api/inspections/{inspection_id}")
def get_inspection(inspection_id: int) -> dict[str, Any]:
    """Return single inspection detail with detections and linked dispatch."""
    item = database.get_inspection_detail(inspection_id)
    if item is None:
        raise HTTPException(status_code=404, detail=f"Inspection {inspection_id} not found")
    return item


@app.patch("/api/inspections/{inspection_id}")
def patch_inspection(inspection_id: int, payload: InspectionPatchRequest) -> dict[str, Any]:
    """Update mutable inspection metadata fields."""
    updated = database.update_inspection(
        inspection_id,
        vehicle_plate=payload.vehicle_plate,
        fleet_group=payload.fleet_group,
        mileage_km=payload.mileage_km,
        notes=payload.notes,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail=f"Inspection {inspection_id} not found")
    return updated


@app.get("/api/reports/export")
def export_report(
    format: str = Query(default="csv"),
    batch_id: str | None = Query(default=None),
) -> Response:
    """Downloadable CSV or multi-sheet XLSX report."""
    fmt = format.strip().lower()
    parsed_batch_id = _parse_optional_int(batch_id, "batch_id")
    engine = model_engine.get_engine()
    suffix = f"_batch_{parsed_batch_id}" if parsed_batch_id is not None else ""

    if fmt == "csv":
        content = reports.build_csv_bytes(batch_id=parsed_batch_id, classes=engine.classes)
        return Response(
            content=content,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="fleet_damage_report{suffix}.csv"'
            },
        )
    if fmt == "xlsx":
        content = reports.build_xlsx_bytes(batch_id=parsed_batch_id, classes=engine.classes)
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={
                "Content-Disposition": f'attachment; filename="fleet_damage_report{suffix}.xlsx"'
            },
        )
    raise HTTPException(status_code=400, detail="Unsupported format. Use 'csv' or 'xlsx'.")


@app.get("/api/dispatches")
def list_dispatches(
    status: str | None = Query(default=None),
    priority: str | None = Query(default=None),
) -> list[dict[str, Any]]:
    """List repair dispatches joined with vehicle and damage telemetry."""
    return database.list_dispatches(status=status, priority=priority)


@app.post("/api/dispatches")
def create_dispatch(payload: DispatchCreateRequest) -> dict[str, Any]:
    """Create a repair dispatch for an inspection and log to dispatch_logs."""
    dispatch, err = database.create_dispatch(
        inspection_id=payload.inspection_id,
        assigned_to=payload.assigned_to,
        notes=payload.notes,
    )
    if dispatch is None:
        raise HTTPException(status_code=404, detail=err or "Inspection not found")
    return dispatch


@app.patch("/api/dispatches/{dispatch_id}")
def patch_dispatch(dispatch_id: int, payload: DispatchPatchRequest) -> dict[str, Any]:
    """Update dispatch status, assigned technician, or notes and log to dispatch_logs."""
    updated, err = database.update_dispatch(
        dispatch_id,
        status=payload.status,
        assigned_to=payload.assigned_to,
        notes=payload.notes,
    )
    if updated is None:
        code = 400 if err and "Invalid status" in err else 404
        raise HTTPException(status_code=code, detail=err or "Dispatch not found")
    return updated


@app.get("/api/notifications")
def list_notifications() -> list[dict[str, Any]]:
    """Return latest 50 dispatch log notifications."""
    return database.list_notifications(limit=50)


# ---------------------------------------------------------------------------
# Power BI JSON Web Connector Endpoints
# ---------------------------------------------------------------------------


@app.get("/api/powerbi/batches")
def powerbi_batches() -> list[dict[str, Any]]:
    return database.powerbi_batches()


@app.get("/api/powerbi/inspections")
def powerbi_inspections() -> list[dict[str, Any]]:
    return database.powerbi_inspections()


@app.get("/api/powerbi/detections")
def powerbi_detections() -> list[dict[str, Any]]:
    return database.powerbi_detections()


@app.get("/api/powerbi/dispatches")
def powerbi_dispatches() -> list[dict[str, Any]]:
    return database.powerbi_dispatches()


@app.get("/api/powerbi/summary")
def powerbi_summary() -> dict[str, Any]:
    engine = model_engine.get_engine()
    return database.powerbi_summary(engine.classes)

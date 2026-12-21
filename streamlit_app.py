"""FleetVision AI — Streamlit Dashboard for CarDD Multi-Label CNN Inspection & Repair Dispatch."""

from __future__ import annotations

import base64
import csv
import html
import io
import re
import sys
import uuid
import zipfile
from pathlib import Path
from typing import Any

import altair as alt
import pandas as pd
import streamlit as st
from PIL import Image, ImageOps

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import app.database as database
import app.demo_generator as demo_generator
import app.model_engine as model_engine
import app.reports as reports

# ---------------------------------------------------------------------------
# Page Configuration & Startup Initialization
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="FleetVision AI — Vehicle Damage Inspection & Dispatch",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="expanded",
)

database.ensure_storage_dirs()
try:
    database.init_db()
except Exception as exc:
    _db_info = (
        database.get_db_backend_info()
        if hasattr(database, "get_db_backend_info")
        else {"label": "Database", "target": "configured target"}
    )
    st.error(
        f"Database startup connection failed ({type(exc).__name__}) while connecting to "
        f"`{_db_info['target']}`. Check your `DATABASE_URL` in Streamlit Secrets: "
        "ensure the active Supabase Pooler host (`aws-1-eu-west-1.pooler.supabase.com`) "
        "is used and special characters inside the database password are URL-encoded."
    )
    st.stop()


@st.cache_resource(show_spinner="Loading CarDD multi-label CNN & Grad-CAM engine...")
def get_cached_engine() -> model_engine.DamageModelEngine:
    """Load and cache the deterministic CarDD CNN + Grad-CAM engine once per server process."""
    return model_engine.get_engine()


# ---------------------------------------------------------------------------
# Domain Constants & Verified Evaluation Data
# ---------------------------------------------------------------------------

NAV_VIEWS = [
    "Overview",
    "Batch Upload",
    "Inspections & Grad-CAM",
    "Repair Dispatch",
    "Model Evaluation & Power BI",
]

ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}

FLEET_GROUPS = [
    "Sedan",
    "SUV",
    "Delivery Van",
    "Heavy Truck",
    "Truck",
    "Pickup",
    "Hatchback",
    "General",
]

PRIORITY_ORDER = ["Critical", "High", "Medium", "Low", "No Damage"]

PRIORITY_STYLES: dict[str, dict[str, str]] = {
    "Critical": {
        "bg": "#FEF2F2",
        "border": "#FECACA",
        "text": "#B91C1C",
        "dot": "#DC2626",
    },
    "High": {
        "bg": "#FFF7ED",
        "border": "#FED7AA",
        "text": "#C2410C",
        "dot": "#EA580C",
    },
    "Medium": {
        "bg": "#FFFBEB",
        "border": "#FDE68A",
        "text": "#B45309",
        "dot": "#D97706",
    },
    "Low": {
        "bg": "#EFF6FF",
        "border": "#BFDBFE",
        "text": "#1D4ED8",
        "dot": "#3F72AF",
    },
    "No Damage": {
        "bg": "#F0FDF4",
        "border": "#BBF7D0",
        "text": "#15803D",
        "dot": "#16A34A",
    },
}

STATUS_STYLES: dict[str, dict[str, str]] = {
    "Open": {"bg": "#FEF2F2", "border": "#FECACA", "text": "#B91C1C"},
    "Assigned": {"bg": "#EFF6FF", "border": "#BFDBFE", "text": "#1D4ED8"},
    "In Repair": {"bg": "#FFFBEB", "border": "#FDE68A", "text": "#B45309"},
    "Resolved": {"bg": "#F0FDF4", "border": "#BBF7D0", "text": "#15803D"},
    "Not Dispatched": {"bg": "#F1F5F9", "border": "#CBD5E1", "text": "#475569"},
    "Not Required": {"bg": "#F8FAFC", "border": "#E2E8F0", "text": "#64748B"},
}

CLASS_LABELS: dict[str, str] = {
    "dent": "Dent",
    "scratch": "Scratch",
    "crack": "Crack",
    "glass_shatter": "Glass Shatter",
    "lamp_broken": "Lamp Broken",
    "tire_flat": "Tire Flat",
}

CLASS_CHART_COLORS: dict[str, str] = {
    "dent": "#7C3AED",
    "scratch": "#059669",
    "crack": "#2563EB",
    "glass_shatter": "#EA580C",
    "lamp_broken": "#D97706",
    "tire_flat": "#DC2626",
}

# Verified CustomCarDamageCNN Test Set (774 images: 374 damaged + 400 undamaged)
EVALUATION_CLASS_ROWS: list[dict[str, Any]] = [
    {
        "damage_class": "dent",
        "class_label": "Dent",
        "support": 157,
        "default_threshold": 0.50,
        "default_precision": 0.60,
        "default_recall": 0.46,
        "default_f1": 0.53,
        "tuned_threshold": 0.25,
        "val_f1": 0.660,
        "tuned_precision": 0.51,
        "tuned_recall": 0.88,
        "tuned_f1": 0.64,
    },
    {
        "damage_class": "scratch",
        "class_label": "Scratch",
        "support": 183,
        "default_threshold": 0.50,
        "default_precision": 0.61,
        "default_recall": 0.63,
        "default_f1": 0.62,
        "tuned_threshold": 0.19,
        "val_f1": 0.748,
        "tuned_precision": 0.59,
        "tuned_recall": 0.94,
        "tuned_f1": 0.72,
    },
    {
        "damage_class": "crack",
        "class_label": "Crack",
        "support": 48,
        "default_threshold": 0.50,
        "default_precision": 0.00,
        "default_recall": 0.00,
        "default_f1": 0.00,
        "tuned_threshold": 0.21,
        "val_f1": 0.397,
        "tuned_precision": 0.21,
        "tuned_recall": 0.54,
        "tuned_f1": 0.30,
    },
    {
        "damage_class": "glass_shatter",
        "class_label": "Glass Shatter",
        "support": 71,
        "default_threshold": 0.50,
        "default_precision": 0.69,
        "default_recall": 0.90,
        "default_f1": 0.78,
        "tuned_threshold": 0.73,
        "val_f1": 0.840,
        "tuned_precision": 0.79,
        "tuned_recall": 0.76,
        "tuned_f1": 0.78,
    },
    {
        "damage_class": "lamp_broken",
        "class_label": "Lamp Broken",
        "support": 65,
        "default_threshold": 0.50,
        "default_precision": 0.59,
        "default_recall": 0.35,
        "default_f1": 0.44,
        "tuned_threshold": 0.33,
        "val_f1": 0.642,
        "tuned_precision": 0.52,
        "tuned_recall": 0.63,
        "tuned_f1": 0.57,
    },
    {
        "damage_class": "tire_flat",
        "class_label": "Tire Flat",
        "support": 31,
        "default_threshold": 0.50,
        "default_precision": 0.92,
        "default_recall": 0.77,
        "default_f1": 0.84,
        "tuned_threshold": 0.41,
        "val_f1": 0.821,
        "tuned_precision": 0.89,
        "tuned_recall": 0.81,
        "tuned_f1": 0.85,
    },
]

EVALUATION_AGGREGATE_ROWS: list[dict[str, Any]] = [
    {
        "metric": "Micro Average",
        "support": 555,
        "default_precision": 0.64,
        "default_recall": 0.54,
        "default_f1": 0.59,
        "tuned_precision": 0.53,
        "tuned_recall": 0.82,
        "tuned_f1": 0.64,
    },
    {
        "metric": "Macro Average",
        "support": 555,
        "default_precision": 0.57,
        "default_recall": 0.52,
        "default_f1": 0.54,
        "tuned_precision": 0.58,
        "tuned_recall": 0.76,
        "tuned_f1": 0.64,
    },
    {
        "metric": "Weighted Average",
        "support": 555,
        "default_precision": 0.58,
        "default_recall": 0.54,
        "default_f1": 0.55,
        "tuned_precision": 0.57,
        "tuned_recall": 0.82,
        "tuned_f1": 0.66,
    },
]


# ---------------------------------------------------------------------------
# Smooth Matte Editorial CSS
# ---------------------------------------------------------------------------


def inject_editorial_css() -> None:
    """Apply clean Smooth Matte Editorial light styling without glassmorphism."""
    st.markdown(
        """
        <style>
        .stApp {
            background-color: #F9F7F7;
            color: #0F172A;
        }
        [data-testid="stSidebar"] {
            background-color: #FFFFFF;
            border-right: 1px solid #E2E8F0;
        }
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
            max-width: 1380px;
        }
        .tabular-nums {
            font-variant-numeric: tabular-nums;
        }
        .editorial-header {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 1.15rem 1.4rem;
            margin-bottom: 1.1rem;
        }
        .editorial-eyebrow {
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #3F72AF;
            margin: 0 0 0.2rem 0;
        }
        .editorial-title {
            font-size: 1.48rem;
            font-weight: 700;
            color: #0F172A;
            margin: 0;
            line-height: 1.25;
        }
        .editorial-subtitle {
            font-size: 0.9rem;
            color: #475569;
            margin: 0.3rem 0 0 0;
            line-height: 1.45;
        }
        .kpi-card {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 1rem 1.1rem;
            height: 100%;
        }
        .kpi-label {
            font-size: 0.75rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: #64748B;
            margin: 0;
        }
        .kpi-value {
            font-size: 1.72rem;
            font-weight: 700;
            color: #0F172A;
            font-variant-numeric: tabular-nums;
            margin: 0.35rem 0 0.2rem 0;
            line-height: 1.15;
        }
        .kpi-sub {
            font-size: 0.78rem;
            color: #64748B;
            margin: 0;
            font-variant-numeric: tabular-nums;
        }
        .matte-card,
        [data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0 !important;
            border-radius: 12px !important;
        }
        .matte-card {
            padding: 1.15rem 1.25rem;
            margin-bottom: 1rem;
        }
        .section-title {
            font-size: 1.02rem;
            font-weight: 700;
            color: #0F172A;
            margin: 0 0 0.2rem 0;
        }
        .section-caption {
            font-size: 0.82rem;
            color: #64748B;
            margin: 0 0 0.85rem 0;
        }
        .badge-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            padding: 0.18rem 0.62rem;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 600;
            border: 1px solid transparent;
            white-space: nowrap;
            font-variant-numeric: tabular-nums;
        }
        .badge-dot {
            width: 7px;
            height: 7px;
            border-radius: 50%;
            display: inline-block;
        }
        .prob-row {
            margin-bottom: 0.75rem;
        }
        .prob-meta {
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-size: 0.84rem;
            margin-bottom: 0.28rem;
        }
        .prob-track {
            position: relative;
            width: 100%;
            height: 11px;
            background-color: #E2E8F0;
            border-radius: 999px;
            overflow: visible;
        }
        .prob-fill {
            height: 100%;
            border-radius: 999px;
        }
        .prob-thresh {
            position: absolute;
            top: -3px;
            bottom: -3px;
            width: 2.5px;
            background-color: #0F172A;
            border-radius: 2px;
        }
        .sidebar-brand {
            background-color: #F9F7F7;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 0.85rem 0.95rem;
            margin-bottom: 0.9rem;
        }
        .sidebar-stat {
            background-color: #F9F7F7;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 0.75rem 0.9rem;
            margin-top: 0.75rem;
            font-size: 0.8rem;
            color: #334155;
            font-variant-numeric: tabular-nums;
        }
        .notif-item {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 0.75rem 0.95rem;
            margin-bottom: 0.55rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Formatting & Storage Helpers
# ---------------------------------------------------------------------------


def esc(val: Any) -> str:
    """Escape text safely before embedding in HTML snippets."""
    return html.escape(str(val if val is not None else ""))


def format_damage_class(cls: str) -> str:
    """Format snake_case damage class to clean display label."""
    if cls in CLASS_LABELS:
        return CLASS_LABELS[cls]
    return cls.replace("_", " ").title()


def format_timestamp(iso_ts: str) -> str:
    """Format ISO-8601 UTC timestamp cleanly for tables and cards."""
    if not iso_ts:
        return "—"
    return str(iso_ts).replace("T", " ").replace("Z", " UTC")


def render_priority_badge(priority: str) -> str:
    """Return HTML badge pill for a priority tier."""
    st_map = PRIORITY_STYLES.get(
        priority,
        {"bg": "#F1F5F9", "border": "#CBD5E1", "text": "#334155", "dot": "#64748B"},
    )
    return (
        f'<span class="badge-pill" style="background:{st_map["bg"]};'
        f'border-color:{st_map["border"]};color:{st_map["text"]};">'
        f'<span class="badge-dot" style="background:{st_map["dot"]};"></span>'
        f'{esc(priority)}</span>'
    )


def render_status_badge(status: str) -> str:
    """Return HTML badge pill for a dispatch or repair status."""
    st_map = STATUS_STYLES.get(
        status,
        {"bg": "#F1F5F9", "border": "#CBD5E1", "text": "#334155"},
    )
    return (
        f'<span class="badge-pill" style="background:{st_map["bg"]};'
        f'border-color:{st_map["border"]};color:{st_map["text"]};">'
        f'{esc(status)}</span>'
    )


def render_page_header(eyebrow: str, title: str, subtitle: str) -> None:
    """Render uniform Smooth Matte Editorial page header."""
    st.markdown(
        f"""
        <div class="editorial-header">
            <p class="editorial-eyebrow">{esc(eyebrow)}</p>
            <h1 class="editorial-title">{esc(title)}</h1>
            <p class="editorial-subtitle">{esc(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, subtitle: str, accent: str = "#0F172A") -> None:
    """Render a single Smooth Matte Editorial KPI card."""
    st.markdown(
        f"""
        <div class="kpi-card">
            <p class="kpi-label">{esc(label)}</p>
            <p class="kpi-value" style="color:{accent};">{esc(value)}</p>
            <p class="kpi-sub">{esc(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def resolve_storage_path(url_path: str) -> Path | None:
    """Resolve a /storage/... URL inside database.STORAGE_DIR if present on disk."""
    clean = str(url_path or "").lstrip("/")
    if not clean.startswith("storage/"):
        return None
    rel = clean[len("storage/") :]
    candidate = (database.STORAGE_DIR / rel).resolve()
    try:
        candidate.relative_to(database.STORAGE_DIR.resolve())
    except ValueError:
        return None
    return candidate if candidate.exists() and candidate.is_file() else None


def get_db_backend_info_safe() -> dict[str, str]:
    """Return active storage backend metadata safely without exposing credentials."""
    getter = getattr(database, "get_db_backend_info", None)
    if callable(getter):
        try:
            info = getter()
            if isinstance(info, dict):
                return {
                    "backend": str(info.get("backend", "sqlite")),
                    "label": str(info.get("label", "Local SQLite")),
                    "target": str(info.get("target", "")),
                }
        except Exception:
            pass
    return {
        "backend": "sqlite",
        "label": "Local SQLite",
        "target": str(getattr(database, "DB_PATH", "")),
    }


def _sanitize_stem(name: str) -> str:
    stem = Path(name).stem or "vehicle"
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_")
    return (cleaned or "vehicle")[:48]


def suggest_plate_from_filename(filename: str, index: int) -> str:
    """Suggest a vehicle plate token from a filename or fallback to VEH-XXX."""
    stem = Path(filename).stem.strip().upper()
    match = re.search(r"[A-Z]{2,4}[-_ ]?\d{2,4}", stem)
    if match:
        return match.group(0).replace("_", "-").replace(" ", "-")
    cleaned = re.sub(r"[^A-Za-z0-9-]+", "-", stem).strip("-")
    if 3 <= len(cleaned) <= 16:
        return cleaned
    return f"VEH-{index:03d}"


def suggest_fleet_group(filename: str) -> str:
    """Infer a sensible default fleet group from the filename."""
    lower = filename.lower()
    if "van" in lower:
        return "Delivery Van"
    if "truck" in lower or "trk" in lower:
        return "Heavy Truck"
    if "suv" in lower:
        return "SUV"
    if "pickup" in lower:
        return "Pickup"
    if "hatch" in lower:
        return "Hatchback"
    if "sedan" in lower or "sed" in lower or "veh" in lower:
        return "Sedan"
    return "General"


def _unpack_uploaded_files(uploaded_files: list[Any]) -> tuple[list[dict[str, Any]], list[str]]:
    """Extract valid RGB images from direct image uploads and .zip archives."""
    items: list[dict[str, Any]] = []
    warnings: list[str] = []
    raw_entries: list[tuple[str, bytes]] = []

    for uf in uploaded_files:
        raw_name = Path(uf.name or "upload.jpg").name
        ext = Path(raw_name).suffix.lower()
        payload = uf.getvalue()
        if not payload:
            continue
        if ext == ".zip":
            try:
                with zipfile.ZipFile(io.BytesIO(payload)) as zf:
                    for info in zf.infolist():
                        if info.is_dir():
                            continue
                        member = Path(info.filename).name
                        if not member or member.startswith(".") or "__MACOSX" in info.filename:
                            continue
                        if Path(member).suffix.lower() in ALLOWED_IMAGE_EXTS:
                            raw_entries.append((member, zf.read(info.filename)))
            except zipfile.BadZipFile as exc:
                warnings.append(f"Skipped invalid ZIP '{raw_name}': {exc}")
        elif ext in ALLOWED_IMAGE_EXTS:
            raw_entries.append((raw_name, payload))
        else:
            warnings.append(f"Unsupported file skipped: '{raw_name}'")

    for idx, (fname, img_bytes) in enumerate(raw_entries, start=1):
        try:
            with Image.open(io.BytesIO(img_bytes)) as opened:
                rgb_img = ImageOps.exif_transpose(opened).convert("RGB")
            buf = io.BytesIO()
            rgb_img.save(buf, format="PNG")
            clean_bytes = buf.getvalue()
        except Exception as exc:
            warnings.append(f"Could not decode image '{fname}': {exc}")
            continue

        items.append(
            {
                "row_id": idx,
                "filename": fname,
                "vehicle_plate": suggest_plate_from_filename(fname, idx),
                "fleet_group": suggest_fleet_group(fname),
                "mileage_km": 42000 + (idx * 3750),
                "png_bytes": clean_bytes,
            }
        )

    return items, warnings


def run_batch_pipeline(
    *,
    engine: model_engine.DamageModelEngine,
    batch_name: str,
    depot: str,
    inspector: str,
    records: list[dict[str, Any]],
    progress_bar: Any | None = None,
    status_slot: Any | None = None,
) -> dict[str, Any]:
    """Save originals, run deterministic CNN + Grad-CAM, and persist batch/inspections/dispatches."""
    database.ensure_storage_dirs()
    analyzed_items: list[dict[str, Any]] = []
    total = len(records)

    for idx, rec in enumerate(records, start=1):
        fname = str(rec["filename"])
        if status_slot is not None:
            status_slot.caption(
                f"Analyzing {idx}/{total}: `{fname}` ({rec['vehicle_plate']}) via CarDD CNN + Grad-CAM..."
            )
        if progress_bar is not None:
            progress_bar.progress(int(((idx - 1) / max(total, 1)) * 90))

        uid = uuid.uuid4().hex[:12]
        safe_stem = _sanitize_stem(fname)
        orig_filename = f"{uid}_{safe_stem}.png"
        heatmap_filename = f"{uid}_{safe_stem}_gradcam.png"

        rgb_img = rec["image"]
        orig_path = database.UPLOADS_DIR / orig_filename
        rgb_img.save(orig_path, format="PNG")

        inference = engine.analyze_image(rgb_img, heatmap_filename=heatmap_filename)
        analyzed_items.append(
            {
                "filename": fname,
                "vehicle_plate": str(rec["vehicle_plate"]).strip() or f"VEH-{idx:03d}",
                "fleet_group": str(rec["fleet_group"]).strip() or "General",
                "mileage_km": max(0, int(rec.get("mileage_km") or 0)),
                "original_url": f"/storage/uploads/{orig_filename}",
                "heatmap_url": inference["heatmap_url"],
                "inference": inference,
            }
        )

    db_info = get_db_backend_info_safe()
    if status_slot is not None:
        status_slot.caption(f"Saving inspections, detections, and auto-flagged repair dispatches to {db_info['label']}...")
    if progress_bar is not None:
        progress_bar.progress(95)

    dispatches_created = 0
    with database.get_connection() as conn:
        batch_id = database.create_batch(
            conn,
            batch_name=batch_name,
            depot=depot,
            inspector=inspector,
        )
        for item in analyzed_items:
            _, disp_id = database.insert_inspection_with_detections(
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
            if disp_id is not None:
                dispatches_created += 1

    if progress_bar is not None:
        progress_bar.progress(100)
    if status_slot is not None:
        status_slot.empty()

    return {
        "batch": database.get_batch_by_id(batch_id),
        "inspections": database.list_inspections(batch_id=batch_id),
        "dispatches_created": dispatches_created,
    }


def load_sample_batch_records() -> tuple[list[dict[str, Any]], str]:
    """Load 8 vehicles from test_car_images/*.jpg or fall back to demo_generator."""
    sample_dir = ROOT_DIR / "test_car_images"
    if sample_dir.exists() and sample_dir.is_dir():
        img_paths = sorted(
            p
            for p in sample_dir.iterdir()
            if p.is_file() and p.suffix.lower() in ALLOWED_IMAGE_EXTS
        )
        if img_paths:
            records: list[dict[str, Any]] = []
            for idx, img_path in enumerate(img_paths, start=1):
                with Image.open(img_path) as opened:
                    rgb_img = ImageOps.exif_transpose(opened).convert("RGB")
                records.append(
                    {
                        "filename": img_path.name,
                        "vehicle_plate": suggest_plate_from_filename(img_path.name, idx),
                        "fleet_group": suggest_fleet_group(img_path.name),
                        "mileage_km": 38500 + (idx * 6400),
                        "image": rgb_img,
                    }
                )
            return records, f"test_car_images ({len(records)} vehicles)"

    fallback = demo_generator.generate_sample_vehicles()
    return fallback, f"demo_generator ({len(fallback)} synthetic vehicles)"


def _file_to_data_uri(disk_path: Path | None) -> str:
    """Encode an image on disk as a base64 PNG data URI for self-contained HTML export."""
    if disk_path is None or not disk_path.exists():
        return ""
    raw = disk_path.read_bytes()
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:image/png;base64,{b64}"


def build_work_order_html(dispatch: dict[str, Any], detail: dict[str, Any] | None) -> str:
    """Generate a standalone printable HTML repair work order with embedded Grad-CAM & checklist."""
    gradcam_uri = _file_to_data_uri(resolve_storage_path(dispatch.get("heatmap_url", "")))
    original_uri = _file_to_data_uri(resolve_storage_path(dispatch.get("original_url", "")))
    priority = str(dispatch.get("priority_tier", "High"))
    p_style = PRIORITY_STYLES.get(priority, PRIORITY_STYLES["High"])

    detected_rows_html = ""
    if detail and detail.get("detections"):
        confirmed = [d for d in detail["detections"] if d.get("detected")]
        if confirmed:
            rows = []
            for d in confirmed:
                cls_label = format_damage_class(str(d["damage_class"]))
                prob_pct = f"{float(d['probability']) * 100:.1f}%"
                thr_pct = f"{float(d['threshold']) * 100:.0f}%"
                bbox = (
                    f"({d['bbox_x']:.2f}, {d['bbox_y']:.2f}, "
                    f"{d['bbox_w']:.2f}, {d['bbox_h']:.2f})"
                )
                area = f"{float(d['area_pct']):.1f}%"
                rows.append(
                    f"<tr>"
                    f"<td><strong>{esc(cls_label)}</strong></td>"
                    f"<td class='num'>{prob_pct}</td>"
                    f"<td class='num'>{thr_pct}</td>"
                    f"<td class='num'>{bbox}</td>"
                    f"<td class='num'>{area}</td>"
                    f"</tr>"
                )
            detected_rows_html = "".join(rows)
        else:
            detected_rows_html = (
                "<tr><td colspan='5'>Manual inspection dispatch (no class above threshold)</td></tr>"
            )
    else:
        detected_csv = dispatch.get("detected_damages_csv") or dispatch.get("primary_damage") or "—"
        detected_rows_html = f"<tr><td colspan='5'>{esc(detected_csv)}</td></tr>"

    checklist_items = [
        "Verify vehicle VIN / plate and isolate vehicle in service bay",
        "Inspect Grad-CAM localized damage zone(s) and confirm structural integrity",
        "Photograph pre-repair condition and log required replacement parts",
        "Complete repair / calibration and perform post-repair road & safety test",
        "Update dispatch status to Resolved in FleetVision AI before release",
    ]
    if detail and detail.get("detections"):
        for d in detail["detections"]:
            if d.get("detected"):
                cls_name = format_damage_class(str(d["damage_class"]))
                checklist_items.insert(
                    2,
                    f"Service finding: {cls_name} (confidence {float(d['probability']) * 100:.1f}%, area {float(d['area_pct']):.1f}%)",
                )

    checklist_html = "".join(
        f"<li><label><input type='checkbox' /> <span>{esc(item)}</span></label></li>"
        for item in checklist_items
    )

    orig_block = (
        f"<img src='{original_uri}' alt='Original Vehicle Photo' />"
        if original_uri
        else "<div class='img-missing'>Original photo unavailable on disk</div>"
    )
    grad_block = (
        f"<img src='{gradcam_uri}' alt='Grad-CAM Attention Localization' />"
        if gradcam_uri
        else "<div class='img-missing'>Grad-CAM overlay unavailable on disk</div>"
    )

    notes_text = (
        dispatch.get("notes")
        or "Inspect highlighted Grad-CAM damage region(s) and verify roadworthiness before releasing vehicle."
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Repair Work Order WO-{esc(dispatch['dispatch_id'])} - {esc(dispatch['vehicle_plate'])}</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: #F9F7F7;
    color: #0F172A;
    margin: 0;
    padding: 24px;
    line-height: 1.45;
  }}
  .sheet {{
    max-width: 900px;
    margin: 0 auto;
    background: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 12px;
    padding: 28px 32px;
  }}
  .toolbar {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 16px;
  }}
  .print-btn {{
    background: #3F72AF;
    color: #FFFFFF;
    border: none;
    border-radius: 8px;
    padding: 9px 16px;
    font-weight: 600;
    cursor: pointer;
    font-size: 13px;
  }}
  .header {{
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    border-bottom: 2px solid #0F172A;
    padding-bottom: 14px;
    gap: 16px;
  }}
  .eyebrow {{
    color: #3F72AF;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    margin: 0 0 4px 0;
  }}
  h1 {{ margin: 0; font-size: 22px; }}
  .sub {{ margin: 4px 0 0 0; font-size: 12px; color: #64748B; }}
  .badge {{
    display: inline-block;
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 700;
    border: 1px solid {p_style['border']};
    background: {p_style['bg']};
    color: {p_style['text']};
  }}
  .grid {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 12px;
    background: #F9F7F7;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 14px;
    margin: 18px 0;
  }}
  .meta-label {{
    font-size: 10px;
    font-weight: 700;
    text-transform: uppercase;
    color: #64748B;
    margin: 0;
  }}
  .meta-val {{
    font-size: 14px;
    font-weight: 700;
    margin: 3px 0 0 0;
    font-variant-numeric: tabular-nums;
  }}
  .images {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 14px;
    margin: 18px 0;
  }}
  figure {{
    margin: 0;
    border: 1px solid #CBD5E1;
    border-radius: 10px;
    overflow: hidden;
    background: #0F172A;
  }}
  figcaption {{
    background: #F1F5F9;
    color: #334155;
    padding: 7px 12px;
    font-size: 12px;
    font-weight: 600;
    border-bottom: 1px solid #CBD5E1;
  }}
  figure img {{
    display: block;
    width: 100%;
    max-height: 280px;
    object-fit: contain;
    background: #0F172A;
  }}
  .img-missing {{
    padding: 40px 16px;
    text-align: center;
    color: #CBD5E1;
    font-size: 12px;
  }}
  h2 {{
    font-size: 13px;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: #334155;
    margin: 18px 0 8px 0;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 12.5px;
  }}
  th, td {{
    border: 1px solid #E2E8F0;
    padding: 7px 10px;
    text-align: left;
  }}
  th {{ background: #F8FAFC; color: #475569; font-weight: 700; }}
  td.num {{ font-variant-numeric: tabular-nums; }}
  .checklist {{
    list-style: none;
    padding: 0;
    margin: 0;
  }}
  .checklist li {{
    padding: 6px 0;
    border-bottom: 1px dashed #E2E8F0;
    font-size: 13px;
  }}
  .notes-box {{
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    padding: 12px;
    background: #F9F7F7;
    font-size: 13px;
  }}
  .signatures {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 28px;
    margin-top: 28px;
    padding-top: 16px;
    border-top: 1px solid #CBD5E1;
    font-size: 12px;
    color: #475569;
  }}
  .sig-line {{
    height: 30px;
    border-bottom: 1px dashed #94A3B8;
    margin-bottom: 6px;
  }}
  @media print {{
    body {{ background: #FFFFFF; padding: 0; }}
    .toolbar {{ display: none; }}
    .sheet {{ border: none; border-radius: 0; padding: 0; }}
  }}
</style>
</head>
<body>
  <div class="sheet">
    <div class="toolbar">
      <span style="font-size:12px;color:#64748B;">Standalone Repair Work Order · Print or Save as PDF</span>
      <button class="print-btn" onclick="window.print()">Print Work Order</button>
    </div>

    <div class="header">
      <div>
        <p class="eyebrow">FleetVision AI · Maintenance Authorization</p>
        <h1>Repair Work Order #{esc(dispatch['dispatch_id'])}</h1>
        <p class="sub">Issued {esc(format_timestamp(dispatch.get('created_at', '')))} · Updated {esc(format_timestamp(dispatch.get('updated_at', '')))}</p>
      </div>
      <div style="text-align:right;">
        <div class="badge">{esc(priority)} Priority</div>
        <div style="margin-top:6px;font-size:12px;font-weight:700;color:#334155;">Status: {esc(dispatch.get('status', 'Open'))}</div>
      </div>
    </div>

    <div class="grid">
      <div><p class="meta-label">Vehicle Plate</p><p class="meta-val">{esc(dispatch['vehicle_plate'])}</p></div>
      <div><p class="meta-label">Fleet Group</p><p class="meta-val">{esc(dispatch['fleet_group'])}</p></div>
      <div><p class="meta-label">Mileage</p><p class="meta-val">{int(dispatch.get('mileage_km', 0)):,} km</p></div>
      <div><p class="meta-label">Severity Score</p><p class="meta-val" style="color:#B91C1C;">{float(dispatch.get('severity_score', 0.0)):.1f} / 100</p></div>
      <div><p class="meta-label">Depot</p><p class="meta-val">{esc(dispatch.get('depot', 'Main Depot'))}</p></div>
      <div><p class="meta-label">Batch</p><p class="meta-val">{esc(dispatch.get('batch_name', ''))}</p></div>
      <div style="grid-column: span 2;"><p class="meta-label">Assigned Technician</p><p class="meta-val">{esc(dispatch.get('assigned_to') or 'Unassigned — Assign at Service Bay')}</p></div>
    </div>

    <h2>Visual Inspection &amp; Grad-CAM Localization</h2>
    <div class="images">
      <figure>
        <figcaption>Original Vehicle Inspection Photo</figcaption>
        {orig_block}
      </figure>
      <figure>
        <figcaption>Grad-CAM Attention Localization (CNN layer activation_4)</figcaption>
        {grad_block}
      </figure>
    </div>

    <h2>Confirmed CNN Damage Detections</h2>
    <table>
      <thead>
        <tr>
          <th>Damage Class</th>
          <th>Confidence</th>
          <th>Threshold</th>
          <th>BBox (x, y, w, h)</th>
          <th>Area %</th>
        </tr>
      </thead>
      <tbody>
        {detected_rows_html}
      </tbody>
    </table>

    <h2>Technician Service Checklist</h2>
    <ul class="checklist">
      {checklist_html}
    </ul>

    <h2>Work Order Notes</h2>
    <div class="notes-box">{esc(notes_text)}</div>

    <div class="signatures">
      <div><div class="sig-line"></div>Fleet Coordinator Signature &amp; Date</div>
      <div><div class="sig-line"></div>Lead Technician Sign-Off &amp; Completion Date</div>
    </div>
  </div>
</body>
</html>"""


def build_model_eval_csv_bytes() -> bytes:
    """Read powerbi/model_evaluation_metrics.csv if present, or build verified CSV bytes."""
    csv_path = ROOT_DIR / "powerbi" / "model_evaluation_metrics.csv"
    if csv_path.exists() and csv_path.is_file():
        return csv_path.read_bytes()

    buf = io.StringIO()
    fieldnames = [
        "damage_class",
        "class_label",
        "support",
        "default_threshold",
        "default_precision",
        "default_recall",
        "default_f1",
        "tuned_threshold",
        "val_f1",
        "tuned_precision",
        "tuned_recall",
        "tuned_f1",
    ]
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for row in EVALUATION_CLASS_ROWS:
        writer.writerow(row)
    return buf.getvalue().encode("utf-8-sig")


# ---------------------------------------------------------------------------
# View 1: Overview
# ---------------------------------------------------------------------------


def render_overview_view(engine: model_engine.DamageModelEngine) -> None:
    """Render 6 KPI cards, 2 Altair charts, and Recent Batches table with delete control."""
    db_info = get_db_backend_info_safe()
    render_page_header(
        "Fleet Intelligence Overview",
        "Fleet Damage Analytics & Operational Triage",
        f"Deterministic CarDD multi-label CNN inspection metrics, Grad-CAM severity prioritization, and live {db_info['label']} telemetry.",
    )

    summary = database.powerbi_summary(engine.classes)
    batches = database.list_batches()

    if summary["total_vehicles"] == 0:
        st.markdown(
            """
            <div class="matte-card">
                <p class="section-title">No Vehicle Inspections Recorded Yet</p>
                <p class="section-caption" style="margin-bottom:0.4rem;">
                    Upload fleet vehicle photos or a ZIP batch, or run the 8-vehicle sample verification batch
                    to generate real CNN predictions, Grad-CAM heatmaps, safety severity scores, and repair dispatches.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        col_a, col_b, _ = st.columns([1.2, 1.4, 2.4])
        with col_a:
            if st.button("Upload Vehicle Batch", type="primary", width="stretch"):
                st.session_state["nav_target"] = "Batch Upload"
                st.rerun()
        with col_b:
            if st.button("Run 8-Vehicle Sample Batch", width="stretch"):
                records, source_label = load_sample_batch_records()
                pbar = st.progress(0)
                status = st.empty()
                result = run_batch_pipeline(
                    engine=engine,
                    batch_name="Sample Fleet Verification Batch",
                    depot="Main Depot",
                    inspector="System Verification",
                    records=records,
                    progress_bar=pbar,
                    status_slot=status,
                )
                st.success(
                    f"Analyzed {len(result['inspections'])} vehicles from {source_label}; "
                    f"auto-created {result['dispatches_created']} repair dispatches."
                )
                st.rerun()
        return

    # 6 KPI Cards
    flagged_total = int(summary["critical_count"]) + int(summary["high_count"])
    k1, k2, k3, k4, k5, k6 = st.columns(6)
    with k1:
        render_kpi_card(
            "Total Vehicles",
            f"{summary['total_vehicles']:,}",
            f"{summary['total_batches']} inspection batch(es)",
        )
    with k2:
        render_kpi_card(
            "Damaged Vehicles",
            f"{summary['damaged_vehicles']:,}",
            "1+ class above threshold",
            accent="#EA580C" if summary["damaged_vehicles"] > 0 else "#16A34A",
        )
    with k3:
        render_kpi_card(
            "Damage Rate",
            f"{summary['damage_rate_pct']:.1f}%",
            f"{summary['healthy_vehicles']:,} healthy cleared",
            accent="#3F72AF",
        )
    with k4:
        render_kpi_card(
            "Crit / High Flagged",
            f"{flagged_total:,}",
            f"{summary['critical_count']} Critical · {summary['high_count']} High",
            accent="#DC2626" if flagged_total > 0 else "#16A34A",
        )
    with k5:
        render_kpi_card(
            "Open Dispatches",
            f"{summary['open_dispatches']:,}",
            "Active maintenance queue",
            accent="#D97706" if summary["open_dispatches"] > 0 else "#16A34A",
        )
    with k6:
        render_kpi_card(
            "Avg Severity",
            f"{summary['avg_severity']:.1f}",
            "0–100 weighted index",
        )

    st.markdown("<div style='height:0.9rem;'></div>", unsafe_allow_html=True)

    # 2 Altair Charts
    c_left, c_right = st.columns(2)

    with c_left:
        with st.container(border=True):
            st.markdown(
                """
                <p class="section-title">Confirmed Damage Class Distribution</p>
                <p class="section-caption">Detections exceeding validation-tuned per-class thresholds across all 6 CarDD classes</p>
                """,
                unsafe_allow_html=True,
            )
            dist_rows = [
                {
                    "Damage Class": format_damage_class(item["damage_class"]),
                    "Raw Class": item["damage_class"],
                    "Count": int(item["count"]),
                    "Avg Probability": round(float(item["avg_probability"]) * 100.0, 1),
                    "Color": CLASS_CHART_COLORS.get(item["damage_class"], "#3F72AF"),
                }
                for item in summary["damage_distribution"]
            ]
            dist_df = pd.DataFrame(dist_rows)

            bars = (
                alt.Chart(dist_df)
                .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4, size=24)
                .encode(
                    y=alt.Y(
                        "Damage Class:N",
                        sort=alt.SortField(field="Count", order="descending"),
                        title=None,
                    ),
                    x=alt.X(
                        "Count:Q",
                        title="Confirmed Vehicles",
                        axis=alt.Axis(tickMinStep=1, format="d"),
                    ),
                    color=alt.Color("Color:N", scale=None, legend=None),
                    tooltip=[
                        alt.Tooltip("Damage Class:N", title="Class"),
                        alt.Tooltip("Count:Q", title="Confirmed Count"),
                        alt.Tooltip("Avg Probability:Q", title="Mean Prob (%)", format=".1f"),
                    ],
                )
            )
            labels = bars.mark_text(align="left", baseline="middle", dx=6, color="#0F172A").encode(
                text=alt.Text("Count:Q", format="d"),
                color=alt.value("#0F172A"),
            )
            chart_cls = (
                (bars + labels)
                .properties(height=255, background="#FFFFFF")
                .configure_view(strokeWidth=0)
                .configure_axis(
                    labelColor="#334155",
                    titleColor="#64748B",
                    gridColor="#F1F5F9",
                    domainColor="#E2E8F0",
                )
            )
            st.altair_chart(chart_cls, width="stretch", theme=None)

    with c_right:
        with st.container(border=True):
            st.markdown(
                """
                <p class="section-title">Priority Tier Breakdown</p>
                <p class="section-caption">Fleet triage distribution from safety-weighted severity &amp; critical class rules</p>
                """,
                unsafe_allow_html=True,
            )
            tier_rows = [
                {"Priority Tier": "Critical", "Vehicles": int(summary["critical_count"]), "Color": "#DC2626"},
                {"Priority Tier": "High", "Vehicles": int(summary["high_count"]), "Color": "#EA580C"},
                {"Priority Tier": "Medium", "Vehicles": int(summary["medium_count"]), "Color": "#D97706"},
                {"Priority Tier": "Low", "Vehicles": int(summary["low_count"]), "Color": "#3F72AF"},
                {"Priority Tier": "No Damage", "Vehicles": int(summary["healthy_vehicles"]), "Color": "#16A34A"},
            ]
            tier_df = pd.DataFrame(tier_rows)

            tier_bars = (
                alt.Chart(tier_df)
                .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4, size=38)
                .encode(
                    x=alt.X("Priority Tier:N", sort=PRIORITY_ORDER, title=None, axis=alt.Axis(labelAngle=0)),
                    y=alt.Y("Vehicles:Q", title="Vehicles", axis=alt.Axis(tickMinStep=1, format="d")),
                    color=alt.Color("Color:N", scale=None, legend=None),
                    tooltip=[
                        alt.Tooltip("Priority Tier:N", title="Tier"),
                        alt.Tooltip("Vehicles:Q", title="Vehicle Count"),
                    ],
                )
            )
            tier_labels = tier_bars.mark_text(dy=-8, color="#0F172A", fontWeight="bold").encode(
                text=alt.Text("Vehicles:Q", format="d"),
                color=alt.value("#0F172A"),
            )
            chart_tier = (
                (tier_bars + tier_labels)
                .properties(height=255, background="#FFFFFF")
                .configure_view(strokeWidth=0)
                .configure_axis(
                    labelColor="#334155",
                    titleColor="#64748B",
                    gridColor="#F1F5F9",
                    domainColor="#E2E8F0",
                )
            )
            st.altair_chart(chart_tier, width="stretch", theme=None)

    # Recent Batches Table with per-batch Delete button
    with st.container(border=True):
        st.markdown(
            """
            <p class="section-title">Recent Inspection Batches</p>
            <p class="section-caption">Inspect batch telemetry or delete a batch (cascades inspections, detections, dispatches, and stored images)</p>
            """,
            unsafe_allow_html=True,
        )

        h_cols = st.columns([0.5, 1.75, 1.05, 1.15, 0.7, 0.78, 0.88, 0.8, 1.45, 2.15])
        headers = ["ID", "Batch Name", "Depot", "Inspector", "Vehicles", "Damaged", "Crit/High", "Avg Sev", "Created", "Actions"]
        for col, label in zip(h_cols, headers):
            col.markdown(
                f"<span style='font-size:0.72rem;font-weight:700;color:#64748B;text-transform:uppercase;white-space:nowrap;'>{label}</span>",
                unsafe_allow_html=True,
            )

        for idx_b, b in enumerate(batches):
            if idx_b > 0:
                st.divider()
            bid = int(b["batch_id"])
            confirm_key = f"confirm_delete_batch_{bid}"
            cols = st.columns([0.5, 1.75, 1.05, 1.15, 0.7, 0.78, 0.88, 0.8, 1.45, 2.15])
            cols[0].markdown(f"<span class='tabular-nums'>#{bid}</span>", unsafe_allow_html=True)
            cols[1].markdown(f"**{esc(b['batch_name'])}**")
            cols[2].write(b["depot"])
            cols[3].write(b["inspector"])
            cols[4].markdown(f"<span class='tabular-nums'>{b['total_vehicles']}</span>", unsafe_allow_html=True)
            cols[5].markdown(f"<span class='tabular-nums'>{b['damaged_count']}</span>", unsafe_allow_html=True)
            cols[6].markdown(
                f"<span class='tabular-nums'>{b['critical_count']} / {b['high_count']}</span>",
                unsafe_allow_html=True,
            )
            cols[7].markdown(f"<span class='tabular-nums'>{b['avg_severity']:.1f}</span>", unsafe_allow_html=True)
            cols[8].markdown(
                f"<span style='font-size:0.8rem;color:#475569;' class='tabular-nums'>{esc(format_timestamp(b['created_at']))}</span>",
                unsafe_allow_html=True,
            )
            with cols[9]:
                act_a, act_b = st.columns(2)
                with act_a:
                    if st.button("View", key=f"overview_view_{bid}", width="stretch"):
                        st.session_state["inspections_batch_filter"] = bid
                        st.session_state["nav_target"] = "Inspections & Grad-CAM"
                        st.rerun()
                with act_b:
                    if st.session_state.get(confirm_key):
                        if st.button("Confirm", key=f"overview_del_confirm_{bid}", type="primary", width="stretch"):
                            res = database.delete_batch(bid)
                            st.session_state.pop(confirm_key, None)
                            if res:
                                st.toast(f"Deleted batch #{bid} ({res['deleted_files']} stored files removed).")
                            st.rerun()
                    else:
                        if st.button("Delete", key=f"overview_del_{bid}", width="stretch"):
                            st.session_state[confirm_key] = True
                            st.rerun()
            if st.session_state.get(confirm_key):
                if st.button(f"Cancel delete for batch #{bid}", key=f"overview_del_cancel_{bid}"):
                    st.session_state.pop(confirm_key, None)
                    st.rerun()


# ---------------------------------------------------------------------------
# View 2: Batch Upload
# ---------------------------------------------------------------------------


def render_batch_upload_view(engine: model_engine.DamageModelEngine) -> None:
    """Render multi-image/.zip uploader, pre-inference editor, and 1-click 8-vehicle sample run."""
    render_page_header(
        "Batch Ingestion & Inference",
        "Upload Fleet Vehicle Batch",
        "Accepts .jpg, .jpeg, .png, .webp photos or .zip archives. Edit vehicle plates, fleet groups, and mileage before running deterministic CNN + Grad-CAM analysis.",
    )

    col_meta, col_sample = st.columns([2.2, 1.0])
    with col_meta:
        with st.container(border=True):
            st.markdown('<p class="section-title">1. Batch Metadata &amp; Photo Queue</p>', unsafe_allow_html=True)
            m1, m2, m3 = st.columns(3)
            with m1:
                batch_name = st.text_input("Batch Name", value="Fleet Inspection Batch", key="upload_batch_name")
            with m2:
                depot = st.text_input("Depot", value="Main Depot", key="upload_depot")
            with m3:
                inspector = st.text_input("Inspector", value="Fleet Coordinator", key="upload_inspector")

            uploaded_files = st.file_uploader(
                "Upload vehicle photos (.jpg, .jpeg, .png, .webp) or .zip archive",
                type=["jpg", "jpeg", "png", "webp", "zip"],
                accept_multiple_files=True,
                key="batch_file_uploader",
            )

    db_info = get_db_backend_info_safe()
    with col_sample:
        st.markdown(
            f"""
            <div class="matte-card">
                <p class="section-title">Quick Verification</p>
                <p class="section-caption">
                    Run our 8-vehicle sample fleet batch from <code>test_car_images/</code> (or synthetic fallback)
                    through the live CNN + Grad-CAM + {esc(db_info['label'])} pipeline.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Run 8-Vehicle Sample Batch", type="secondary", width="stretch", key="run_sample_batch_btn"):
            records, source_label = load_sample_batch_records()
            pbar = st.progress(0)
            status = st.empty()
            result = run_batch_pipeline(
                engine=engine,
                batch_name="8-Vehicle Sample Batch",
                depot=depot or "Main Depot",
                inspector=inspector or "Fleet Coordinator",
                records=records,
                progress_bar=pbar,
                status_slot=status,
            )
            st.session_state["last_batch_result"] = result
            st.success(
                f"Completed batch #{result['batch']['batch_id']} from {source_label}: "
                f"{len(result['inspections'])} vehicles analyzed, "
                f"{result['batch']['damaged_count']} damaged, "
                f"{result['dispatches_created']} auto-dispatches created."
            )

    # Maintain stable pre-inference queue across edits
    if uploaded_files:
        sig = tuple((f.name, int(getattr(f, "size", len(f.getvalue())))) for f in uploaded_files)
        if st.session_state.get("upload_signature") != sig:
            items, warnings = _unpack_uploaded_files(uploaded_files)
            st.session_state["upload_signature"] = sig
            st.session_state["upload_queue"] = items
            st.session_state["upload_warnings"] = warnings

        for warn in st.session_state.get("upload_warnings", []):
            st.warning(warn)

        queue: list[dict[str, Any]] = st.session_state.get("upload_queue", [])
        if queue:
            with st.container(border=True):
                st.markdown(
                    f'<p class="section-title">2. Pre-Inference Vehicle Manifest ({len(queue)} images queued)</p>'
                    '<p class="section-caption">Edit Vehicle Plate, Fleet Group, and Mileage (km) directly below before running inference.</p>',
                    unsafe_allow_html=True,
                )

                editor_df = pd.DataFrame(
                    [
                        {
                            "filename": item["filename"],
                            "vehicle_plate": item["vehicle_plate"],
                            "fleet_group": item["fleet_group"],
                            "mileage_km": int(item["mileage_km"]),
                        }
                        for item in queue
                    ]
                )
                edited_df = st.data_editor(
                    editor_df,
                    width="stretch",
                    hide_index=True,
                    disabled=["filename"],
                    column_config={
                        "filename": st.column_config.TextColumn("Filename", width="medium"),
                        "vehicle_plate": st.column_config.TextColumn("Vehicle Plate", required=True),
                        "fleet_group": st.column_config.SelectboxColumn(
                            "Fleet Group",
                            options=FLEET_GROUPS,
                            required=True,
                        ),
                        "mileage_km": st.column_config.NumberColumn(
                            "Mileage (km)",
                            min_value=0,
                            max_value=2000000,
                            step=500,
                            format="%d",
                        ),
                    },
                    key="pre_inference_editor",
                )

                with st.expander(f"Preview Queued Images ({min(len(queue), 12)} shown)", expanded=False):
                    thumb_cols = st.columns(4)
                    for idx, item in enumerate(queue[:12]):
                        with thumb_cols[idx % 4]:
                            st.image(
                                item["png_bytes"],
                                caption=f"{edited_df.iloc[idx]['vehicle_plate']} · {item['filename']}",
                                width="stretch",
                            )

            if st.button("Run Damage Analysis", type="primary", width="stretch", key="run_damage_analysis_btn"):
                records_to_run: list[dict[str, Any]] = []
                for idx, item in enumerate(queue):
                    row = edited_df.iloc[idx]
                    with Image.open(io.BytesIO(item["png_bytes"])) as opened:
                        rgb_img = opened.convert("RGB")
                    records_to_run.append(
                        {
                            "filename": item["filename"],
                            "vehicle_plate": str(row["vehicle_plate"]).strip() or item["vehicle_plate"],
                            "fleet_group": str(row["fleet_group"]).strip() or "General",
                            "mileage_km": int(row["mileage_km"] or 0),
                            "image": rgb_img,
                        }
                    )

                pbar = st.progress(0)
                status = st.empty()
                result = run_batch_pipeline(
                    engine=engine,
                    batch_name=batch_name or "Inspection Batch",
                    depot=depot or "Main Depot",
                    inspector=inspector or "Fleet Coordinator",
                    records=records_to_run,
                    progress_bar=pbar,
                    status_slot=status,
                )
                st.session_state["last_batch_result"] = result
                st.success(
                    f"Analyzed {len(result['inspections'])} vehicles in batch "
                    f"#{result['batch']['batch_id']} ({result['batch']['batch_name']}); "
                    f"{result['dispatches_created']} repair dispatches auto-created."
                )
        else:
            st.info("No valid image files (.jpg, .jpeg, .png, .webp) were extracted from your upload.")
    else:
        st.session_state.pop("upload_signature", None)
        st.session_state.pop("upload_queue", None)
        st.session_state.pop("upload_warnings", None)

    # Display latest batch result summary if present
    last_res = st.session_state.get("last_batch_result")
    if last_res and last_res.get("batch"):
        batch_info = last_res["batch"]
        insps = last_res.get("inspections", [])
        with st.container(border=True):
            st.markdown(
                f'<p class="section-title">Latest Run Summary — {esc(batch_info["batch_name"])} (#{batch_info["batch_id"]})</p>',
                unsafe_allow_html=True,
            )
            res_df = pd.DataFrame(
                [
                    {
                        "ID": i["inspection_id"],
                        "Plate": i["vehicle_plate"],
                        "Fleet Group": i["fleet_group"],
                        "Priority": i["priority_tier"],
                        "Severity": i["severity_score"],
                        "Primary Damage": format_damage_class(i["primary_damage"]) if i["primary_damage"] != "None" else "None",
                        "Detected Classes": i["detected_damages_csv"] or "—",
                        "Repair Status": i["repair_status"],
                    }
                    for i in insps
                ]
            )
            st.dataframe(res_df, width="stretch", hide_index=True)
            if st.button("Open in Inspections & Grad-CAM", key="jump_last_batch_insp"):
                st.session_state["inspections_batch_filter"] = int(batch_info["batch_id"])
                if insps:
                    st.session_state["selected_inspection_id"] = int(insps[0]["inspection_id"])
                st.session_state["nav_target"] = "Inspections & Grad-CAM"
                st.rerun()


# ---------------------------------------------------------------------------
# View 3: Inspections & Grad-CAM
# ---------------------------------------------------------------------------


def _render_probability_bars(detections: list[dict[str, Any]]) -> None:
    """Render visual probability vs tuned threshold bars for all 6 CarDD classes."""
    for det in detections:
        cls = str(det["damage_class"])
        prob = float(det["probability"])
        thresh = float(det["threshold"])
        detected = bool(det["detected"])
        prob_pct = min(100.0, max(0.0, prob * 100.0))
        thresh_pct = min(99.0, max(1.0, thresh * 100.0))
        bar_color = CLASS_CHART_COLORS.get(cls, "#3F72AF") if detected else "#94A3B8"
        status_pill = (
            "<span style='color:#B91C1C;font-weight:700;'>DETECTED</span>"
            if detected
            else "<span style='color:#64748B;font-weight:600;'>Below Thr</span>"
        )
        bbox_info = ""
        if detected:
            bbox_info = (
                f" · BBox ({det['bbox_x']:.2f}, {det['bbox_y']:.2f}, "
                f"{det['bbox_w']:.2f}, {det['bbox_h']:.2f}) · Area {det['area_pct']:.1f}%"
            )

        st.markdown(
            f"""
            <div class="prob-row">
                <div class="prob-meta">
                    <span><strong>{esc(format_damage_class(cls))}</strong> <span style="color:#64748B;font-size:0.78rem;" class="tabular-nums">({esc(cls)}{bbox_info})</span></span>
                    <span class="tabular-nums"><strong>{prob * 100:.1f}%</strong> / thr {thresh * 100:.0f}% · {status_pill}</span>
                </div>
                <div class="prob-track">
                    <div class="prob-fill" style="width:{prob_pct:.1f}%;background:{bar_color};"></div>
                    <div class="prob-thresh" style="left:{thresh_pct:.1f}%;" title="Threshold {thresh * 100:.0f}%"></div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_inspections_view(engine: model_engine.DamageModelEngine) -> None:
    """Render filterable inspections registry, side-by-side Grad-CAM, inline edit, and CSV/XLSX export."""
    render_page_header(
        "Visual Forensics & Reporting",
        "Inspections & Grad-CAM Localization",
        "Filter vehicle records, inspect CNN layer activation_4 Grad-CAM bounding boxes, edit vehicle metadata, and export CSV / 4-sheet Excel workbooks.",
    )

    batches = database.list_batches()
    batch_options: dict[str, int | None] = {"All Batches": None}
    for b in batches:
        batch_options[f"#{b['batch_id']} · {b['batch_name']} ({b['total_vehicles']} vehicles)"] = int(b["batch_id"])

    # Honor optional batch jump from Overview / Batch Upload
    default_batch_label = "All Batches"
    preselected_bid = st.session_state.pop("inspections_batch_filter", None)
    if preselected_bid is not None:
        for lbl, bid in batch_options.items():
            if bid == preselected_bid:
                default_batch_label = lbl
                break

    f1, f2, f3, f4, f5 = st.columns([1.8, 1.1, 1.2, 0.9, 1.5])
    with f1:
        batch_labels = list(batch_options.keys())
        sel_batch_label = st.selectbox(
            "Batch",
            options=batch_labels,
            index=batch_labels.index(default_batch_label),
            key="insp_filter_batch",
        )
        selected_batch_id = batch_options[sel_batch_label]
    with f2:
        priority_filter = st.selectbox(
            "Priority Tier",
            options=["All"] + PRIORITY_ORDER,
            key="insp_filter_priority",
        )
    with f3:
        class_filter = st.selectbox(
            "Damage Class",
            options=["All"] + engine.classes,
            format_func=lambda x: "All Classes" if x == "All" else format_damage_class(x),
            key="insp_filter_class",
        )
    with f4:
        st.markdown("<div style='height:1.65rem;'></div>", unsafe_allow_html=True)
        damaged_only = st.checkbox("Damaged Only", value=False, key="insp_filter_damaged")
    with f5:
        search_query = st.text_input("Search Plate / File", placeholder="e.g. VEH-103", key="insp_filter_search")

    # Export action bar
    exp_suffix = f"_batch_{selected_batch_id}" if selected_batch_id is not None else ""
    csv_bytes = reports.build_csv_bytes(batch_id=selected_batch_id, classes=engine.classes)
    xlsx_bytes = reports.build_xlsx_bytes(batch_id=selected_batch_id, classes=engine.classes)

    inspections = database.list_inspections(
        batch_id=selected_batch_id,
        priority=None if priority_filter == "All" else priority_filter,
        damaged_only=damaged_only,
        damage_class=None if class_filter == "All" else class_filter,
        search=search_query or None,
    )

    ex1, ex2, ex3 = st.columns([1.1, 1.2, 2.7])
    with ex1:
        st.download_button(
            "Download CSV",
            data=csv_bytes,
            file_name=f"fleet_damage_report{exp_suffix}.csv",
            mime="text/csv",
            width="stretch",
        )
    with ex2:
        st.download_button(
            "Download Excel (.xlsx)",
            data=xlsx_bytes,
            file_name=f"fleet_damage_report{exp_suffix}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )
    with ex3:
        st.markdown(
            f"<div style='padding-top:0.45rem;font-size:0.86rem;color:#475569;' class='tabular-nums'>"
            f"Showing <strong>{len(inspections)}</strong> inspection record(s)</div>",
            unsafe_allow_html=True,
        )

    if not inspections:
        st.info("No inspections match the selected filters. Adjust filters or upload a new batch.")
        return

    # Registry Table
    table_df = pd.DataFrame(
        [
            {
                "ID": i["inspection_id"],
                "Plate": i["vehicle_plate"],
                "Fleet": i["fleet_group"],
                "Km": i["mileage_km"],
                "Batch": i["batch_name"],
                "Priority": i["priority_tier"],
                "Sev": i["severity_score"],
                "Primary": format_damage_class(i["primary_damage"]) if i["primary_damage"] != "None" else "None",
                "Detected": i["detected_damages_csv"] or "—",
                "Status": i["repair_status"],
            }
            for i in inspections
        ]
    )
    st.dataframe(table_df, width="stretch", hide_index=True)

    # Vehicle Detail Selector (prefer highest-severity damaged inspection on first visit)
    st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)
    insp_map = {int(i["inspection_id"]): i for i in inspections}
    insp_ids = list(insp_map.keys())
    default_idx = 0
    saved_id = st.session_state.get("selected_inspection_id")
    if saved_id in insp_ids:
        default_idx = insp_ids.index(saved_id)
    else:
        best_damaged = max(
            inspections,
            key=lambda x: (1 if x["is_damaged"] else 0, float(x["severity_score"])),
        )
        if best_damaged["is_damaged"]:
            default_idx = insp_ids.index(int(best_damaged["inspection_id"]))

    selected_id = st.selectbox(
        "Select Vehicle Inspection for Grad-CAM Forensics & Metadata Edit",
        options=insp_ids,
        index=default_idx,
        format_func=lambda iid: (
            f"#{iid} · {insp_map[iid]['vehicle_plate']} · "
            f"{insp_map[iid]['priority_tier']} ({insp_map[iid]['severity_score']:.1f}) — "
            f"{insp_map[iid]['filename']}"
        ),
        key="detail_inspection_selector",
    )
    st.session_state["selected_inspection_id"] = int(selected_id)

    detail = database.get_inspection_detail(int(selected_id))
    if not detail:
        st.error("Inspection record could not be loaded.")
        return

    # Detail Header Summary
    st.markdown(
        f"""
        <div class="matte-card">
            <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:0.75rem;">
                <div>
                    <p class="editorial-eyebrow" style="margin-bottom:0.15rem;">Inspection #{detail['inspection_id']} · {esc(detail['batch_name'])} ({esc(detail['depot'])})</p>
                    <h2 style="margin:0;font-size:1.3rem;color:#0F172A;">{esc(detail['vehicle_plate'])} <span style="font-weight:500;color:#64748B;font-size:0.95rem;">· {esc(detail['fleet_group'])} · {detail['mileage_km']:,} km</span></h2>
                </div>
                <div style="display:flex;align-items:center;gap:0.55rem;flex-wrap:wrap;">
                    {render_priority_badge(detail['priority_tier'])}
                    <span class="badge-pill" style="background:#F8FAFC;border-color:#CBD5E1;color:#0F172A;">Severity {detail['severity_score']:.1f} / 100</span>
                    {render_status_badge(detail['repair_status'])}
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Side-by-side Original vs Grad-CAM Overlay
    img_col1, img_col2 = st.columns(2)
    with img_col1:
        with st.container(border=True):
            st.markdown('<p class="section-title">Original Inspection Photo</p>', unsafe_allow_html=True)
            orig_path = resolve_storage_path(detail["original_url"])
            if orig_path:
                st.image(str(orig_path), caption=detail["filename"], width="stretch")
            else:
                st.info(
                    f"Original photo `{detail['filename']}` is not on local container disk. "
                    "In Postgres Telemetry-Only mode, images live on ephemeral container disk while all "
                    "CNN probabilities, Grad-CAM bounding boxes, severity scores, and Power BI data are preserved in Supabase."
                )

    with img_col2:
        with st.container(border=True):
            st.markdown('<p class="section-title">Grad-CAM Attention Localization Overlay</p>', unsafe_allow_html=True)
            grad_path = resolve_storage_path(detail["heatmap_url"])
            if grad_path:
                st.image(
                    str(grad_path),
                    caption="Grad-CAM Attention Localization (CNN layer activation_4 · bbox thr >= 0.45)",
                    width="stretch",
                )
            else:
                st.info(
                    "Grad-CAM overlay image is not on local container disk. "
                    "In Postgres Telemetry-Only mode, images live on ephemeral container disk while all "
                    "CNN probabilities, Grad-CAM bounding boxes, severity scores, and Power BI data are preserved in Supabase."
                )

    # Probability bars + BBox details & Metadata Edit / Dispatch Actions
    left_det, right_edit = st.columns([1.35, 1.0])
    with left_det:
        with st.container(border=True):
            st.markdown(
                """
                <p class="section-title">6-Class CNN Probabilities vs Tuned Thresholds</p>
                <p class="section-caption">Vertical dark marker indicates the validation-tuned threshold; confirmed classes include normalized bounding box [x, y, w, h] &amp; area %.</p>
                """,
                unsafe_allow_html=True,
            )
            _render_probability_bars(detail["detections"])

            confirmed_dets = [d for d in detail["detections"] if d["detected"]]
            if confirmed_dets:
                bbox_df = pd.DataFrame(
                    [
                        {
                            "Class": format_damage_class(d["damage_class"]),
                            "Prob %": round(d["probability"] * 100.0, 1),
                            "Threshold %": round(d["threshold"] * 100.0, 1),
                            "bbox_x": d["bbox_x"],
                            "bbox_y": d["bbox_y"],
                            "bbox_w": d["bbox_w"],
                            "bbox_h": d["bbox_h"],
                            "Area %": d["area_pct"],
                        }
                        for d in confirmed_dets
                    ]
                )
                st.dataframe(bbox_df, width="stretch", hide_index=True)
            else:
                st.success("All 6 damage classes are below their tuned detection thresholds.")

    with right_edit:
        with st.container(border=True):
            st.markdown('<p class="section-title">Edit Vehicle Metadata</p>', unsafe_allow_html=True)
            group_options = list(FLEET_GROUPS)
            if detail["fleet_group"] and detail["fleet_group"] not in group_options:
                group_options.append(detail["fleet_group"])

            with st.form(key=f"edit_inspection_form_{detail['inspection_id']}"):
                new_plate = st.text_input("Vehicle Plate", value=detail["vehicle_plate"])
                new_group = st.selectbox(
                    "Fleet Group",
                    options=group_options,
                    index=group_options.index(detail["fleet_group"]) if detail["fleet_group"] in group_options else 0,
                )
                new_mileage = st.number_input("Mileage (km)", min_value=0, value=int(detail["mileage_km"]), step=500)
                new_notes = st.text_area("Inspector Notes", value=detail["notes"], height=90)
                submitted = st.form_submit_button("Save Metadata Changes", type="primary")
                if submitted:
                    database.update_inspection(
                        int(detail["inspection_id"]),
                        vehicle_plate=new_plate,
                        fleet_group=new_group,
                        mileage_km=int(new_mileage),
                        notes=new_notes,
                    )
                    st.toast(f"Updated inspection #{detail['inspection_id']} ({new_plate}).")
                    st.rerun()

        # Dispatch status or manual creation
        with st.container(border=True):
            st.markdown('<p class="section-title">Repair Dispatch Linkage</p>', unsafe_allow_html=True)
            if detail["dispatch"]:
                disp = detail["dispatch"]
                st.markdown(
                    f"Linked to **Dispatch #{disp['dispatch_id']}** · {render_status_badge(disp['status'])}<br/>"
                    f"<span style='font-size:0.84rem;color:#475569;'>Technician: {esc(disp['assigned_to'] or 'Unassigned')}</span>",
                    unsafe_allow_html=True,
                )
                if st.button("Open in Repair Dispatch", key=f"jump_disp_{disp['dispatch_id']}", width="stretch"):
                    st.session_state["nav_target"] = "Repair Dispatch"
                    st.rerun()
            else:
                with st.form(key=f"manual_disp_form_{detail['inspection_id']}"):
                    assignee = st.text_input("Technician (optional)", placeholder="e.g. Bay 2 — Tariq")
                    disp_notes = st.text_input("Dispatch Notes (optional)", placeholder="Manual verification requested")
                    create_btn = st.form_submit_button("Create Repair Dispatch")
                    if create_btn:
                        created, err = database.create_dispatch(
                            inspection_id=int(detail["inspection_id"]),
                            assigned_to=assignee,
                            notes=disp_notes,
                        )
                        if created:
                            st.toast(f"Created Dispatch #{created['dispatch_id']} for {detail['vehicle_plate']}.")
                            st.rerun()
                        elif err:
                            st.error(err)


# ---------------------------------------------------------------------------
# View 4: Repair Dispatch
# ---------------------------------------------------------------------------


def render_dispatch_view() -> None:
    """Render priority-sorted dispatch queue, inline status/tech updates, HTML work orders, and notifications."""
    render_page_header(
        "Maintenance Operations",
        "Repair Dispatch & Work Orders",
        "Priority-sorted queue (Critical -> High -> Medium -> Low), technician assignment, standalone printable HTML work orders, and audit notifications.",
    )

    f1, f2, f3 = st.columns([1.4, 1.2, 2.4])
    with f1:
        status_filter = st.selectbox(
            "Dispatch Status",
            options=["All"] + list(database.ALLOWED_DISPATCH_STATUSES),
            key="disp_filter_status",
        )
    with f2:
        priority_filter = st.selectbox(
            "Priority Tier",
            options=["All", "Critical", "High", "Medium", "Low", "No Damage"],
            key="disp_filter_priority",
        )

    dispatches = database.list_dispatches(
        status=None if status_filter == "All" else status_filter,
        priority=None if priority_filter == "All" else priority_filter,
    )

    with f3:
        st.markdown(
            f"<div style='padding-top:1.95rem;font-size:0.86rem;color:#475569;' class='tabular-nums'>"
            f"Active Queue: <strong>{len(dispatches)}</strong> dispatch(es)</div>",
            unsafe_allow_html=True,
        )

    # Manual Dispatch Creation for non-flagged / un-dispatched vehicles
    all_inspections = database.list_inspections()
    un_dispatched = [i for i in all_inspections if i.get("dispatch_id") is None]
    with st.expander(f"Create Manual Dispatch ({len(un_dispatched)} un-dispatched vehicle(s) available)", expanded=False):
        if not un_dispatched:
            st.caption("All inspected vehicles already have linked repair dispatches.")
        else:
            u_map = {int(i["inspection_id"]): i for i in un_dispatched}
            with st.form("create_manual_dispatch_form"):
                c1, c2, c3 = st.columns([1.6, 1.2, 1.6])
                with c1:
                    sel_insp_id = st.selectbox(
                        "Vehicle Inspection",
                        options=list(u_map.keys()),
                        format_func=lambda iid: (
                            f"#{iid} · {u_map[iid]['vehicle_plate']} · "
                            f"{u_map[iid]['priority_tier']} ({u_map[iid]['severity_score']:.1f})"
                        ),
                    )
                with c2:
                    manual_tech = st.text_input("Assign Technician", placeholder="e.g. Bay 3 — Bilal")
                with c3:
                    manual_notes = st.text_input("Work Order Notes", placeholder="Reason for manual dispatch")
                if st.form_submit_button("Create Dispatch", type="primary"):
                    created, err = database.create_dispatch(
                        inspection_id=int(sel_insp_id),
                        assigned_to=manual_tech,
                        notes=manual_notes,
                    )
                    if created:
                        st.toast(f"Created Dispatch #{created['dispatch_id']} for {created['vehicle_plate']}.")
                        st.rerun()
                    elif err:
                        st.error(err)

    q_col, log_col = st.columns([1.85, 1.0])

    with q_col:
        if not dispatches:
            st.info("No repair dispatches match the current status/priority filters.")
        else:
            for d in dispatches:
                did = int(d["dispatch_id"])
                iid = int(d["inspection_id"])
                detail = database.get_inspection_detail(iid)
                with st.container(border=True):
                    top_left, top_right = st.columns([2.4, 1.0])
                    with top_left:
                        damages_text = d["detected_damages_csv"] or d["primary_damage"] or "Manual review"
                        st.markdown(
                            f"""
                            <div style="display:flex;align-items:center;gap:0.5rem;flex-wrap:wrap;margin-bottom:0.4rem;">
                                {render_priority_badge(d['priority_tier'])}
                                {render_status_badge(d['status'])}
                                <span class="tabular-nums" style="font-size:0.8rem;color:#64748B;font-weight:600;">WO-{did} · Inspection #{iid}</span>
                            </div>
                            <div style="font-size:1.1rem;font-weight:700;color:#0F172A;">
                                {esc(d['vehicle_plate'])} <span style="font-weight:500;color:#475569;font-size:0.88rem;">· {esc(d['fleet_group'])} · {esc(d['depot'])}</span>
                            </div>
                            <div style="font-size:0.84rem;color:#334155;margin-top:0.25rem;" class="tabular-nums">
                                Severity: <strong>{d['severity_score']:.1f}/100</strong> · Findings: <strong>{esc(damages_text)}</strong>
                            </div>
                            <div style="font-size:0.78rem;color:#64748B;margin-top:0.2rem;" class="tabular-nums">
                                Created {esc(format_timestamp(d['created_at']))} · Updated {esc(format_timestamp(d['updated_at']))}
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )

                    with top_right:
                        thumb_path = resolve_storage_path(d.get("heatmap_url", ""))
                        if thumb_path:
                            st.image(str(thumb_path), caption="Grad-CAM", width="stretch")
                        else:
                            st.info(
                                "Grad-CAM thumbnail lives on ephemeral container disk in Postgres Telemetry-Only mode; "
                                "CNN probabilities, Grad-CAM bounding boxes, severity scores, and Power BI data are preserved in Supabase."
                            )

                    e1, e2, e3 = st.columns([1.2, 1.0, 1.6])
                    with e1:
                        tech_val = st.text_input(
                            "Technician",
                            value=d["assigned_to"],
                            placeholder="Assign mechanic",
                            key=f"disp_tech_{did}",
                        )
                    with e2:
                        statuses = list(database.ALLOWED_DISPATCH_STATUSES)
                        stat_idx = statuses.index(d["status"]) if d["status"] in statuses else 0
                        stat_val = st.selectbox(
                            "Status",
                            options=statuses,
                            index=stat_idx,
                            key=f"disp_status_{did}",
                        )
                    with e3:
                        notes_val = st.text_input(
                            "Notes",
                            value=d["notes"],
                            key=f"disp_notes_{did}",
                        )

                    b1, b2, _ = st.columns([1.0, 1.4, 1.0])
                    with b1:
                        if st.button("Save Dispatch", key=f"disp_save_{did}", type="primary", width="stretch"):
                            updated, err = database.update_dispatch(
                                did,
                                status=stat_val,
                                assigned_to=tech_val,
                                notes=notes_val,
                            )
                            if updated:
                                st.toast(f"Saved Dispatch #{did} ({updated['status']}).")
                                st.rerun()
                            elif err:
                                st.error(err)
                    with b2:
                        wo_html = build_work_order_html(d, detail)
                        st.download_button(
                            "Printable Work Order (.html)",
                            data=wo_html.encode("utf-8"),
                            file_name=f"work_order_{_sanitize_stem(d['vehicle_plate'])}_WO{did}.html",
                            mime="text/html",
                            key=f"disp_wo_{did}",
                            width="stretch",
                        )

    with log_col:
        with st.container(border=True):
            st.markdown(
                """
                <p class="section-title">Notification &amp; Audit Log</p>
                <p class="section-caption">Latest 50 auto-flagged alerts &amp; status transitions</p>
                """,
                unsafe_allow_html=True,
            )
            notifications = database.list_notifications(limit=50)
            if not notifications:
                st.caption("No notifications logged yet.")
            else:
                for n in notifications[:25]:
                    st.markdown(
                        f"""
                        <div class="notif-item">
                            <div style="display:flex;justify-content:space-between;align-items:center;gap:0.4rem;margin-bottom:0.25rem;">
                                <span style="font-size:0.74rem;font-weight:700;color:#3F72AF;">{esc(n['event_type'])}</span>
                                {render_priority_badge(n['priority_tier'])}
                            </div>
                            <div style="font-size:0.82rem;color:#0F172A;line-height:1.38;">{esc(n['message'])}</div>
                            <div style="font-size:0.74rem;color:#64748B;margin-top:0.22rem;" class="tabular-nums">{esc(format_timestamp(n['created_at']))}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )


# ---------------------------------------------------------------------------
# View 5: Model Evaluation & Power BI
# ---------------------------------------------------------------------------


def render_evaluation_powerbi_view(engine: model_engine.DamageModelEngine) -> None:
    """Render verified CustomCarDamageCNN benchmarks, evaluation CSV, Excel export, and Power BI setup."""
    render_page_header(
        "Model Benchmarks & BI Integration",
        "Model Evaluation & Power BI Analytics",
        "Verified CustomCarDamageCNN test-set performance (Default 0.50 vs Validation-Tuned Thresholds), 4-table Excel export, and Power BI Desktop live setup.",
    )

    # Architecture & Dataset Specs
    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        render_kpi_card("CNN Parameters", "792,934", "5-block CarDD CNN")
    with k2:
        render_kpi_card("Input Shape", "256×256", "Aspect-preserving pad RGB")
    with k3:
        render_kpi_card("Dataset Split", "5,616 / 1,610 / 774", "Train / Val / Test images")
    with k4:
        render_kpi_card("Macro F1 Lift", "0.54 → 0.64", "+0.10 via Val-tuned thr", accent="#3F72AF")
    with k5:
        render_kpi_card("Clean Car Acc", "96.75%", "387 / 400 clean cleared", accent="#16A34A")

    st.markdown("<div style='height:0.9rem;'></div>", unsafe_allow_html=True)

    # Downloads Row
    supabase_pq_path = ROOT_DIR / "powerbi" / "supabase_power_query_scripts.pq"
    d1, d2, d3 = st.columns([1.3, 1.65, 1.65])
    with d1:
        st.download_button(
            "Download Model Evaluation CSV",
            data=build_model_eval_csv_bytes(),
            file_name="model_evaluation_metrics.csv",
            mime="text/csv",
            type="primary",
            width="stretch",
        )
    with d2:
        st.download_button(
            "Download Power BI 4-Table Excel Workbook",
            data=reports.build_xlsx_bytes(batch_id=None, classes=engine.classes),
            file_name="fleet_damage_powerbi_workbook.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )
    with d3:
        if supabase_pq_path.exists():
            st.download_button(
                "Download Supabase Power BI Queries (.pq)",
                data=supabase_pq_path.read_bytes(),
                file_name="supabase_power_query_scripts.pq",
                mime="text/plain",
                width="stretch",
            )
        else:
            st.caption("Supabase Power BI query script (`powerbi/supabase_power_query_scripts.pq`) not available.")
    st.markdown(
        "<div style='padding-top:0.2rem;font-size:0.82rem;color:#475569;'>"
        "Workbook sheets: <code>Executive Summary</code>, <code>Vehicle Inspections</code>, "
        "<code>Damage Detections</code>, <code>Repair Dispatches</code>.</div>",
        unsafe_allow_html=True,
    )

    st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)

    # Test Set Comparison Table + Chart
    c_tbl, c_chart = st.columns([1.5, 1.0])
    with c_tbl:
        with st.container(border=True):
            st.markdown(
                """
                <p class="section-title">Test Set Evaluation: Default (0.50) vs Validation-Tuned Thresholds</p>
                <p class="section-caption">Evaluated on 774 held-out test images (374 CarDD damaged + 400 undamaged); thresholds tuned strictly on Val (1,610 images).</p>
                """,
                unsafe_allow_html=True,
            )
            eval_df = pd.DataFrame(
                [
                    {
                        "Class": r["class_label"],
                        "N": r["support"],
                        "Def F1": r["default_f1"],
                        "Thr": r["tuned_threshold"],
                        "Val F1": r["val_f1"],
                        "P": r["tuned_precision"],
                        "R": r["tuned_recall"],
                        "Tuned F1": r["tuned_f1"],
                    }
                    for r in EVALUATION_CLASS_ROWS
                ]
            )
            st.dataframe(eval_df, width="stretch", hide_index=True)

            agg_df = pd.DataFrame(
                [
                    {
                        "Aggregate": r["metric"],
                        "N": r["support"],
                        "Def P": r["default_precision"],
                        "Def R": r["default_recall"],
                        "Def F1": r["default_f1"],
                        "Tuned P": r["tuned_precision"],
                        "Tuned R": r["tuned_recall"],
                        "Tuned F1": r["tuned_f1"],
                    }
                    for r in EVALUATION_AGGREGATE_ROWS
                ]
            )
            st.dataframe(agg_df, width="stretch", hide_index=True)

    with c_chart:
        with st.container(border=True):
            st.markdown(
                """
                <p class="section-title">Per-Class F1 Lift (Default 0.50 vs Val-Tuned)</p>
                <p class="section-caption">Threshold calibration resolves crack/dent/lamp under-prediction on imbalanced CarDD classes.</p>
                """,
                unsafe_allow_html=True,
            )
            class_order = [r["class_label"] for r in EVALUATION_CLASS_ROWS]
            chart_rows = []
            for r in EVALUATION_CLASS_ROWS:
                chart_rows.append(
                    {
                        "Class": r["class_label"],
                        "Setting": "Default (0.50)",
                        "F1 Score": r["default_f1"],
                    }
                )
                chart_rows.append(
                    {
                        "Class": r["class_label"],
                        "Setting": "Val-Tuned",
                        "F1 Score": r["tuned_f1"],
                    }
                )
            f1_df = pd.DataFrame(chart_rows)
            f1_chart = (
                alt.Chart(f1_df)
                .mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
                .encode(
                    x=alt.X("Class:N", sort=class_order, title=None, axis=alt.Axis(labelAngle=-20)),
                    xOffset="Setting:N",
                    y=alt.Y("F1 Score:Q", scale=alt.Scale(domain=[0.0, 1.0]), title="Test Set F1"),
                    color=alt.Color(
                        "Setting:N",
                        scale=alt.Scale(
                            domain=["Default (0.50)", "Val-Tuned"],
                            range=["#94A3B8", "#3F72AF"],
                        ),
                        legend=alt.Legend(orient="top", title=None),
                    ),
                    tooltip=["Class:N", "Setting:N", alt.Tooltip("F1 Score:Q", format=".2f")],
                )
                .properties(height=300, background="#FFFFFF")
                .configure_view(strokeWidth=0)
                .configure_axis(
                    labelColor="#334155",
                    titleColor="#64748B",
                    gridColor="#F1F5F9",
                    domainColor="#E2E8F0",
                )
            )
            st.altair_chart(f1_chart, width="stretch", theme=None)

    # Power BI Desktop Setup & Live Table Preview
    p_left, p_right = st.columns([1.15, 1.35])
    with p_left:
        st.markdown(
            """
            <div class="matte-card">
                <p class="section-title">Power BI Desktop Setup Notes</p>
                <p class="section-caption">Three Power BI workflows are supported across cloud and local deployments:</p>
                <ol style="font-size:0.86rem;color:#334155;padding-left:1.15rem;line-height:1.58;margin-bottom:0.6rem;">
                    <li><strong>Cloud Live Sync via Supabase (<code>powerbi/FleetDamageAnalytics_Supabase.pbip</code>):</strong>
                        <ul style="margin-top:0.25rem;padding-left:1rem;">
                            <li>Open <code>powerbi/FleetDamageAnalytics_Supabase.pbip</code> in Power BI Desktop (or import queries from <code>powerbi/supabase_power_query_scripts.pq</code>) to sync live uploads from <code>https://cnn-car-damage-detection.streamlit.app/</code>.</li>
                            <li>Choose <strong>Anonymous</strong> authentication for <code>https://mcqqmvjzadmrtwyibisj.supabase.co</code> and click <strong>Refresh</strong>.</li>
                        </ul>
                    </li>
                    <li><strong>Local Live FastAPI &amp; Standalone Workbook (<code>powerbi/FleetDamageAnalytics.pbip</code> &amp; <code>project.pbix</code>):</strong>
                        <ul style="margin-top:0.25rem;padding-left:1rem;">
                            <li>Open <code>project.pbix</code> at the repository root in Power BI Desktop for offline report inspection or refresh against local exports.</li>
                            <li>For live local feeds, run FastAPI on port <code>8000</code> (via <code>start.ps1</code> or <code>uvicorn app.main:app --port 8000</code>), open <code>powerbi/FleetDamageAnalytics.pbip</code>, choose <strong>Anonymous</strong> authentication for <code>http://localhost:8000</code>, and click <strong>Refresh</strong>.</li>
                        </ul>
                    </li>
                    <li><strong>One-Click 4-Table Excel Workbook Export:</strong> Download the 4-Table Excel Workbook above and import directly into Power BI Desktop (<code>Get Data -&gt; Excel Workbook</code>).</li>
                </ol>
                <p style="font-size:0.78rem;color:#64748B;margin:0;">
                    Star Schema: <code>Batches[batch_id] (1:*) Inspections[batch_id]</code> ·
                    <code>Inspections[inspection_id] (1:*) DamageDetections</code> &amp; <code>RepairDispatches</code>.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with p_right:
        with st.container(border=True):
            st.markdown(
                """
                <p class="section-title">Live 4-Table Star Schema Preview</p>
                <p class="section-caption">Exact schema tables mirrored by <code>database.powerbi_*()</code>, Supabase <code>pbi_*</code> views, and the Excel export.</p>
                """,
                unsafe_allow_html=True,
            )
            t1, t2, t3, t4 = st.tabs(["Batches", "Inspections", "DamageDetections", "RepairDispatches"])
            with t1:
                b_rows = database.powerbi_batches()
                st.caption(f"{len(b_rows)} row(s) · GET /api/powerbi/batches · Supabase pbi_batches")
                st.dataframe(pd.DataFrame(b_rows), width="stretch", hide_index=True)
            with t2:
                i_rows = database.powerbi_inspections()
                st.caption(f"{len(i_rows)} row(s) · GET /api/powerbi/inspections · Supabase pbi_inspections")
                st.dataframe(pd.DataFrame(i_rows), width="stretch", hide_index=True)
            with t3:
                d_rows = database.powerbi_detections()
                st.caption(f"{len(d_rows)} row(s) · GET /api/powerbi/detections · Supabase pbi_detections")
                st.dataframe(pd.DataFrame(d_rows), width="stretch", hide_index=True)
            with t4:
                disp_rows = database.powerbi_dispatches()
                st.caption(f"{len(disp_rows)} row(s) · GET /api/powerbi/dispatches · Supabase pbi_dispatches")
                st.dataframe(pd.DataFrame(disp_rows), width="stretch", hide_index=True)


# ---------------------------------------------------------------------------
# Application Entrypoint
# ---------------------------------------------------------------------------


def main() -> None:
    """Render sidebar navigation, load cached CNN engine, and dispatch selected view."""
    inject_editorial_css()
    engine = get_cached_engine()

    # Apply any programmatic view transition safely before instantiating sidebar radio
    if "nav_target" in st.session_state:
        target = st.session_state.pop("nav_target")
        if target in NAV_VIEWS:
            st.session_state["active_view"] = target
    if "active_view" not in st.session_state:
        st.session_state["active_view"] = NAV_VIEWS[0]

    with st.sidebar:
        st.markdown(
            """
            <div class="sidebar-brand">
                <p style="font-size:0.7rem;font-weight:700;letter-spacing:0.08em;text-transform:uppercase;color:#3F72AF;margin:0;">
                    CarDD · FleetVision AI
                </p>
                <p style="font-size:1.12rem;font-weight:700;color:#0F172A;margin:0.15rem 0 0 0;">
                    Vehicle Damage Inspection
                </p>
                <p style="font-size:0.78rem;color:#64748B;margin:0.15rem 0 0 0;">
                    Deterministic CNN + Grad-CAM + Dispatch
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        active_view = st.radio(
            "Navigation",
            options=NAV_VIEWS,
            key="active_view",
            label_visibility="collapsed",
        )

        counts = database.get_db_counts()
        open_count = sum(1 for d in database.list_dispatches() if d["status"] != "Resolved")
        db_info = get_db_backend_info_safe()
        is_supabase = db_info["backend"] == "supabase_postgres"
        storage_accent = "#0F766E" if is_supabase else "#475569"
        storage_bg = "#CCFBF1" if is_supabase else "#F1F5F9"
        storage_border = "#99F6E4" if is_supabase else "#CBD5E1"
        st.markdown(
            f"""
            <div class="sidebar-stat">
                <div style="font-weight:700;color:#0F172A;margin-bottom:0.35rem;">System Telemetry</div>
                <div>Model: <code>{esc(engine.model_name)}.keras</code></div>
                <div>Input: <strong>{engine.image_size}×{engine.image_size}</strong> · <strong>{len(engine.classes)}</strong> classes</div>
                <div>Batches: <strong>{counts['batches']}</strong> · Vehicles: <strong>{counts['inspections']}</strong></div>
                <div>Open Dispatches: <strong style="color:#B91C1C;">{open_count}</strong></div>
                <div style="margin-top:0.4rem;padding-top:0.38rem;border-top:1px solid #E2E8F0;display:flex;align-items:center;gap:0.35rem;flex-wrap:wrap;">
                    <span>Storage:</span>
                    <span class="badge-pill" style="background:{storage_bg};border-color:{storage_border};color:{storage_accent};font-size:0.71rem;padding:0.12rem 0.5rem;white-space:normal;line-height:1.25;">
                        <span class="badge-dot" style="background:{storage_accent};flex-shrink:0;"></span>
                        {esc(db_info['label'])}
                    </span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    if active_view == "Overview":
        render_overview_view(engine)
    elif active_view == "Batch Upload":
        render_batch_upload_view(engine)
    elif active_view == "Inspections & Grad-CAM":
        render_inspections_view(engine)
    elif active_view == "Repair Dispatch":
        render_dispatch_view()
    elif active_view == "Model Evaluation & Power BI":
        render_evaluation_powerbi_view(engine)


if __name__ == "__main__":
    main()

"""Dual-backend persistence layer (Supabase PostgreSQL + SQLite fallback) for fleet vehicle inspections."""

from __future__ import annotations

import os
import re
import sqlite3
import sys
import threading
import tomllib
from collections.abc import Mapping, Sequence
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import parse_qs, urlsplit

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent
SCHEMA_SQL_PATH = BACKEND_DIR / "sql" / "supabase_schema.sql"
STORAGE_DIR = BACKEND_DIR / "storage"
UPLOADS_DIR = STORAGE_DIR / "uploads"
HEATMAPS_DIR = STORAGE_DIR / "heatmaps"
DB_PATH = STORAGE_DIR / "fleet_damage.db"

ALLOWED_DISPATCH_STATUSES = ("Open", "Assigned", "In Repair", "Resolved")

_ENV_LOADED = False
_PG_INIT_LOCK = threading.Lock()
_PG_INIT_TARGETS: set[str] = set()


def _ensure_dotenv_loaded() -> None:
    """Load root .env once without overriding pre-existing environment variables."""
    global _ENV_LOADED
    if not _ENV_LOADED:
        load_dotenv(ROOT_DIR / ".env", override=False)
        _ENV_LOADED = True


def _read_mapping_key(mapping: Any, key: str) -> Any:
    """Safely read a key from Streamlit secrets or dict-like mappings without raising."""
    if mapping is None:
        return None
    try:
        if key in mapping:
            return mapping[key]
    except Exception:
        pass
    try:
        getter = getattr(mapping, "get", None)
        if callable(getter):
            return getter(key)
    except Exception:
        pass
    return None


def _normalize_database_url(raw_dsn: Any) -> str | None:
    """Strip whitespace and normalize legacy postgres:// scheme to postgresql://."""
    if not raw_dsn:
        return None
    dsn = str(raw_dsn).strip()
    if not dsn:
        return None
    if dsn.lower().startswith("postgres://"):
        dsn = "postgresql://" + dsn[len("postgres://") :]
    return dsn


def _resolve_database_url() -> str | None:
    """Return configured DATABASE_URL from env or Streamlit secrets, or None for SQLite fallback."""
    _ensure_dotenv_loaded()

    env_dsn = _normalize_database_url(os.environ.get("DATABASE_URL"))
    if env_dsn:
        return env_dsn

    # Read st.secrets when running inside Streamlit (supports Cloud in-memory secrets).
    if "streamlit" in sys.modules:
        secrets = getattr(sys.modules["streamlit"], "secrets", None)
        if secrets is not None:
            direct = _normalize_database_url(_read_mapping_key(secrets, "DATABASE_URL"))
            if direct:
                return direct
            supa = _read_mapping_key(secrets, "supabase")
            if isinstance(supa, Mapping) or hasattr(supa, "get"):
                nested = _normalize_database_url(_read_mapping_key(supa, "database_url"))
                if nested:
                    return nested

    # In non-Streamlit runtimes (e.g. FastAPI), check local secrets.toml without importing Streamlit.
    for candidate in (
        ROOT_DIR / ".streamlit" / "secrets.toml",
        Path.home() / ".streamlit" / "secrets.toml",
    ):
        if candidate.is_file():
            try:
                parsed = tomllib.loads(candidate.read_text(encoding="utf-8"))
            except Exception:
                continue
            direct = _normalize_database_url(parsed.get("DATABASE_URL"))
            if direct:
                return direct
            supa = parsed.get("supabase")
            if isinstance(supa, Mapping):
                nested = _normalize_database_url(supa.get("database_url"))
                if nested:
                    return nested

    return None


def _format_postgres_target(dsn: str) -> str:
    """Extract sanitized '<host>:<port>/<dbname>' from a PostgreSQL DSN without credentials."""
    if "://" in dsn:
        parts = urlsplit(dsn)
        host = parts.hostname or "postgres"
        try:
            port = parts.port or 5432
        except ValueError:
            port = 5432
        dbname = parts.path.lstrip("/") or "postgres"
        return f"{host}:{port}/{dbname}"

    host_match = re.search(r"(?:^|\s)host=([^\s]+)", dsn)
    port_match = re.search(r"(?:^|\s)port=([^\s]+)", dsn)
    db_match = re.search(r"(?:^|\s)dbname=([^\s]+)", dsn)
    host = host_match.group(1) if host_match else "postgres"
    port = port_match.group(1) if port_match else "5432"
    dbname = db_match.group(1) if db_match else "postgres"
    return f"{host}:{port}/{dbname}"


def _has_sslmode(dsn: str) -> bool:
    """Return True if the DSN already specifies sslmode."""
    if "://" in dsn:
        query = parse_qs(urlsplit(dsn).query)
        if any(k.lower() == "sslmode" for k in query):
            return True
    return bool(re.search(r"(?:^|\s|&|\?)sslmode\s*=", dsn, re.IGNORECASE))


def get_db_backend_info() -> dict[str, str]:
    """Return active database backend metadata without exposing credentials or secrets."""
    dsn = _resolve_database_url()
    if dsn:
        return {
            "backend": "supabase_postgres",
            "label": "Supabase PostgreSQL (Cloud)",
            "target": _format_postgres_target(dsn),
        }
    return {
        "backend": "sqlite",
        "label": "Local SQLite",
        "target": str(DB_PATH),
    }


def _convert_qmarks_to_percent_s(sql: str, *, escape_percent: bool) -> str:
    """Convert SQLite '?' placeholders outside string/identifier literals to psycopg '%s'."""
    out: list[str] = []
    i = 0
    n = len(sql)
    in_single = False
    in_double = False

    while i < n:
        ch = sql[i]
        if in_single:
            if ch == "'":
                if i + 1 < n and sql[i + 1] == "'":
                    out.append("''")
                    i += 2
                    continue
                in_single = False
            elif ch == "%" and escape_percent:
                out.append("%%")
                i += 1
                continue
            out.append(ch)
            i += 1
        elif in_double:
            if ch == '"':
                if i + 1 < n and sql[i + 1] == '"':
                    out.append('""')
                    i += 2
                    continue
                in_double = False
            elif ch == "%" and escape_percent:
                out.append("%%")
                i += 1
                continue
            out.append(ch)
            i += 1
        else:
            if ch == "'":
                in_single = True
                out.append(ch)
            elif ch == '"':
                in_double = True
                out.append(ch)
            elif ch == "?":
                out.append("%s")
            elif ch == "%" and escape_percent:
                out.append("%%")
            else:
                out.append(ch)
            i += 1

    return "".join(out)


class _DBConnection:
    """Thin dual-backend wrapper normalizing placeholders and RETURNING id across SQLite & Postgres."""

    def __init__(self, raw_conn: Any, backend: str) -> None:
        self._raw = raw_conn
        self.backend = backend

    def execute(self, sql: str, params: Sequence[Any] | None = None) -> Any:
        if self.backend == "supabase_postgres":
            has_params = params is not None
            pg_sql = _convert_qmarks_to_percent_s(sql, escape_percent=has_params)
            if has_params:
                bound = tuple(params) if isinstance(params, list) else params
                return self._raw.execute(pg_sql, bound)
            return self._raw.execute(pg_sql)

        if params is not None:
            bound = tuple(params) if isinstance(params, list) else params
            return self._raw.execute(sql, bound)
        return self._raw.execute(sql)

    def insert_returning_id(self, sql: str, params: Sequence[Any] | None = None) -> int:
        if self.backend == "supabase_postgres":
            stripped = sql.rstrip().rstrip(";")
            if not re.search(r"\bRETURNING\b", stripped, re.IGNORECASE):
                stripped = f"{stripped} RETURNING id"
            cur = self.execute(stripped, params)
            row = cur.fetchone()
            if not row or "id" not in row:
                raise RuntimeError("PostgreSQL INSERT did not return an id row.")
            return int(row["id"])

        cur = self.execute(sql, params)
        return int(cur.lastrowid)

    def executescript(self, sql: str) -> None:
        if self.backend == "supabase_postgres":
            self._raw.execute(sql)
        else:
            self._raw.executescript(sql)

    def commit(self) -> None:
        self._raw.commit()

    def rollback(self) -> None:
        self._raw.rollback()

    def close(self) -> None:
        self._raw.close()


def utc_now_iso() -> str:
    """Return current UTC timestamp in clean ISO-8601 format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ensure_storage_dirs() -> None:
    """Create storage, uploads, and heatmaps directories if missing."""
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    HEATMAPS_DIR.mkdir(parents=True, exist_ok=True)


@contextmanager
def get_connection() -> Iterator[_DBConnection]:
    """Yield a dual-backend connection (Supabase PostgreSQL if configured, else SQLite)."""
    ensure_storage_dirs()
    dsn = _resolve_database_url()
    if dsn:
        connect_kwargs: dict[str, Any] = {
            "row_factory": dict_row,
            "prepare_threshold": None,
            "connect_timeout": 10,
        }
        if not _has_sslmode(dsn):
            connect_kwargs["sslmode"] = "require"
        raw_conn = psycopg.connect(dsn, **connect_kwargs)
        conn = _DBConnection(raw_conn, backend="supabase_postgres")
    else:
        raw_conn = sqlite3.connect(str(DB_PATH), timeout=30.0, check_same_thread=False)
        raw_conn.row_factory = sqlite3.Row
        raw_conn.execute("PRAGMA foreign_keys = ON;")
        conn = _DBConnection(raw_conn, backend="sqlite")

    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _postgres_schema_ddl() -> str:
    """Load Postgres schema DDL from backend/sql/supabase_schema.sql (with embedded fallback)."""
    if SCHEMA_SQL_PATH.is_file():
        return SCHEMA_SQL_PATH.read_text(encoding="utf-8")
    return """
        CREATE TABLE IF NOT EXISTS public.batches (
            id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            batch_name TEXT NOT NULL,
            depot TEXT NOT NULL DEFAULT 'Main Depot',
            inspector TEXT NOT NULL DEFAULT 'Fleet Coordinator',
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS public.inspections (
            id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            batch_id BIGINT NOT NULL REFERENCES public.batches(id) ON DELETE CASCADE,
            filename TEXT NOT NULL,
            vehicle_plate TEXT NOT NULL,
            fleet_group TEXT NOT NULL DEFAULT 'General',
            mileage_km INTEGER NOT NULL DEFAULT 0,
            original_url TEXT NOT NULL,
            heatmap_url TEXT NOT NULL,
            is_damaged BOOLEAN NOT NULL DEFAULT FALSE,
            damage_count INTEGER NOT NULL DEFAULT 0,
            severity_score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
            priority_tier TEXT NOT NULL,
            primary_damage TEXT NOT NULL DEFAULT 'None',
            detected_damages_csv TEXT NOT NULL DEFAULT '',
            is_flagged BOOLEAN NOT NULL DEFAULT FALSE,
            notes TEXT NOT NULL DEFAULT '',
            inspected_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS public.detections (
            id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            inspection_id BIGINT NOT NULL REFERENCES public.inspections(id) ON DELETE CASCADE,
            damage_class TEXT NOT NULL,
            probability DOUBLE PRECISION NOT NULL,
            threshold DOUBLE PRECISION NOT NULL,
            detected BOOLEAN NOT NULL DEFAULT FALSE,
            bbox_x DOUBLE PRECISION NOT NULL DEFAULT 0.0,
            bbox_y DOUBLE PRECISION NOT NULL DEFAULT 0.0,
            bbox_w DOUBLE PRECISION NOT NULL DEFAULT 0.0,
            bbox_h DOUBLE PRECISION NOT NULL DEFAULT 0.0,
            area_pct DOUBLE PRECISION NOT NULL DEFAULT 0.0
        );
        CREATE TABLE IF NOT EXISTS public.dispatches (
            id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            inspection_id BIGINT NOT NULL UNIQUE REFERENCES public.inspections(id) ON DELETE CASCADE,
            assigned_to TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Open',
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS public.dispatch_logs (
            id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            dispatch_id BIGINT REFERENCES public.dispatches(id) ON DELETE CASCADE,
            inspection_id BIGINT NOT NULL REFERENCES public.inspections(id) ON DELETE CASCADE,
            vehicle_plate TEXT NOT NULL,
            priority_tier TEXT NOT NULL,
            event_type TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
    """


def init_db() -> None:
    """Initialize empty schema idempotently for the active backend without seeding sample rows."""
    dsn = _resolve_database_url()
    if dsn:
        target = _format_postgres_target(dsn)
        if target in _PG_INIT_TARGETS:
            return
        with _PG_INIT_LOCK:
            if target in _PG_INIT_TARGETS:
                return
            with get_connection() as conn:
                check = conn.execute(
                    """
                    SELECT
                        to_regclass('public.batches') IS NOT NULL
                        AND to_regclass('public.inspections') IS NOT NULL
                        AND to_regclass('public.detections') IS NOT NULL
                        AND to_regclass('public.dispatches') IS NOT NULL
                        AND to_regclass('public.dispatch_logs') IS NOT NULL
                        AND to_regclass('public.pbi_batches') IS NOT NULL
                        AND to_regclass('public.pbi_inspections') IS NOT NULL
                        AND to_regclass('public.pbi_detections') IS NOT NULL
                        AND to_regclass('public.pbi_dispatches') IS NOT NULL AS ready
                    """
                ).fetchone()
                if not (check and check["ready"]):
                    conn.executescript(_postgres_schema_ddl())
            _PG_INIT_TARGETS.add(target)
        return

    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS batches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                batch_name TEXT NOT NULL,
                depot TEXT NOT NULL DEFAULT 'Main Depot',
                inspector TEXT NOT NULL DEFAULT 'Fleet Coordinator',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS inspections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                batch_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                vehicle_plate TEXT NOT NULL,
                fleet_group TEXT NOT NULL DEFAULT 'General',
                mileage_km INTEGER NOT NULL DEFAULT 0,
                original_url TEXT NOT NULL,
                heatmap_url TEXT NOT NULL,
                is_damaged INTEGER NOT NULL DEFAULT 0,
                damage_count INTEGER NOT NULL DEFAULT 0,
                severity_score REAL NOT NULL DEFAULT 0.0,
                priority_tier TEXT NOT NULL,
                primary_damage TEXT NOT NULL DEFAULT 'None',
                detected_damages_csv TEXT NOT NULL DEFAULT '',
                is_flagged INTEGER NOT NULL DEFAULT 0,
                notes TEXT NOT NULL DEFAULT '',
                inspected_at TEXT NOT NULL,
                FOREIGN KEY (batch_id) REFERENCES batches(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS detections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                inspection_id INTEGER NOT NULL,
                damage_class TEXT NOT NULL,
                probability REAL NOT NULL,
                threshold REAL NOT NULL,
                detected INTEGER NOT NULL DEFAULT 0,
                bbox_x REAL NOT NULL DEFAULT 0.0,
                bbox_y REAL NOT NULL DEFAULT 0.0,
                bbox_w REAL NOT NULL DEFAULT 0.0,
                bbox_h REAL NOT NULL DEFAULT 0.0,
                area_pct REAL NOT NULL DEFAULT 0.0,
                FOREIGN KEY (inspection_id) REFERENCES inspections(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS dispatches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                inspection_id INTEGER NOT NULL UNIQUE,
                assigned_to TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'Open',
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (inspection_id) REFERENCES inspections(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS dispatch_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                dispatch_id INTEGER,
                inspection_id INTEGER NOT NULL,
                vehicle_plate TEXT NOT NULL,
                priority_tier TEXT NOT NULL,
                event_type TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (dispatch_id) REFERENCES dispatches(id) ON DELETE CASCADE,
                FOREIGN KEY (inspection_id) REFERENCES inspections(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_inspections_batch ON inspections(batch_id);
            CREATE INDEX IF NOT EXISTS idx_inspections_priority ON inspections(priority_tier);
            CREATE INDEX IF NOT EXISTS idx_detections_inspection ON detections(inspection_id);
            CREATE INDEX IF NOT EXISTS idx_dispatches_status ON dispatches(status);
            CREATE INDEX IF NOT EXISTS idx_dispatch_logs_dispatch ON dispatch_logs(dispatch_id);
            CREATE INDEX IF NOT EXISTS idx_dispatch_logs_inspection ON dispatch_logs(inspection_id);
            CREATE INDEX IF NOT EXISTS idx_dispatch_logs_created ON dispatch_logs(created_at DESC, id DESC);
            """
        )


def get_db_counts() -> dict[str, int]:
    """Return row counts across core tables for /api/health."""
    with get_connection() as conn:
        counts = {}
        for table in ("batches", "inspections", "detections", "dispatches"):
            row = conn.execute(f"SELECT COUNT(*) AS cnt FROM {table}").fetchone()
            counts[table] = int(row["cnt"]) if row else 0
        return counts


def create_batch(
    conn: _DBConnection,
    batch_name: str,
    depot: str = "Main Depot",
    inspector: str = "Fleet Coordinator",
    created_at: str | None = None,
) -> int:
    """Insert a batch row and return its new id."""
    ts = created_at or utc_now_iso()
    return conn.insert_returning_id(
        "INSERT INTO batches (batch_name, depot, inspector, created_at) VALUES (?, ?, ?, ?)",
        (
            batch_name.strip() or "Inspection Batch",
            depot.strip() or "Main Depot",
            inspector.strip() or "Fleet Coordinator",
            ts,
        ),
    )


def insert_inspection_with_detections(
    conn: _DBConnection,
    *,
    batch_id: int,
    filename: str,
    vehicle_plate: str,
    fleet_group: str,
    mileage_km: int,
    original_url: str,
    heatmap_url: str,
    inference_result: dict[str, Any],
    notes: str = "",
    inspected_at: str | None = None,
) -> tuple[int, int | None]:
    """Insert an inspection, its 6 class detections, and auto-create dispatch/log if flagged."""
    ts = inspected_at or utc_now_iso()
    is_damaged = bool(inference_result["is_damaged"])
    damage_count = int(inference_result["damage_count"])
    severity_score = float(inference_result["severity_score"])
    priority_tier = str(inference_result["priority_tier"])
    primary_damage = str(inference_result["primary_damage"])
    detected_classes: list[str] = list(inference_result["detected_classes"])
    detected_damages_csv = ", ".join(detected_classes)
    is_flagged = bool(inference_result["is_flagged"])

    inspection_id = conn.insert_returning_id(
        """
        INSERT INTO inspections (
            batch_id, filename, vehicle_plate, fleet_group, mileage_km,
            original_url, heatmap_url, is_damaged, damage_count,
            severity_score, priority_tier, primary_damage,
            detected_damages_csv, is_flagged, notes, inspected_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            batch_id,
            filename,
            vehicle_plate,
            fleet_group,
            int(mileage_km),
            original_url,
            heatmap_url,
            is_damaged,
            damage_count,
            severity_score,
            priority_tier,
            primary_damage,
            detected_damages_csv,
            is_flagged,
            notes,
            ts,
        ),
    )

    for det in inference_result["detections"]:
        conn.execute(
            """
            INSERT INTO detections (
                inspection_id, damage_class, probability, threshold, detected,
                bbox_x, bbox_y, bbox_w, bbox_h, area_pct
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                inspection_id,
                str(det["damage_class"]),
                float(det["probability"]),
                float(det["threshold"]),
                bool(det["detected"]),
                float(det["bbox_x"]),
                float(det["bbox_y"]),
                float(det["bbox_w"]),
                float(det["bbox_h"]),
                float(det["area_pct"]),
            ),
        )

    dispatch_id: int | None = None
    if is_flagged:
        dispatch_id = conn.insert_returning_id(
            """
            INSERT INTO dispatches (inspection_id, assigned_to, status, notes, created_at, updated_at)
            VALUES (?, '', 'Open', ?, ?, ?)
            """,
            (
                inspection_id,
                f"Auto-flagged as {priority_tier} priority ({primary_damage}, severity {severity_score}).",
                ts,
                ts,
            ),
        )
        conn.execute(
            """
            INSERT INTO dispatch_logs (
                dispatch_id, inspection_id, vehicle_plate, priority_tier, event_type, message, created_at
            ) VALUES (?, ?, ?, ?, 'AUTO_FLAGGED', ?, ?)
            """,
            (
                dispatch_id,
                inspection_id,
                vehicle_plate,
                priority_tier,
                f"Vehicle {vehicle_plate} auto-flagged ({priority_tier}) for {detected_damages_csv or primary_damage} (severity {severity_score}).",
                ts,
            ),
        )

    return inspection_id, dispatch_id


def _derive_repair_status(priority_tier: str, dispatch_status: str | None) -> str:
    """Compute consistent repair_status for inspections without hiding missing dispatches."""
    if dispatch_status:
        return dispatch_status
    if priority_tier == "No Damage":
        return "Not Required"
    return "Not Dispatched"


def _row_to_detection(row: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "detection_id": int(row["id"]),
        "damage_class": row["damage_class"],
        "probability": round(float(row["probability"]), 4),
        "threshold": round(float(row["threshold"]), 4),
        "detected": bool(row["detected"]),
        "bbox_x": round(float(row["bbox_x"]), 4),
        "bbox_y": round(float(row["bbox_y"]), 4),
        "bbox_w": round(float(row["bbox_w"]), 4),
        "bbox_h": round(float(row["bbox_h"]), 4),
        "area_pct": round(float(row["area_pct"]), 2),
    }


def list_batches() -> list[dict[str, Any]]:
    """Return all batches with aggregate damage counts and average severity."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT
                b.id AS batch_id,
                b.batch_name,
                b.depot,
                b.inspector,
                b.created_at,
                COUNT(i.id) AS total_vehicles,
                COALESCE(SUM(CASE WHEN i.is_damaged THEN 1 ELSE 0 END), 0) AS damaged_count,
                COALESCE(SUM(CASE WHEN i.priority_tier = 'Critical' THEN 1 ELSE 0 END), 0) AS critical_count,
                COALESCE(SUM(CASE WHEN i.priority_tier = 'High' THEN 1 ELSE 0 END), 0) AS high_count,
                COALESCE(AVG(i.severity_score), 0.0) AS avg_severity
            FROM batches b
            LEFT JOIN inspections i ON i.batch_id = b.id
            GROUP BY b.id, b.batch_name, b.depot, b.inspector, b.created_at
            ORDER BY b.created_at DESC, b.id DESC
            """
        ).fetchall()

    return [
        {
            "id": int(r["batch_id"]),
            "batch_id": int(r["batch_id"]),
            "batch_name": r["batch_name"],
            "depot": r["depot"],
            "inspector": r["inspector"],
            "created_at": r["created_at"],
            "total_vehicles": int(r["total_vehicles"]),
            "damaged_count": int(r["damaged_count"]),
            "critical_count": int(r["critical_count"]),
            "high_count": int(r["high_count"]),
            "avg_severity": round(float(r["avg_severity"] or 0.0), 1),
        }
        for r in rows
    ]


def get_batch_by_id(batch_id: int) -> dict[str, Any] | None:
    """Return single batch summary or None."""
    for item in list_batches():
        if item["batch_id"] == batch_id:
            return item
    return None


def _url_to_disk_path(url_path: str) -> Path | None:
    """Resolve a /storage/... URL safely inside STORAGE_DIR."""
    clean = url_path.lstrip("/")
    if not clean.startswith("storage/"):
        return None
    rel = clean[len("storage/"):]
    candidate = (STORAGE_DIR / rel).resolve()
    try:
        candidate.relative_to(STORAGE_DIR.resolve())
    except ValueError:
        return None
    return candidate


def delete_batch(batch_id: int) -> dict[str, Any] | None:
    """Delete a batch, cascade all DB rows, and unlink associated stored files."""
    with get_connection() as conn:
        batch_row = conn.execute("SELECT id, batch_name FROM batches WHERE id = ?", (batch_id,)).fetchone()
        if not batch_row:
            return None

        file_rows = conn.execute(
            "SELECT original_url, heatmap_url FROM inspections WHERE batch_id = ?",
            (batch_id,),
        ).fetchall()

        conn.execute("DELETE FROM batches WHERE id = ?", (batch_id,))

    deleted_files = 0
    for row in file_rows:
        for url in (row["original_url"], row["heatmap_url"]):
            disk_path = _url_to_disk_path(str(url))
            if disk_path and disk_path.exists() and disk_path.is_file():
                try:
                    disk_path.unlink()
                    deleted_files += 1
                except OSError:
                    pass

    return {
        "deleted": True,
        "batch_id": batch_id,
        "batch_name": batch_row["batch_name"],
        "deleted_files": deleted_files,
    }


def list_inspections(
    *,
    batch_id: int | None = None,
    priority: str | None = None,
    damaged_only: bool = False,
    damage_class: str | None = None,
    search: str | None = None,
) -> list[dict[str, Any]]:
    """Return inspections matching filters, each with nested detections and dispatch info."""
    clauses: list[str] = []
    params: list[Any] = []

    if batch_id is not None:
        clauses.append("i.batch_id = ?")
        params.append(batch_id)
    if priority and priority.lower() != "all":
        clauses.append("LOWER(i.priority_tier) = LOWER(?)")
        params.append(priority.strip())
    if damaged_only:
        clauses.append("i.is_damaged")
    if damage_class and damage_class.lower() != "all":
        clauses.append(
            "EXISTS (SELECT 1 FROM detections d2 WHERE d2.inspection_id = i.id AND d2.detected AND LOWER(d2.damage_class) = LOWER(?))"
        )
        params.append(damage_class.strip())
    if search and search.strip():
        like_term = f"%{search.strip()}%"
        clauses.append(
            "(LOWER(i.vehicle_plate) LIKE LOWER(?) OR LOWER(i.filename) LIKE LOWER(?) OR LOWER(i.fleet_group) LIKE LOWER(?))"
        )
        params.extend([like_term, like_term, like_term])

    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""

    with get_connection() as conn:
        rows = conn.execute(
            f"""
            SELECT
                i.*,
                b.batch_name,
                b.depot,
                b.inspector,
                disp.id AS dispatch_id,
                disp.status AS dispatch_status
            FROM inspections i
            JOIN batches b ON b.id = i.batch_id
            LEFT JOIN dispatches disp ON disp.inspection_id = i.id
            {where_sql}
            ORDER BY i.id DESC
            """,
            params,
        ).fetchall()

        if not rows:
            return []

        inspection_ids = [int(r["id"]) for r in rows]
        placeholders = ",".join("?" for _ in inspection_ids)
        det_rows = conn.execute(
            f"SELECT * FROM detections WHERE inspection_id IN ({placeholders}) ORDER BY id ASC",
            inspection_ids,
        ).fetchall()

    dets_by_insp: dict[int, list[dict[str, Any]]] = {iid: [] for iid in inspection_ids}
    for d in det_rows:
        dets_by_insp[int(d["inspection_id"])].append(_row_to_detection(d))

    results: list[dict[str, Any]] = []
    for r in rows:
        iid = int(r["id"])
        detected_list = [
            x.strip() for x in str(r["detected_damages_csv"]).split(",") if x.strip()
        ]
        results.append(
            {
                "id": iid,
                "inspection_id": iid,
                "batch_id": int(r["batch_id"]),
                "batch_name": r["batch_name"],
                "depot": r["depot"],
                "inspector": r["inspector"],
                "filename": r["filename"],
                "vehicle_plate": r["vehicle_plate"],
                "fleet_group": r["fleet_group"],
                "mileage_km": int(r["mileage_km"]),
                "original_url": r["original_url"],
                "heatmap_url": r["heatmap_url"],
                "is_damaged": bool(r["is_damaged"]),
                "damage_count": int(r["damage_count"]),
                "severity_score": float(r["severity_score"]),
                "priority_tier": r["priority_tier"],
                "primary_damage": r["primary_damage"],
                "detected_damages": detected_list,
                "detected_damages_csv": r["detected_damages_csv"],
                "is_flagged": bool(r["is_flagged"]),
                "repair_status": _derive_repair_status(r["priority_tier"], r["dispatch_status"]),
                "dispatch_id": int(r["dispatch_id"]) if r["dispatch_id"] is not None else None,
                "notes": r["notes"],
                "inspected_at": r["inspected_at"],
                "detections": dets_by_insp.get(iid, []),
            }
        )
    return results


def get_inspection_detail(inspection_id: int) -> dict[str, Any] | None:
    """Return single inspection with detections and linked dispatch dict or None."""
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT
                i.*,
                b.batch_name,
                b.depot,
                b.inspector
            FROM inspections i
            JOIN batches b ON b.id = i.batch_id
            WHERE i.id = ?
            """,
            (inspection_id,),
        ).fetchone()
        if not row:
            return None

        det_rows = conn.execute(
            "SELECT * FROM detections WHERE inspection_id = ? ORDER BY id ASC",
            (inspection_id,),
        ).fetchall()

        disp_row = conn.execute(
            "SELECT * FROM dispatches WHERE inspection_id = ?",
            (inspection_id,),
        ).fetchone()

    detected_list = [
        x.strip() for x in str(row["detected_damages_csv"]).split(",") if x.strip()
    ]
    dispatch_obj = None
    if disp_row:
        dispatch_obj = {
            "id": int(disp_row["id"]),
            "dispatch_id": int(disp_row["id"]),
            "inspection_id": int(disp_row["inspection_id"]),
            "assigned_to": disp_row["assigned_to"],
            "status": disp_row["status"],
            "notes": disp_row["notes"],
            "created_at": disp_row["created_at"],
            "updated_at": disp_row["updated_at"],
        }

    return {
        "id": int(row["id"]),
        "inspection_id": int(row["id"]),
        "batch_id": int(row["batch_id"]),
        "batch_name": row["batch_name"],
        "depot": row["depot"],
        "inspector": row["inspector"],
        "filename": row["filename"],
        "vehicle_plate": row["vehicle_plate"],
        "fleet_group": row["fleet_group"],
        "mileage_km": int(row["mileage_km"]),
        "original_url": row["original_url"],
        "heatmap_url": row["heatmap_url"],
        "is_damaged": bool(row["is_damaged"]),
        "damage_count": int(row["damage_count"]),
        "severity_score": float(row["severity_score"]),
        "priority_tier": row["priority_tier"],
        "primary_damage": row["primary_damage"],
        "detected_damages": detected_list,
        "detected_damages_csv": row["detected_damages_csv"],
        "is_flagged": bool(row["is_flagged"]),
        "repair_status": _derive_repair_status(
            row["priority_tier"], disp_row["status"] if disp_row else None
        ),
        "dispatch_id": int(disp_row["id"]) if disp_row else None,
        "dispatch": dispatch_obj,
        "notes": row["notes"],
        "inspected_at": row["inspected_at"],
        "detections": [_row_to_detection(d) for d in det_rows],
    }


def update_inspection(
    inspection_id: int,
    *,
    vehicle_plate: str | None = None,
    fleet_group: str | None = None,
    mileage_km: int | None = None,
    notes: str | None = None,
) -> dict[str, Any] | None:
    """Patch mutable metadata fields on an inspection and return updated detail."""
    updates: list[str] = []
    params: list[Any] = []

    if vehicle_plate is not None:
        updates.append("vehicle_plate = ?")
        params.append(vehicle_plate.strip() or "UNKNOWN")
    if fleet_group is not None:
        updates.append("fleet_group = ?")
        params.append(fleet_group.strip() or "General")
    if mileage_km is not None:
        updates.append("mileage_km = ?")
        params.append(max(0, int(mileage_km)))
    if notes is not None:
        updates.append("notes = ?")
        params.append(notes)

    if updates:
        with get_connection() as conn:
            existing = conn.execute("SELECT id FROM inspections WHERE id = ?", (inspection_id,)).fetchone()
            if not existing:
                return None
            params.append(inspection_id)
            conn.execute(
                f"UPDATE inspections SET {', '.join(updates)} WHERE id = ?",
                params,
            )

    return get_inspection_detail(inspection_id)


def list_dispatches(
    *,
    status: str | None = None,
    priority: str | None = None,
) -> list[dict[str, Any]]:
    """Return repair dispatches joined with inspection and batch fields, priority-sorted."""
    clauses: list[str] = []
    params: list[Any] = []

    if status and status.lower() != "all":
        clauses.append("LOWER(d.status) = LOWER(?)")
        params.append(status.strip())
    if priority and priority.lower() != "all":
        clauses.append("LOWER(i.priority_tier) = LOWER(?)")
        params.append(priority.strip())

    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""

    with get_connection() as conn:
        rows = conn.execute(
            f"""
            SELECT
                d.id AS dispatch_id,
                d.inspection_id,
                d.assigned_to,
                d.status,
                d.notes,
                d.created_at,
                d.updated_at,
                i.batch_id,
                i.vehicle_plate,
                i.fleet_group,
                i.mileage_km,
                i.severity_score,
                i.priority_tier,
                i.primary_damage,
                i.detected_damages_csv,
                i.heatmap_url,
                i.original_url,
                b.depot,
                b.batch_name
            FROM dispatches d
            JOIN inspections i ON i.id = d.inspection_id
            JOIN batches b ON b.id = i.batch_id
            {where_sql}
            ORDER BY
                CASE i.priority_tier
                    WHEN 'Critical' THEN 1
                    WHEN 'High' THEN 2
                    WHEN 'Medium' THEN 3
                    WHEN 'Low' THEN 4
                    ELSE 5
                END ASC,
                i.severity_score DESC,
                d.id DESC
            """,
            params,
        ).fetchall()

    results: list[dict[str, Any]] = []
    for r in rows:
        detected_list = [
            x.strip() for x in str(r["detected_damages_csv"]).split(",") if x.strip()
        ]
        results.append(
            {
                "id": int(r["dispatch_id"]),
                "dispatch_id": int(r["dispatch_id"]),
                "inspection_id": int(r["inspection_id"]),
                "batch_id": int(r["batch_id"]),
                "batch_name": r["batch_name"],
                "vehicle_plate": r["vehicle_plate"],
                "fleet_group": r["fleet_group"],
                "mileage_km": int(r["mileage_km"]),
                "depot": r["depot"],
                "priority_tier": r["priority_tier"],
                "severity_score": float(r["severity_score"]),
                "primary_damage": r["primary_damage"],
                "detected_damages": detected_list,
                "detected_damages_csv": r["detected_damages_csv"],
                "heatmap_url": r["heatmap_url"],
                "original_url": r["original_url"],
                "assigned_to": r["assigned_to"],
                "status": r["status"],
                "notes": r["notes"],
                "created_at": r["created_at"],
                "updated_at": r["updated_at"],
            }
        )
    return results


def _get_dispatch_joined(conn: _DBConnection, dispatch_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT
            d.id AS dispatch_id,
            d.inspection_id,
            d.assigned_to,
            d.status,
            d.notes,
            d.created_at,
            d.updated_at,
            i.batch_id,
            i.vehicle_plate,
            i.fleet_group,
            i.mileage_km,
            i.severity_score,
            i.priority_tier,
            i.primary_damage,
            i.detected_damages_csv,
            i.heatmap_url,
            i.original_url,
            b.depot,
            b.batch_name
        FROM dispatches d
        JOIN inspections i ON i.id = d.inspection_id
        JOIN batches b ON b.id = i.batch_id
        WHERE d.id = ?
        """,
        (dispatch_id,),
    ).fetchone()
    if not row:
        return None
    detected_list = [
        x.strip() for x in str(row["detected_damages_csv"]).split(",") if x.strip()
    ]
    return {
        "id": int(row["dispatch_id"]),
        "dispatch_id": int(row["dispatch_id"]),
        "inspection_id": int(row["inspection_id"]),
        "batch_id": int(row["batch_id"]),
        "batch_name": row["batch_name"],
        "vehicle_plate": row["vehicle_plate"],
        "fleet_group": row["fleet_group"],
        "mileage_km": int(row["mileage_km"]),
        "depot": row["depot"],
        "priority_tier": row["priority_tier"],
        "severity_score": float(row["severity_score"]),
        "primary_damage": row["primary_damage"],
        "detected_damages": detected_list,
        "detected_damages_csv": row["detected_damages_csv"],
        "heatmap_url": row["heatmap_url"],
        "original_url": row["original_url"],
        "assigned_to": row["assigned_to"],
        "status": row["status"],
        "notes": row["notes"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def create_dispatch(
    *,
    inspection_id: int,
    assigned_to: str = "",
    notes: str = "",
) -> tuple[dict[str, Any] | None, str | None]:
    """Create a repair dispatch for an inspection (or return error string)."""
    ts = utc_now_iso()
    with get_connection() as conn:
        insp = conn.execute(
            "SELECT id, vehicle_plate, priority_tier, primary_damage, severity_score FROM inspections WHERE id = ?",
            (inspection_id,),
        ).fetchone()
        if not insp:
            return None, "Inspection not found"

        existing = conn.execute(
            "SELECT id FROM dispatches WHERE inspection_id = ?",
            (inspection_id,),
        ).fetchone()
        if existing:
            return _get_dispatch_joined(conn, int(existing["id"])), "Dispatch already exists for this inspection"

        status = "Assigned" if assigned_to.strip() else "Open"
        dispatch_id = conn.insert_returning_id(
            """
            INSERT INTO dispatches (inspection_id, assigned_to, status, notes, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (inspection_id, assigned_to.strip(), status, notes.strip(), ts, ts),
        )
        assignee_msg = f" assigned to {assigned_to.strip()}" if assigned_to.strip() else ""
        conn.execute(
            """
            INSERT INTO dispatch_logs (
                dispatch_id, inspection_id, vehicle_plate, priority_tier, event_type, message, created_at
            ) VALUES (?, ?, ?, ?, 'DISPATCH_CREATED', ?, ?)
            """,
            (
                dispatch_id,
                inspection_id,
                insp["vehicle_plate"],
                insp["priority_tier"],
                f"Repair dispatch #{dispatch_id} created for {insp['vehicle_plate']}{assignee_msg}.",
                ts,
            ),
        )
        return _get_dispatch_joined(conn, dispatch_id), None


def update_dispatch(
    dispatch_id: int,
    *,
    status: str | None = None,
    assigned_to: str | None = None,
    notes: str | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    """Update a dispatch and record an audit notification in dispatch_logs."""
    if status is not None and status not in ALLOWED_DISPATCH_STATUSES:
        return None, f"Invalid status '{status}'. Allowed: {', '.join(ALLOWED_DISPATCH_STATUSES)}"

    ts = utc_now_iso()
    with get_connection() as conn:
        current = conn.execute(
            """
            SELECT d.*, i.vehicle_plate, i.priority_tier
            FROM dispatches d
            JOIN inspections i ON i.id = d.inspection_id
            WHERE d.id = ?
            """,
            (dispatch_id,),
        ).fetchone()
        if not current:
            return None, "Dispatch not found"

        new_status = status if status is not None else current["status"]
        new_assigned = assigned_to.strip() if assigned_to is not None else current["assigned_to"]
        new_notes = notes if notes is not None else current["notes"]

        conn.execute(
            """
            UPDATE dispatches
            SET status = ?, assigned_to = ?, notes = ?, updated_at = ?
            WHERE id = ?
            """,
            (new_status, new_assigned, new_notes, ts, dispatch_id),
        )

        changes: list[str] = []
        if new_status != current["status"]:
            changes.append(f"status {current['status']} -> {new_status}")
        if new_assigned != current["assigned_to"]:
            changes.append(f"assigned to {new_assigned or 'Unassigned'}")
        if new_notes != current["notes"] and not changes:
            changes.append("notes updated")

        event_type = "STATUS_UPDATED" if new_status != current["status"] else "DISPATCH_UPDATED"
        msg = (
            f"Dispatch #{dispatch_id} ({current['vehicle_plate']}): {', '.join(changes)}."
            if changes
            else f"Dispatch #{dispatch_id} ({current['vehicle_plate']}) saved."
        )

        conn.execute(
            """
            INSERT INTO dispatch_logs (
                dispatch_id, inspection_id, vehicle_plate, priority_tier, event_type, message, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                dispatch_id,
                int(current["inspection_id"]),
                current["vehicle_plate"],
                current["priority_tier"],
                event_type,
                msg,
                ts,
            ),
        )
        return _get_dispatch_joined(conn, dispatch_id), None


def list_notifications(limit: int = 50) -> list[dict[str, Any]]:
    """Return latest dispatch log notifications."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, dispatch_id, inspection_id, vehicle_plate, priority_tier, event_type, message, created_at
            FROM dispatch_logs
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    return [
        {
            "id": int(r["id"]),
            "dispatch_id": int(r["dispatch_id"]) if r["dispatch_id"] is not None else None,
            "inspection_id": int(r["inspection_id"]),
            "vehicle_plate": r["vehicle_plate"],
            "priority_tier": r["priority_tier"],
            "event_type": r["event_type"],
            "message": r["message"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Power BI Exact-Schema Endpoints
# ---------------------------------------------------------------------------


def powerbi_batches() -> list[dict[str, Any]]:
    """Exact columns for Power BI Batches table."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT
                b.id AS batch_id,
                b.batch_name,
                b.depot,
                b.inspector,
                b.created_at,
                COUNT(i.id) AS vehicle_count,
                COALESCE(SUM(CASE WHEN i.is_damaged THEN 1 ELSE 0 END), 0) AS damaged_count,
                COALESCE(AVG(i.severity_score), 0.0) AS avg_severity
            FROM batches b
            LEFT JOIN inspections i ON i.batch_id = b.id
            GROUP BY b.id, b.batch_name, b.depot, b.inspector, b.created_at
            ORDER BY b.id DESC
            """
        ).fetchall()

    return [
        {
            "batch_id": int(r["batch_id"]),
            "batch_name": str(r["batch_name"]),
            "depot": str(r["depot"]),
            "inspector": str(r["inspector"]),
            "created_at": str(r["created_at"]),
            "vehicle_count": int(r["vehicle_count"]),
            "damaged_count": int(r["damaged_count"]),
            "avg_severity": round(float(r["avg_severity"] or 0.0), 1),
        }
        for r in rows
    ]


def powerbi_inspections() -> list[dict[str, Any]]:
    """Exact columns for Power BI Inspections table."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT
                i.id AS inspection_id,
                i.batch_id,
                b.batch_name,
                b.depot,
                i.vehicle_plate,
                i.fleet_group,
                i.mileage_km,
                i.filename,
                i.is_damaged,
                i.damage_count,
                i.severity_score,
                i.priority_tier,
                i.primary_damage,
                i.detected_damages_csv,
                i.is_flagged,
                disp.status AS dispatch_status,
                i.inspected_at
            FROM inspections i
            JOIN batches b ON b.id = i.batch_id
            LEFT JOIN dispatches disp ON disp.inspection_id = i.id
            ORDER BY i.id DESC
            """
        ).fetchall()

    return [
        {
            "inspection_id": int(r["inspection_id"]),
            "batch_id": int(r["batch_id"]),
            "batch_name": str(r["batch_name"]),
            "depot": str(r["depot"]),
            "vehicle_plate": str(r["vehicle_plate"]),
            "fleet_group": str(r["fleet_group"]),
            "mileage_km": int(r["mileage_km"]),
            "filename": str(r["filename"]),
            "is_damaged": bool(r["is_damaged"]),
            "damage_count": int(r["damage_count"]),
            "severity_score": float(r["severity_score"]),
            "priority_tier": str(r["priority_tier"]),
            "primary_damage": str(r["primary_damage"]),
            "detected_damages_csv": str(r["detected_damages_csv"]),
            "is_flagged": bool(r["is_flagged"]),
            "repair_status": _derive_repair_status(str(r["priority_tier"]), r["dispatch_status"]),
            "inspected_at": str(r["inspected_at"]),
        }
        for r in rows
    ]


def powerbi_detections() -> list[dict[str, Any]]:
    """Exact columns for Power BI DamageDetections table."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT
                d.id AS detection_id,
                d.inspection_id,
                i.batch_id,
                i.vehicle_plate,
                d.damage_class,
                d.probability,
                d.threshold,
                d.detected,
                d.bbox_x,
                d.bbox_y,
                d.bbox_w,
                d.bbox_h,
                d.area_pct
            FROM detections d
            JOIN inspections i ON i.id = d.inspection_id
            ORDER BY d.id ASC
            """
        ).fetchall()

    return [
        {
            "detection_id": int(r["detection_id"]),
            "inspection_id": int(r["inspection_id"]),
            "batch_id": int(r["batch_id"]),
            "vehicle_plate": str(r["vehicle_plate"]),
            "damage_class": str(r["damage_class"]),
            "probability": round(float(r["probability"]), 4),
            "threshold": round(float(r["threshold"]), 4),
            "detected": bool(r["detected"]),
            "bbox_x": round(float(r["bbox_x"]), 4),
            "bbox_y": round(float(r["bbox_y"]), 4),
            "bbox_w": round(float(r["bbox_w"]), 4),
            "bbox_h": round(float(r["bbox_h"]), 4),
            "area_pct": round(float(r["area_pct"]), 2),
        }
        for r in rows
    ]


def powerbi_dispatches() -> list[dict[str, Any]]:
    """Exact columns for Power BI RepairDispatches table."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT
                d.id AS dispatch_id,
                d.inspection_id,
                i.batch_id,
                i.vehicle_plate,
                i.fleet_group,
                b.depot,
                i.priority_tier,
                i.severity_score,
                i.primary_damage,
                d.assigned_to,
                d.status AS dispatch_status,
                d.created_at,
                d.updated_at,
                d.notes
            FROM dispatches d
            JOIN inspections i ON i.id = d.inspection_id
            JOIN batches b ON b.id = i.batch_id
            ORDER BY d.id DESC
            """
        ).fetchall()

    return [
        {
            "dispatch_id": int(r["dispatch_id"]),
            "inspection_id": int(r["inspection_id"]),
            "batch_id": int(r["batch_id"]),
            "vehicle_plate": str(r["vehicle_plate"]),
            "fleet_group": str(r["fleet_group"]),
            "depot": str(r["depot"]),
            "priority_tier": str(r["priority_tier"]),
            "severity_score": float(r["severity_score"]),
            "primary_damage": str(r["primary_damage"]),
            "assigned_to": str(r["assigned_to"]),
            "dispatch_status": str(r["dispatch_status"]),
            "created_at": str(r["created_at"]),
            "updated_at": str(r["updated_at"]),
            "notes": str(r["notes"]),
        }
        for r in rows
    ]


def powerbi_summary(classes: list[str]) -> dict[str, Any]:
    """Return executive summary KPIs and per-class distribution."""
    with get_connection() as conn:
        total_batches_row = conn.execute("SELECT COUNT(*) AS cnt FROM batches").fetchone()
        total_batches = int(total_batches_row["cnt"]) if total_batches_row else 0

        insp_row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_vehicles,
                COALESCE(SUM(CASE WHEN is_damaged THEN 1 ELSE 0 END), 0) AS damaged_vehicles,
                COALESCE(SUM(CASE WHEN NOT is_damaged THEN 1 ELSE 0 END), 0) AS healthy_vehicles,
                COALESCE(SUM(CASE WHEN priority_tier = 'Critical' THEN 1 ELSE 0 END), 0) AS critical_count,
                COALESCE(SUM(CASE WHEN priority_tier = 'High' THEN 1 ELSE 0 END), 0) AS high_count,
                COALESCE(SUM(CASE WHEN priority_tier = 'Medium' THEN 1 ELSE 0 END), 0) AS medium_count,
                COALESCE(SUM(CASE WHEN priority_tier = 'Low' THEN 1 ELSE 0 END), 0) AS low_count,
                COALESCE(AVG(severity_score), 0.0) AS avg_severity
            FROM inspections
            """
        ).fetchone()

        open_disp_row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM dispatches WHERE status <> 'Resolved'"
        ).fetchone()
        open_dispatches = int(open_disp_row["cnt"]) if open_disp_row else 0

        dist_rows = conn.execute(
            """
            SELECT
                damage_class,
                COALESCE(SUM(CASE WHEN detected THEN 1 ELSE 0 END), 0) AS count,
                COALESCE(AVG(probability), 0.0) AS avg_probability
            FROM detections
            GROUP BY damage_class
            """
        ).fetchall()

    total_vehicles = int(insp_row["total_vehicles"]) if insp_row else 0
    damaged_vehicles = int(insp_row["damaged_vehicles"]) if insp_row else 0
    healthy_vehicles = int(insp_row["healthy_vehicles"]) if insp_row else 0
    damage_rate_pct = round((damaged_vehicles / total_vehicles) * 100.0, 1) if total_vehicles > 0 else 0.0
    avg_severity = round(float(insp_row["avg_severity"] or 0.0), 1) if insp_row else 0.0

    dist_map = {
        r["damage_class"]: {
            "damage_class": str(r["damage_class"]),
            "count": int(r["count"]),
            "avg_probability": round(float(r["avg_probability"] or 0.0), 4),
        }
        for r in dist_rows
    }
    damage_distribution = [
        dist_map.get(cls, {"damage_class": cls, "count": 0, "avg_probability": 0.0})
        for cls in classes
    ]

    return {
        "total_batches": total_batches,
        "total_vehicles": total_vehicles,
        "damaged_vehicles": damaged_vehicles,
        "healthy_vehicles": healthy_vehicles,
        "damage_rate_pct": damage_rate_pct,
        "critical_count": int(insp_row["critical_count"]) if insp_row else 0,
        "high_count": int(insp_row["high_count"]) if insp_row else 0,
        "medium_count": int(insp_row["medium_count"]) if insp_row else 0,
        "low_count": int(insp_row["low_count"]) if insp_row else 0,
        "open_dispatches": open_dispatches,
        "avg_severity": avg_severity,
        "damage_distribution": damage_distribution,
    }

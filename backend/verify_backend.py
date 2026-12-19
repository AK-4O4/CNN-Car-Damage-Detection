"""End-to-end verification suite for the Fleet Vehicle Damage Inspection backend."""

from __future__ import annotations

import csv
import io
import json
import socket
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
import requests
from openpyxl import load_workbook
from PIL import Image

from app import database, demo_generator, model_engine


def assert_exact_keys(record: dict, expected_keys: list[str], label: str) -> None:
    actual = list(record.keys())
    if set(actual) != set(expected_keys):
        raise AssertionError(
            f"{label} keys mismatch.\nExpected: {expected_keys}\nActual:   {actual}"
        )


def pick_free_port(preferred: int = 8000) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(("127.0.0.1", preferred)) != 0:
            return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def wait_for_server(base_url: str, timeout_s: float = 45.0) -> None:
    deadline = time.time() + timeout_s
    last_err = None
    while time.time() < deadline:
        try:
            r = requests.get(f"{base_url}/api/health", timeout=2.0)
            if r.status_code == 200:
                return
        except Exception as exc:
            last_err = exc
        time.sleep(0.5)
    raise RuntimeError(f"Live uvicorn server did not become healthy within {timeout_s}s: {last_err}")


def main() -> None:
    # Ensure starting from clean empty DB & clean storage
    database.init_db()
    initial_counts = database.get_db_counts()
    if any(v != 0 for v in initial_counts.values()):
        print(f"Pre-existing DB counts detected ({initial_counts}); deleting existing batches for clean verification...")
        for b in database.list_batches():
            database.delete_batch(b["batch_id"])
    for folder in (database.UPLOADS_DIR, database.HEATMAPS_DIR):
        for stray in folder.glob("*"):
            stray.unlink(missing_ok=True)

    # 1. Verify model load + deterministic inference + Grad-CAM + bbox
    engine = model_engine.get_engine()
    assert engine.model_loaded is True, "Model failed to load"
    assert engine.classes == [
        "crack",
        "dent",
        "glass_shatter",
        "lamp_broken",
        "scratch",
        "tire_flat",
    ]
    layer_names = [l.name for l in engine.inference_model.layers]
    for bad in ("random_flip", "random_rotation", "random_contrast"):
        assert bad not in layer_names, f"Non-deterministic layer {bad} remained in inference_model!"

    sample_imgs = demo_generator.generate_sample_vehicles()
    arr_batch = engine.preprocess_pil(sample_imgs[0]["image"])
    assert arr_batch.dtype == np.float32
    assert arr_batch.shape == (1, 224, 224, 3)
    assert float(arr_batch.max()) > 1.0, "Input should stay in [0, 255] before internal rescaling layer"

    logits_1 = engine.predict_logits(arr_batch)
    logits_2 = engine.predict_logits(arr_batch)
    max_abs_diff = float(np.max(np.abs(logits_1 - logits_2)))
    assert max_abs_diff == 0.0, f"Non-deterministic inference detected: max_abs_diff={max_abs_diff}"
    print(f"[PASS] Deterministic inference verified: max_abs_diff={max_abs_diff}")

    # Direct Grad-CAM test (and cleanup temp PNG)
    temp_hm_name = "_verify_temp_gradcam.png"
    direct_res = engine.analyze_image(sample_imgs[0]["image"], heatmap_filename=temp_hm_name)
    temp_hm_path = database.HEATMAPS_DIR / temp_hm_name
    assert temp_hm_path.exists(), "Grad-CAM heatmap PNG was not written"
    temp_hm_path.unlink(missing_ok=True)
    print(
        f"[PASS] Direct Grad-CAM test passed (priority={direct_res['priority_tier']}, "
        f"score={direct_res['severity_score']}, detected={direct_res['detected_classes']})"
    )

    # 2. Live HTTP verification against real uvicorn server
    port = pick_free_port(8000)
    base_url = f"http://127.0.0.1:{port}"
    backend_dir = Path(__file__).resolve().parent
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(backend_dir),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
    )

    try:
        wait_for_server(base_url, timeout_s=45.0)
        print(f"[PASS] Live uvicorn started on {base_url}")

        # Health + CORS check on empty DB (including fallback ports 3001/3002)
        for origin in ("http://localhost:3000", "http://localhost:3001", "http://localhost:3002"):
            r_health = requests.get(
                f"{base_url}/api/health",
                headers={"Origin": origin},
                timeout=10.0,
            )
            assert r_health.status_code == 200, r_health.text
            assert r_health.headers.get("access-control-allow-origin") == origin, (
                f"Expected CORS allow-origin={origin}, got {r_health.headers.get('access-control-allow-origin')}"
            )
        health = r_health.json()
        assert health["model_loaded"] is True
        assert health["db_counts"] == {
            "batches": 0,
            "inspections": 0,
            "detections": 0,
            "dispatches": 0,
        }, health["db_counts"]
        print("[PASS] GET /api/health returned model_loaded=True, CORS header, and empty db_counts")

        # Empty Power BI endpoints
        for ep in ("batches", "inspections", "detections", "dispatches"):
            r_pbi = requests.get(f"{base_url}/api/powerbi/{ep}", timeout=10.0)
            assert r_pbi.status_code == 200
            assert r_pbi.json() == [], f"/api/powerbi/{ep} expected [] when empty"
        r_sum_empty = requests.get(f"{base_url}/api/powerbi/summary", timeout=10.0)
        assert r_sum_empty.status_code == 200
        assert r_sum_empty.json()["total_vehicles"] == 0
        print("[PASS] Empty Power BI endpoints return [] cleanly")

        # Seed sample verification batch (6 synthetic vehicles through real CNN + Grad-CAM)
        r_seed = requests.post(f"{base_url}/api/demo/seed-sample-batch", timeout=60.0)
        assert r_seed.status_code == 200, r_seed.text
        seed_data = r_seed.json()
        seed_batch_id = seed_data["batch"]["batch_id"]
        assert len(seed_data["inspections"]) == 6
        print(
            f"[PASS] POST /api/demo/seed-sample-batch created batch_id={seed_batch_id}, "
            f"inspections=6, dispatches_created={seed_data['dispatches_created']}"
        )
        for insp in seed_data["inspections"]:
            print(
                f"   - {insp['vehicle_plate']} ({insp['fleet_group']}): "
                f"priority={insp['priority_tier']}, score={insp['severity_score']}, "
                f"primary={insp['primary_damage']}, detected={insp['detected_damages']}"
            )
            r_orig = requests.get(f"{base_url}{insp['original_url']}", timeout=10.0)
            assert r_orig.status_code == 200
            r_hm = requests.get(f"{base_url}{insp['heatmap_url']}", timeout=10.0)
            assert r_hm.status_code == 200
            hm_img = Image.open(io.BytesIO(r_hm.content))
            assert hm_img.size[0] > 0 and hm_img.size[1] > 0
            for det in insp["detections"]:
                if det["detected"]:
                    assert 0.0 <= det["bbox_x"] <= 1.0 and 0.0 <= det["bbox_y"] <= 1.0
                    assert det["bbox_w"] > 0.0 and det["bbox_h"] > 0.0
                    assert 0.0 < det["area_pct"] <= 100.0

        # Test ZIP + direct image multipart upload on /api/batches/analyze
        zip_buf = io.BytesIO()
        with zipfile.ZipFile(zip_buf, "w") as zf:
            img_bytes_1 = io.BytesIO()
            sample_imgs[0]["image"].save(img_bytes_1, format="PNG")
            zf.writestr("zip_vehicle_1.png", img_bytes_1.getvalue())
        zip_buf.seek(0)

        direct_buf = io.BytesIO()
        sample_imgs[2]["image"].save(direct_buf, format="JPEG")
        direct_buf.seek(0)

        meta_payload = json.dumps(
            [
                {
                    "filename": "zip_vehicle_1.png",
                    "vehicle_plate": "ZIP-901",
                    "fleet_group": "Delivery Van",
                    "mileage_km": 41200,
                },
                {
                    "filename": "direct_sedan.jpg",
                    "vehicle_plate": "DIR-902",
                    "fleet_group": "Sedan",
                    "mileage_km": 19500,
                },
            ]
        )
        r_analyze = requests.post(
            f"{base_url}/api/batches/analyze",
            data={
                "batch_name": "Upload Test Batch",
                "depot": "North Yard",
                "inspector": "QA Bot",
                "metadata_json": meta_payload,
            },
            files=[
                ("files", ("archive.zip", zip_buf.getvalue(), "application/zip")),
                ("files", ("direct_sedan.jpg", direct_buf.getvalue(), "image/jpeg")),
            ],
            timeout=60.0,
        )
        assert r_analyze.status_code == 200, r_analyze.text
        analyze_data = r_analyze.json()
        upload_batch_id = analyze_data["batch"]["batch_id"]
        assert len(analyze_data["inspections"]) == 2
        plates = {i["vehicle_plate"] for i in analyze_data["inspections"]}
        assert plates == {"ZIP-901", "DIR-902"}, plates
        print(f"[PASS] POST /api/batches/analyze (ZIP + JPG) created batch_id={upload_batch_id}")

        # Test GET/PATCH /api/inspections
        r_filtered = requests.get(f"{base_url}/api/inspections?batch_id=&search=ZIP", timeout=10.0)
        assert r_filtered.status_code == 200 and len(r_filtered.json()) == 1

        first_insp_id = analyze_data["inspections"][0]["inspection_id"]
        r_detail = requests.get(f"{base_url}/api/inspections/{first_insp_id}", timeout=10.0)
        assert r_detail.status_code == 200 and "dispatch" in r_detail.json()

        r_patch_insp = requests.patch(
            f"{base_url}/api/inspections/{first_insp_id}",
            json={"notes": "Verified by QA", "mileage_km": 41250},
            timeout=10.0,
        )
        assert r_patch_insp.status_code == 200
        assert r_patch_insp.json()["notes"] == "Verified by QA"
        assert r_patch_insp.json()["mileage_km"] == 41250
        print("[PASS] GET/PATCH /api/inspections/{id} and filters verified")

        # Test dispatches create/update/notifications
        all_dispatches = requests.get(f"{base_url}/api/dispatches", timeout=10.0).json()
        if not all_dispatches:
            r_disp = requests.post(
                f"{base_url}/api/dispatches",
                json={"inspection_id": first_insp_id, "assigned_to": "Tech Alex", "notes": "Check bumper"},
                timeout=10.0,
            )
            assert r_disp.status_code == 200, r_disp.text
            disp_id = r_disp.json()["dispatch_id"]
        else:
            disp_id = all_dispatches[0]["dispatch_id"]

        r_patch_disp = requests.patch(
            f"{base_url}/api/dispatches/{disp_id}",
            json={"status": "In Repair", "assigned_to": "Mechanic Sam", "notes": "Parts ordered"},
            timeout=10.0,
        )
        assert r_patch_disp.status_code == 200, r_patch_disp.text
        assert r_patch_disp.json()["status"] == "In Repair"

        notifs = requests.get(f"{base_url}/api/notifications", timeout=10.0).json()
        assert len(notifs) >= 1
        print(f"[PASS] Dispatches & Notifications verified (dispatch_id={disp_id}, logs={len(notifs)})")

        # Verify Power BI populated schemas exactly
        pbi_batches = requests.get(f"{base_url}/api/powerbi/batches", timeout=10.0).json()
        pbi_inspections = requests.get(f"{base_url}/api/powerbi/inspections", timeout=10.0).json()
        pbi_detections = requests.get(f"{base_url}/api/powerbi/detections", timeout=10.0).json()
        pbi_dispatches = requests.get(f"{base_url}/api/powerbi/dispatches", timeout=10.0).json()
        pbi_summary = requests.get(f"{base_url}/api/powerbi/summary", timeout=10.0).json()

        assert_exact_keys(
            pbi_batches[0],
            ["batch_id", "batch_name", "depot", "inspector", "created_at", "vehicle_count", "damaged_count", "avg_severity"],
            "PowerBI Batches",
        )
        assert_exact_keys(
            pbi_inspections[0],
            [
                "inspection_id", "batch_id", "batch_name", "depot", "vehicle_plate",
                "fleet_group", "mileage_km", "filename", "is_damaged", "damage_count",
                "severity_score", "priority_tier", "primary_damage", "detected_damages_csv",
                "is_flagged", "repair_status", "inspected_at",
            ],
            "PowerBI Inspections",
        )
        assert_exact_keys(
            pbi_detections[0],
            [
                "detection_id", "inspection_id", "batch_id", "vehicle_plate", "damage_class",
                "probability", "threshold", "detected", "bbox_x", "bbox_y", "bbox_w",
                "bbox_h", "area_pct",
            ],
            "PowerBI Detections",
        )
        assert_exact_keys(
            pbi_dispatches[0],
            [
                "dispatch_id", "inspection_id", "batch_id", "vehicle_plate", "fleet_group",
                "depot", "priority_tier", "severity_score", "primary_damage", "assigned_to",
                "dispatch_status", "created_at", "updated_at", "notes",
            ],
            "PowerBI Dispatches",
        )
        assert len(pbi_summary["damage_distribution"]) == 6
        print("[PASS] All 5 Power BI endpoints match exact schema contract")

        # Verify CSV & XLSX exports
        r_csv = requests.get(f"{base_url}/api/reports/export?format=csv", timeout=10.0)
        assert r_csv.status_code == 200
        csv_rows = list(csv.reader(io.StringIO(r_csv.content.decode("utf-8-sig"))))
        assert len(csv_rows) == 9  # header + 8 inspections

        r_xlsx = requests.get(f"{base_url}/api/reports/export?format=xlsx", timeout=10.0)
        assert r_xlsx.status_code == 200
        wb = load_workbook(io.BytesIO(r_xlsx.content))
        assert wb.sheetnames == [
            "Executive Summary",
            "Vehicle Inspections",
            "Damage Detections",
            "Repair Dispatches",
        ], wb.sheetnames
        assert wb["Vehicle Inspections"].max_row == 9
        print("[PASS] CSV & 4-sheet XLSX reports verified")

        # Cleanup all test batches and verify DB + storage return to 0
        for bid in (seed_batch_id, upload_batch_id):
            r_del = requests.delete(f"{base_url}/api/batches/{bid}", timeout=10.0)
            assert r_del.status_code == 200, r_del.text

        final_health = requests.get(f"{base_url}/api/health", timeout=10.0).json()
        assert final_health["db_counts"] == {
            "batches": 0,
            "inspections": 0,
            "detections": 0,
            "dispatches": 0,
        }, final_health["db_counts"]
        assert requests.get(f"{base_url}/api/powerbi/inspections", timeout=10.0).json() == []
        uploads_left = list(database.UPLOADS_DIR.glob("*"))
        heatmaps_left = list(database.HEATMAPS_DIR.glob("*"))
        assert len(uploads_left) == 0 and len(heatmaps_left) == 0, (
            f"Leftover files: uploads={uploads_left}, heatmaps={heatmaps_left}"
        )
        print("[PASS] Cleanup verified: DB has 0 rows and storage directories are empty")
    finally:
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )


if __name__ == "__main__":
    main()

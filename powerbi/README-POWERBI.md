# Fleet Damage Analytics — Power BI Integration Guide

This directory contains a ready-to-open **Power BI Project (`.pbip`)** and standalone Power Query M scripts connected live to the FastAPI Power BI JSON Web Connector endpoints at `http://localhost:8000/api/powerbi/...`.

---

## Project Contents

| File / Folder | Purpose |
| :--- | :--- |
| `FleetDamageAnalytics.pbip` | Power BI Project entry point (`version: "1.0"`) pointing to `FleetDamageAnalytics.Report` |
| `FleetDamageAnalytics.Report/definition.pbir` | Report descriptor (`version: "1.0"`) bound via `byPath` to `../FleetDamageAnalytics.SemanticModel` |
| `FleetDamageAnalytics.Report/report.json` | PBIR-Legacy two-page report layout (`Fleet Damage Overview`, `Maintenance Priority & Dispatches`) |
| `FleetDamageAnalytics.SemanticModel/definition.pbism` | Semantic model descriptor (`version: "1.0"`) |
| `FleetDamageAnalytics.SemanticModel/model.bim` | TMSL model definition with 4 live Web Connector tables, star-schema relationships, and 9 DAX measures |
| `power_query_scripts.pq` | Standalone Power Query M scripts for manual `.pbix` import |

---

## Step 1: Start the FastAPI Backend

Before refreshing Power BI Desktop, ensure the FastAPI server is running on port `8000`:

1. From the project root, run `./start.ps1` (or start uvicorn inside `backend/` on `http://localhost:8000`).
2. Verify `http://localhost:8000/api/health` responds with HTTP `200`.
3. Optionally seed sample inspection data from the web dashboard (`Run Sample Test Batch` or `Upload Vehicle Batch`). Note that even when SQLite is empty (`[]`), all 4 Power Query scripts safely return 0-row typed tables instead of failing.

---

## Step 2: Open `FleetDamageAnalytics.pbip` in Power BI Desktop

1. Double-click `powerbi/FleetDamageAnalytics.pbip` (or open **Power BI Desktop -> File -> Open report -> Browse** and select `FleetDamageAnalytics.pbip`).
2. When prompted for credentials or privacy levels on the first load:
   - Choose **Anonymous** authentication for `http://localhost:8000` (and apply to `http://localhost:8000` root level).
   - If prompted for Privacy Levels, choose **Organizational** or **None / Ignore Privacy Levels** for local development (`File -> Options and settings -> Options -> Privacy`).
3. Click **Refresh** on the **Home** ribbon to pull the latest batches, inspections, detections, and repair dispatches from FastAPI.

---

## Step 3: Inspect the Star Schema & DAX Measures

Open **Model view** (left sidebar) to inspect the 4-table star schema and single-direction relationships:

### Live API Tables

| Table | Endpoint | Key / Grain |
| :--- | :--- | :--- |
| `Batches` | `GET /api/powerbi/batches` | 1 row per inspection batch (`batch_id`) |
| `Inspections` | `GET /api/powerbi/inspections` | 1 row per inspected vehicle image (`inspection_id`) |
| `DamageDetections` | `GET /api/powerbi/detections` | 6 rows per vehicle (one per damage class; `detection_id`) |
| `RepairDispatches` | `GET /api/powerbi/dispatches` | 1 row per maintenance dispatch (`dispatch_id`) |

### Relationships (Single-Direction Filtering)

- `Batches[batch_id]` (`1`) $\rightarrow$ `Inspections[batch_id]` (`*`)
- `Inspections[inspection_id]` (`1`) $\rightarrow$ `DamageDetections[inspection_id]` (`*`)
- `Inspections[inspection_id]` (`1`) $\rightarrow$ `RepairDispatches[inspection_id]` (`*`)

### DAX Measures (defined on `Inspections`)

| Measure | DAX Formula | Format |
| :--- | :--- | :--- |
| `Total Vehicles` | `COUNTROWS(Inspections)` | `#,0` |
| `Damaged Vehicles` | `CALCULATE(COUNTROWS(Inspections), Inspections[is_damaged] = TRUE())` | `#,0` |
| `Damage Rate %` | `DIVIDE([Damaged Vehicles], [Total Vehicles], 0)` | `0.0%` |
| `Critical Vehicles` | `CALCULATE(COUNTROWS(Inspections), Inspections[priority_tier] = "Critical")` | `#,0` |
| `High Priority Vehicles` | `CALCULATE(COUNTROWS(Inspections), Inspections[priority_tier] = "High")` | `#,0` |
| `Flagged for Maintenance` | `CALCULATE(COUNTROWS(Inspections), Inspections[is_flagged] = TRUE())` | `#,0` |
| `Avg Severity Score` | `AVERAGE(Inspections[severity_score])` | `0.0` |
| `Open Dispatches` | `CALCULATE(COUNTROWS(RepairDispatches), RepairDispatches[dispatch_status] <> "Resolved")` | `#,0` |
| `Confirmed Damage Count` | `CALCULATE(COUNTROWS(DamageDetections), DamageDetections[detected] = TRUE())` | `#,0` |

---

## Report Pages

1. **`Fleet Damage Overview`**
   - **KPI Cards:** `Total Vehicles`, `Damaged Vehicles`, `Damage Rate %`, `Flagged for Maintenance`, `Avg Severity Score`
   - **Damage Type Distribution (Clustered Bar Chart):** `DamageDetections[damage_class]` vs `Confirmed Damage Count`
   - **Priority Tier Breakdown (Donut Chart):** `Inspections[priority_tier]` vs `Total Vehicles`
   - **Vehicle Inspection Log (Table):** `vehicle_plate`, `fleet_group`, `priority_tier`, `severity_score`, `primary_damage`, `repair_status`
2. **`Maintenance Priority & Dispatches`**
   - **KPI Cards:** `Open Dispatches`, `Critical Vehicles`, `High Priority Vehicles`, `Flagged for Maintenance`
   - **Dispatches by Status (Clustered Bar Chart):** `RepairDispatches[dispatch_status]` vs Count of `dispatch_id`
   - **Avg Severity by Fleet Group (Clustered Bar Chart):** `Inspections[fleet_group]` vs `Avg Severity Score`
   - **Flagged Maintenance Queue (Table):** `vehicle_plate`, `depot`, `priority_tier`, `severity_score`, `primary_damage`, `assigned_to`, `dispatch_status`

---

## Optional: Manual Import into a New `.pbix`

If you want to build a standalone `.pbix` workbook manually:

1. In Power BI Desktop, choose **Home -> Get Data -> Blank Query**.
2. Open **Advanced Editor**, paste one table block from `power_query_scripts.pq` (e.g., `Batches`), rename the query (`Batches`, `Inspections`, `DamageDetections`, `RepairDispatches`), and repeat for all 4 tables.
3. Click **Close & Apply** and select **Anonymous** auth for `http://localhost:8000`.
4. Recreate the 3 single-direction relationships and 9 DAX measures listed above.

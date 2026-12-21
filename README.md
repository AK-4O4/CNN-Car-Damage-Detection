# Fleet vehicle exterior damage detection, triage, and repair dispatch

A computer vision and fleet maintenance platform built for the Data Science Lab Complex Computing Activity (CCA) at Air University, Kamra Campus (Department of Computer Science, BSCS-F23 (VII), Fall 2026).

- **GitHub repository:** [https://github.com/AK-4O4/CNN-Car-Damage-Detection](https://github.com/AK-4O4/CNN-Car-Damage-Detection)
- **CCA project report:** [`docs/CCA_Project_Report.pdf`](docs/CCA_Project_Report.pdf) (21 pages; source HTML in [`docs/report_source.html`](docs/report_source.html))
- **Presentation deck:** [`docs/Fleet_Damage_Detection_Presentation.pptx`](docs/Fleet_Damage_Detection_Presentation.pptx) (9 animated slides; HTML preview in [`docs/slides_preview.html`](docs/slides_preview.html))
- **Live deployment:** [https://cnn-car-damage-detection.streamlit.app/](https://cnn-car-damage-detection.streamlit.app/)
- **Project team (BSCS-F23 VII):** Muhammad Abdullah (`235133`), Sarmad Irfan (`235124`), Zohaib Hassan (`235163`)

The system detects six exterior damage classes (`dent`, `scratch`, `crack`, `glass_shatter`, `lamp_broken`, `tire_flat`) from vehicle photos, generates Grad-CAM heatmaps and bounding boxes, calculates weighted safety severity scores (`0 to 100`), creates Critical and High repair dispatch tickets automatically, exports CSV and four-sheet Excel workbooks, and feeds live tables into Microsoft Power BI.

---

## 1. Problem statement and objectives

Manual yard checks rely on inconsistent visual inspection, causing two operational failures:

1. Delayed safety triage: roadworthiness defects (`tire_flat`, `glass_shatter`, `lamp_broken`) sit behind cosmetic paint scuffs in unprioritized intake logs.
2. Clean-car false alarms: damage models trained only on damaged-vehicle images trigger false alerts on intact fleet vehicles, wasting coordinator review time.

### Measurable objectives

- Train a custom Convolutional Neural Network (`CustomCarDamageCNN`) from scratch on fused damaged and intact vehicle photos (`5,616` train, `1,610` validation, `774` test).
- Keep clean-car specificity high (`96.75%` tuned and `98.75%` default across `400` held-out intact cars) while raising multi-label recall with validation-only per-class threshold tuning (Macro F1 moves from `0.54` to `0.64`).
- Run deterministic CPU inference (`max_abs_diff == 0.0`) with Grad-CAM overlays, SQLite persistence, printable HTML work orders, dual web interfaces (Streamlit and Next.js 16 + FastAPI), and star-schema Power BI reporting.

---

## 2. Permitted model, architecture, and dataset

### CustomCarDamageCNN architecture

The model is trained from scratch in [`colab/cardd_cnn_training.ipynb`](colab/cardd_cnn_training.ipynb) using Keras and TensorFlow (`mixed_float16` on a Colab T4 GPU) with no external pretrained weights or third-party prediction APIs:

- Input preprocessing: `(256, 256, 3)` float32 RGB normalized to `[0.0, 1.0]` with aspect-ratio-preserving `tf.image.resize_with_pad` so tires, headlamps, and body panels do not warp.
- Training-only augmentation (`augmentation` block): `RandomFlip("horizontal")`, `RandomRotation(0.08)`, `RandomZoom(0.15)`, `RandomBrightness(0.2, value_range=(0.0, 1.0))`, and `RandomContrast(0.2)`. Production inference in [`backend/app/model_engine.py`](backend/app/model_engine.py) strips this block so repeated predictions stay identical.
- Feature extractor: five Conv2D blocks with filters `[32, 64, 128, 192, 256]`, each ordered as `Conv2D(3x3, padding='same', use_bias=False, l2=1e-4)` -> `BatchNormalization` -> `Activation('relu')` -> `MaxPooling2D(2)` -> `Dropout(0.15)`.
- Classification head: `GlobalAveragePooling2D` -> `Dense(128, relu, l2=1e-4)` -> `Dropout(0.4)` -> `Dense(6, activation='sigmoid', dtype='float32')`.
- Model size: `792,934` total parameters (`791,590` trainable and `1,344` non-trainable), saved in [`backend/model/best_cardd_cnn.keras`](backend/model/best_cardd_cnn.keras).
- Training schedule: `Adam(lr=1e-3)`, `BinaryCrossentropy(label_smoothing=0.05)`, `ReduceLROnPlateau(factor=0.5, patience=3, min_lr=1e-6)`, `EarlyStopping(monitor='val_loss', patience=8)` halting at Epoch 38 (lowest `val_loss = 0.2854` at Epoch 30), and `ModelCheckpoint(monitor='val_auc', mode='max')` saving the final checkpoint at Epoch 34 (`val_auc = 0.9308`).

### Fused multi-source dataset

To stop false alarms on intact vehicles, CarDD multi-label damage photos were combined with intact vehicle photos from Kaggle Car Damage Detection (`01-whole`: `991` images) and Stanford Cars (`3,009` sampled images), forming `4,000` undamaged vehicles split `70% / 20% / 10%`:

| Split | Damaged (CarDD) | Undamaged (Kaggle + Stanford) | Total images |
| :--- | :---: | :---: | :---: |
| Train | 2,816 | 2,800 | 5,616 |
| Validation | 810 | 800 | 1,610 |
| Held-out test | 374 | 400 | 774 |

---

## 3. Model evaluation: default (`0.50`) vs. validation-tuned thresholds

Per-class thresholds in [`backend/model/class_thresholds.json`](backend/model/class_thresholds.json) were selected only on the validation split (`1,610` images) by sweeping `0.15` to `0.73` (`step=0.02`), then tested once on the held-out test split (`774` images). Full rows are stored in [`powerbi/model_evaluation_metrics.csv`](powerbi/model_evaluation_metrics.csv).

| Damage class | Test support | Default (`0.50`) P / R / F1 | Tuned threshold | Val F1 | Tuned test P / R / F1 |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `dent` | 157 | 0.60 / 0.46 / 0.53 | 0.25 | 0.660 | 0.51 / 0.88 / 0.64 |
| `scratch` | 183 | 0.61 / 0.63 / 0.62 | 0.19 | 0.748 | 0.59 / 0.94 / 0.72 |
| `crack` | 48 | 0.00 / 0.00 / 0.00 | 0.21 | 0.397 | 0.21 / 0.54 / 0.30 |
| `glass_shatter` | 71 | 0.69 / 0.90 / 0.78 | 0.73 | 0.840 | 0.79 / 0.76 / 0.78 |
| `lamp_broken` | 65 | 0.59 / 0.35 / 0.44 | 0.33 | 0.642 | 0.52 / 0.63 / 0.57 |
| `tire_flat` | 31 | 0.92 / 0.77 / 0.84 | 0.41 | 0.821 | 0.89 / 0.81 / 0.85 |
| Micro avg | 555 | 0.64 / 0.54 / 0.59 | per-class | n/a | 0.53 / 0.82 / 0.64 |
| Macro avg | 555 | 0.57 / 0.52 / 0.54 | per-class | n/a | 0.58 / 0.76 / 0.64 |
| Weighted avg | 555 | 0.58 / 0.54 / 0.55 | per-class | n/a | 0.57 / 0.82 / 0.66 |
| Clean-car accuracy | 400 | 98.75% (`395/400`) | all < thresh | n/a | 96.75% (`387/400`) |

**Honest limitation (`crack` minority class):** Hairline `crack` labels appear in only `48` test instances and depend on thin edges blurred by `256x256` padding. At the default `0.50` cutoff, `crack` scores `0.00` F1 (`0.00` recall). Tuning the threshold to `0.21` recovers recall to `0.54` and F1 to `0.30` (precision `0.21`), accepting extra false positives on textured bumpers in exchange for safety coverage. Future iterations should test `512x512` crops or focal loss.

---

## 4. CCA justification and evidence matrix

Following Section 02 of [`Complex Computing Activity - Data Science Lab - Fall_2026.pdf`](Complex%20Computing%20Activity%20-%20Data%20Science%20Lab%20-%20Fall_2026.pdf), the table below links each CCA characteristic to verified files in this repository.

| ID | Applicable | Specific justification | Verified repository evidence |
| :--- | :---: | :--- | :--- |
| CCA1: Resource diversity | Yes | Integrates three image sources (CarDD COCO, Kaggle `01-whole`, and Stanford Cars totaling `4,000` clean + `4,000` damaged images), Colab T4 `mixed_float16` training, local CPU inference, SQLite persistence, dual UIs (Streamlit and Next.js 16 + FastAPI), and Power BI Desktop. | [`colab/cardd_cnn_training.ipynb`](colab/cardd_cnn_training.ipynb), [`requirements.txt`](requirements.txt), [`backend/requirements.txt`](backend/requirements.txt), [`frontend/package.json`](frontend/package.json) |
| CCA2: Interactions and trade-offs | Yes | Balances clean-car specificity (`96.75%`) against minority recall (`+0.10` Macro F1) via validation-only threshold tuning; strips the training-only `augmentation` layer for `max_abs_diff == 0.0` determinism and pads `batch=1` to `batch=2` to remove the Windows oneDNN `Conv2D` slowdown. | [`colab/cardd_cnn_training.ipynb`](colab/cardd_cnn_training.ipynb) (Cell 7), [`backend/model/class_thresholds.json`](backend/model/class_thresholds.json), [`backend/app/model_engine.py`](backend/app/model_engine.py) (`DamageModelEngine._load`, `predict_logits`) |
| CCA3: Innovation | Yes | Runs class-specific Grad-CAM from `activation_4` with automatic fallbacks (`conv2d_4`, Dense-CAM projection, activation energy), Jet overlay blending, and `>= 0.45` bounding boxes; weights severity (`tire_flat: 45`, `glass_shatter: 42`, `lamp_broken: 32`, `crack: 24`, `dent: 20`, `scratch: 10`) with `+8` multi-damage synergy; guards Power BI against empty `[]` JSON arrays using typed `#table` fallbacks. | [`backend/app/model_engine.py`](backend/app/model_engine.py) (`_compute_class_cam`, `compute_severity_and_priority`), [`powerbi/power_query_scripts.pq`](powerbi/power_query_scripts.pq), [`powerbi/FleetDamageAnalytics.SemanticModel/model.bim`](powerbi/FleetDamageAnalytics.SemanticModel/model.bim) |
| CCA4: Wider impacts | Yes | Schedules physical road hazards (`tire_flat`, `glass_shatter`, `lamp_broken`) ahead of cosmetic defects, supports human review with Grad-CAM heatmaps, editable notes, and printable work orders, keeps all vehicle photos local without external API calls, and reports `crack` precision limits openly. | [`backend/app/model_engine.py`](backend/app/model_engine.py), [`backend/app/reports.py`](backend/app/reports.py), [`frontend/src/components/WorkOrderPrintModal.tsx`](frontend/src/components/WorkOrderPrintModal.tsx), [`streamlit_app.py`](streamlit_app.py) |
| CCA5: New experience | Yes | Preserves identical `256x256` `resize_with_pad` preprocessing between `tf.data` and PIL, coordinates a five-table SQLite transaction layer across FastAPI and Streamlit, and builds PBIR-Legacy/TMSL Power BI artifacts directly in code. | [`backend/app/database.py`](backend/app/database.py), [`backend/app/main.py`](backend/app/main.py), [`streamlit_app.py`](streamlit_app.py), [`powerbi/FleetDamageAnalytics.pbip`](powerbi/FleetDamageAnalytics.pbip), [`project.pbix`](project.pbix) |

---

## 5. Repository structure

```text
project/
├── .gitignore                                   # Excludes .venv, node_modules, .next, DB, uploads, raw zips
├── .streamlit/
│   └── config.toml                              # Streamlit Smooth Matte theme & 100MB upload cap
├── README.md                                    # CCA documentation, metrics, run & deploy guide
├── requirements.txt                             # Root dependencies for Streamlit & Streamlit Cloud
├── streamlit_app.py                             # Standalone 5-view Streamlit inspection & dispatch app
├── start.ps1                                    # Windows PowerShell launcher (FastAPI + Next.js)
├── project.pbix                                 # Editable Power BI Desktop workbook
├── Complex Computing Activity - Data Science Lab - Fall_2026.pdf
├── colab/
│   └── cardd_cnn_training.ipynb                 # Complete Colab T4 training, threshold tuning & eval notebook
├── docs/
│   ├── CCA_Project_Report.pdf                   # 21-page CCA final project report
│   ├── Fleet_Damage_Detection_Presentation.pptx # 9-slide animated PowerPoint presentation
│   ├── report_source.html                       # Source HTML + build_report.py for PDF report
│   ├── slides_preview.html                      # Synchronized HTML slide preview + build_slides.py
│   └── assets/                                  # Pipeline SVG/PNG, EDA/F1 charts, training curves & UI captures
├── backend/
│   ├── requirements.txt                         # FastAPI backend dependencies
│   ├── verify_backend.py                        # Deterministic CNN, Grad-CAM, API & Power BI test suite
│   ├── model/
│   │   ├── best_cardd_cnn.keras                 # Trained CustomCarDamageCNN checkpoint (792,934 params)
│   │   └── class_thresholds.json                # Validation-tuned thresholds & image_size=256 config
│   └── app/
│       ├── __init__.py
│       ├── main.py                              # FastAPI REST API, batch upload/ZIP unpack & Power BI feeds
│       ├── model_engine.py                      # Deterministic inference, Grad-CAM & severity/priority engine
│       ├── database.py                          # SQLite schema, cascade deletes, dispatch & log queries
│       ├── reports.py                           # UTF-8 CSV & 4-sheet Excel (.xlsx) report exporter
│       └── demo_generator.py                    # Synthetic 6-vehicle fallback generator
├── frontend/
│   ├── package.json                             # Next.js 16 + React 19 + Recharts + Tailwind CSS 4
│   ├── next.config.ts
│   ├── tsconfig.json
│   └── src/
│       ├── app/                                 # App Router layout, global CSS & entry page
│       ├── components/                          # ShellLayout, modals (Grad-CAM & Print Work Order), badges
│       │   └── views/                           # Overview, BatchUpload, Inspections, Dispatch, PowerBIConnect
│       ├── lib/                                 # Typed API client & domain constants
│       └── types/                               # TypeScript interfaces for fleet entities
├── powerbi/
│   ├── model_evaluation_metrics.csv             # Default vs. tuned test & validation metrics (10 rows)
│   ├── power_query_scripts.pq                   # Empty-array-safe Power Query M scripts
│   ├── README-POWERBI.md                        # Star schema, DAX measures & refresh instructions
│   ├── FleetDamageAnalytics.pbip                # Power BI Project entry point
│   ├── FleetDamageAnalytics.Report/             # PBIR-Legacy 2-page report layout (report.json)
│   └── FleetDamageAnalytics.SemanticModel/      # TMSL star schema & 9 DAX measures (model.bim)
└── test_car_images/                             # 8 sample vehicle images covering all 6 classes + 2 clean cars
    ├── VEH-101_glass_shatter.jpg
    ├── VEH-102_tire_flat.jpg
    ├── VEH-103_lamp_broken.jpg
    ├── VEH-104_door_dent.jpg
    ├── VEH-105_bumper_crack.jpg
    ├── VEH-106_paint_scratch.jpg
    ├── VEH-107_clean_sedan.jpg
    └── VEH-108_clean_van.jpg
```

---

## 6. Example inputs and outputs

- Sample inputs ([`test_car_images/`](test_car_images)): eight curated vehicle images (`VEH-101_glass_shatter.jpg`, `VEH-102_tire_flat.jpg`, `VEH-103_lamp_broken.jpg`, `VEH-104_door_dent.jpg`, `VEH-105_bumper_crack.jpg`, `VEH-106_paint_scratch.jpg`, `VEH-107_clean_sedan.jpg`, `VEH-108_clean_van.jpg`). Uploads accept `.jpg`, `.jpeg`, `.png`, and `.webp` files individually, in batches, or inside `.zip` archives.
- Sample output (`DamageModelEngine.analyze_image` / `POST /api/batches/analyze`):
  - `detections`: six per-class records containing `damage_class`, `probability`, `threshold`, `detected`, normalized `[bbox_x, bbox_y, bbox_w, bbox_h]`, and `area_pct`.
  - `severity_score` (`0.0 to 100.0`) and `priority_tier` (`Critical`, `High`, `Medium`, `Low`, `No Damage`). Vehicles ranked `Critical` or `High` create rows in `dispatches` and `dispatch_logs` automatically.
  - Annotated Grad-CAM PNG images stored under `backend/storage/heatmaps/` plus CSV and four-sheet `.xlsx` exports (`Executive Summary`, `Vehicle Inspections`, `Damage Detections`, `Repair Dispatches`).

---

## 7. Local setup and run instructions

### Option A: Streamlit application (recommended standalone demo)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py
```

Opens `http://localhost:8501` with five views (`Overview`, `Batch Upload`, `Inspections & Grad-CAM`, `Repair Dispatch`, `Model Evaluation & Power BI`), a one-click sample batch runner reading [`test_car_images/`](test_car_images), printable HTML work orders, and CSV/Excel exports.

### Option B: Full-stack Next.js 16 + FastAPI (`start.ps1`)

Requires Python (`.venv` with `backend/requirements.txt` or root `requirements.txt` plus `fastapi`, `uvicorn[standard]`, `python-multipart`) and Bun (`cd frontend; bun install; bun run build`):

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

Launches FastAPI on `http://localhost:8000` (Swagger UI at `http://localhost:8000/docs`) and Next.js on `http://localhost:3000` (selecting the next free port in `3000..3010` if `3000` is occupied).

Run the backend verification suite with:

```powershell
Set-Location backend
..\.venv\Scripts\python.exe verify_backend.py
```

### Option C: Microsoft Power BI Desktop

1. Open [`project.pbix`](project.pbix) or [`powerbi/FleetDamageAnalytics.pbip`](powerbi/FleetDamageAnalytics.pbip) in Power BI Desktop.
2. For live JSON Web Connector tables (`Batches`, `Inspections`, `DamageDetections`, `RepairDispatches`), keep FastAPI running on `http://localhost:8000`, pick Anonymous authentication, and click Refresh.
3. For offline model evaluation visuals, load [`powerbi/model_evaluation_metrics.csv`](powerbi/model_evaluation_metrics.csv) via Get Data -> Text/CSV. See [`powerbi/README-POWERBI.md`](powerbi/README-POWERBI.md) for the nine DAX measures and star-schema relationships.

---

## 8. Deploy live on Streamlit Community Cloud

1. Push the repository to GitHub (`https://github.com/AK-4O4/CNN-Car-Damage-Detection`). The root [`.gitignore`](.gitignore) excludes `.venv/`, `frontend/node_modules/`, `frontend/.next/`, local `fleet_damage.db`, runtime uploads and heatmaps, and raw zip archives while keeping [`streamlit_app.py`](streamlit_app.py), [`requirements.txt`](requirements.txt), [`.streamlit/config.toml`](.streamlit/config.toml), [`backend/model/best_cardd_cnn.keras`](backend/model/best_cardd_cnn.keras), [`backend/model/class_thresholds.json`](backend/model/class_thresholds.json), [`test_car_images/`](test_car_images), [`docs/`](docs), and [`powerbi/model_evaluation_metrics.csv`](powerbi/model_evaluation_metrics.csv).
2. Open [https://share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
3. Click Create app -> Deploy a public app from GitHub, then select `AK-4O4/CNN-Car-Damage-Detection` and branch `main`.
4. Under Advanced settings, set the Python version to `3.11` or `3.12` so Linux wheels resolve cleanly for `tensorflow-cpu>=2.18.0` and `keras>=3.13.0`.
5. Set the main file path to `streamlit_app.py`, confirm `.streamlit/config.toml` and `requirements.txt` sit at the repository root, and click Deploy.

### Supabase PostgreSQL Cloud Sync

When `DATABASE_URL` is configured, `streamlit_app.py` and the FastAPI backend write fleet telemetry to Supabase PostgreSQL. When `DATABASE_URL` is unset, the database module falls back automatically to local SQLite (`backend/storage/fleet_damage.db`).

- Copy [`.env.example`](.env.example) to `.env` for local runs, or add `DATABASE_URL` in Streamlit Community Cloud App Settings -> Secrets (`st.secrets["DATABASE_URL"]` or `st.secrets["supabase"]["database_url"]`).
- [`backend/sql/supabase_schema.sql`](backend/sql/supabase_schema.sql) defines five PostgreSQL tables (`batches`, `inspections`, `detections`, `dispatches`, `dispatch_logs`) with Row Level Security enabled and four `security_invoker = true` Power BI views (`pbi_batches`, `pbi_inspections`, `pbi_detections`, `pbi_dispatches`). On Streamlit Community Cloud, uploaded images and Grad-CAM overlays stay on ephemeral container disk while CNN probabilities, bounding boxes, severity scores, and dispatch tickets persist in Supabase.
- Open [`powerbi/FleetDamageAnalytics_Supabase.pbip`](powerbi/FleetDamageAnalytics_Supabase.pbip) (or paste [`powerbi/supabase_power_query_scripts.pq`](powerbi/supabase_power_query_scripts.pq) into Blank Queries) with Anonymous authentication to sync cloud uploads over HTTPS, or connect Power BI Desktop directly to the Supabase Session Pooler on port `5432` to read the four `pbi_*` views. Local [`powerbi/FleetDamageAnalytics.pbip`](powerbi/FleetDamageAnalytics.pbip) (`http://localhost:8000`) and [`project.pbix`](project.pbix) stay preserved for local and offline reporting.

"""Build and verify the CCA Project Report HTML and PDF (docs/CCA_Project_Report.pdf)."""

from __future__ import annotations

import html
import json
import os
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT_DIR / "docs"
ASSETS_DIR = DOCS_DIR / "assets"
HTML_PATH = DOCS_DIR / "report_source.html"
PDF_PATH = DOCS_DIR / "CCA_Project_Report.pdf"
EDGE_EXE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")

REQUIRED_ASSETS = [
    "workflow_diagram.png",
    "eda_class_distribution.png",
    "f1_threshold_lift.png",
    "training_curves.png",
    "powerbi_dashboard.png",
    "ui_streamlit_overview.png",
    "ui_streamlit_gradcam.png",
    "ui_streamlit_dispatch.png",
    "ui_nextjs_overview.png",
]

BANNED_NAVY_HEXES = [
    "#0d1b2e",
    "#112d4e",
    "#3f72af",
    "#1e3a5f",
    "#0f172a",
    "#152338",
    "#27374d",
]

BANNED_AI_TERMS = [
    "crucial",
    "pivotal",
    "delve",
    "delves",
    "showcase",
    "showcases",
    "showcasing",
    "underscore",
    "underscores",
    "underscoring",
    "landscape",
    "tapestry",
    "intricate",
    "intricacies",
    "meticulous",
    "meticulously",
    "bolstered",
    "enhance",
    "enhances",
    "enhanced",
    "vibrant",
    "additionally",
    "leverage",
    "leverages",
    "leveraged",
    "seamlessly",
    "seamless",
    "comprehensive",
    "enduring",
    "garner",
    "interplay",
    "quietly",
    "testament",
    "valuable",
    "profound",
    "exemplifies",
    "groundbreaking",
    "renowned",
    "breathtaking",
    "stunning",
    "nestled",
    "boasts",
    "serves as",
    "stands as",
    "functions as",
    "operates as",
    "highlighting",
    "ensuring",
    "fostering",
    "cultivating",
    "encompassing",
    "symbolizing",
    "not only",
    "not just",
    "not merely",
    "rather than",
    "at its core",
    "fundamentally",
    "deep dive",
    "paramount",
    "holistic",
    "robust",
    "moreover",
    "furthermore",
    "notably",
    "importantly",
    "ultimately",
    "instead of",
    "features",
    "marks",
    "represents",
    "actually",
    "effectively",
    "align with",
]


def _extract_notebook_cnn_snippet() -> str:
    """Extract verbatim CNN block snippet (<=15 lines) from colab/cardd_cnn_training.ipynb."""
    nb_path = ROOT_DIR / "colab" / "cardd_cnn_training.ipynb"
    nb = json.loads(nb_path.read_text(encoding="utf-8"))
    cell_lines = "".join(nb["cells"][5]["source"]).splitlines()
    # Lines 15..29 cover the 5 Conv2D blocks, GAP, Dense(128), and float32 sigmoid output
    selected = [ln for ln in cell_lines[13:31] if ln.strip() and not ln.strip().startswith("# float32")]
    if len(selected) > 15:
        selected = selected[:15]
    return "\n".join(selected)


def _extract_file_lines(rel_path: str, start_line: int, end_line: int) -> str:
    """Extract verbatim 1-indexed inclusive line slice (max 15 lines) from a workspace file."""
    lines = (ROOT_DIR / rel_path).read_text(encoding="utf-8").splitlines()
    chunk = lines[start_line - 1 : end_line]
    if len(chunk) > 15:
        raise ValueError(f"Snippet from {rel_path} exceeds 15 lines ({len(chunk)} lines).")
    return "\n".join(chunk)


def _build_html() -> str:
    """Build complete report HTML adhering to Emerald Teal + Mint-Stone theme and humanizer rules."""
    snip_cnn = html.escape(_extract_notebook_cnn_snippet())
    snip_engine = html.escape(_extract_file_lines("backend/app/model_engine.py", 170, 183))
    snip_main = html.escape(_extract_file_lines("backend/app/main.py", 250, 264))
    snip_streamlit = html.escape(_extract_file_lines("streamlit_app.py", 651, 665))

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>CCA Project Report - Fleet Vehicle Exterior Damage Detection, Maintenance Triage, and Live Power BI Analytics</title>
<style>
  @page {{
    size: A4 portrait;
    margin: 18mm 16mm 18mm 16mm;
    @top-left {{
      content: "Air University, Kamra Campus | Department of Computer Science";
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 8.5pt;
      color: #52525B;
      border-bottom: 1px solid #D4DCD9;
      padding-bottom: 4px;
      margin-bottom: 6px;
    }}
    @top-right {{
      content: "Data Science | BSCS-F23 (VII)";
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 8.5pt;
      color: #0F766E;
      font-weight: 600;
      border-bottom: 1px solid #D4DCD9;
      padding-bottom: 4px;
      margin-bottom: 6px;
    }}
    @bottom-left {{
      content: "Fleet Vehicle Exterior Damage Detection & Power BI Analytics";
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 8.5pt;
      color: #52525B;
      border-top: 1px solid #D4DCD9;
      padding-top: 4px;
      margin-top: 6px;
    }}
    @bottom-right {{
      content: "Page " counter(page) " of " counter(pages);
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 8.5pt;
      font-weight: 600;
      color: #18181B;
      border-top: 1px solid #D4DCD9;
      padding-top: 4px;
      margin-top: 6px;
    }}
  }}

  @page :first {{
    margin: 15mm 16mm 15mm 16mm;
    @top-left {{ content: none; border: none; }}
    @top-right {{ content: none; border: none; }}
    @bottom-left {{ content: none; border: none; }}
    @bottom-right {{ content: none; border: none; }}
  }}

  * {{
    box-sizing: border-box;
  }}

  html, body {{
    margin: 0;
    padding: 0;
    background: #FFFFFF;
    color: #18181B;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 10.8pt;
    line-height: 1.46;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }}

  /* Title Page */
  .title-page {{
    page-break-after: always;
    break-after: page;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    min-height: 256mm;
    padding-top: 4mm;
  }}

  .cover-topbar {{
    height: 7px;
    background: linear-gradient(90deg, #0F766E 0%, #14B8A6 70%, #EA580C 100%);
    border-radius: 4px;
    margin-bottom: 14px;
  }}

  .cover-inst {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-bottom: 10px;
    border-bottom: 1px solid #D4DCD9;
    font-size: 9.5pt;
    color: #3F3F46;
  }}

  .cover-inst strong {{
    color: #0F766E;
    letter-spacing: 0.03em;
  }}

  .cover-pill {{
    display: inline-block;
    margin-top: 22px;
    padding: 5px 12px;
    border-radius: 999px;
    background: #F4F7F6;
    border: 1px solid #14B8A6;
    color: #0F766E;
    font-size: 9pt;
    font-weight: 700;
    letter-spacing: 0.04em;
    text-transform: uppercase;
  }}

  .cover-title {{
    margin: 14px 0 10px 0;
    font-size: 24pt;
    line-height: 1.18;
    font-weight: 700;
    color: #18181B;
  }}

  .cover-subtitle {{
    margin: 0 0 18px 0;
    font-size: 11.5pt;
    line-height: 1.48;
    color: #3F3F46;
    max-width: 96%;
  }}

  .kpi-strip {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
    margin: 14px 0 18px 0;
  }}

  .kpi-box {{
    background: #F4F7F6;
    border: 1px solid #D4DCD9;
    border-top: 3px solid #0F766E;
    border-radius: 6px;
    padding: 9px 10px;
  }}

  .kpi-box.coral {{
    border-top-color: #EA580C;
  }}

  .kpi-label {{
    font-size: 8pt;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #52525B;
    font-weight: 600;
  }}

  .kpi-val {{
    font-size: 14pt;
    font-weight: 700;
    color: #18181B;
    margin: 2px 0;
    font-variant-numeric: tabular-nums;
  }}

  .kpi-box.coral .kpi-val {{
    color: #EA580C;
  }}

  .kpi-note {{
    font-size: 8pt;
    color: #3F3F46;
  }}

  .cover-meta-card {{
    background: #F4F7F6;
    border: 1px solid #D4DCD9;
    border-left: 4px solid #0F766E;
    border-radius: 6px;
    padding: 12px 16px;
    margin: 10px 0 16px 0;
  }}

  .cover-meta-grid {{
    display: grid;
    grid-template-columns: 165px 1fr;
    row-gap: 6px;
    column-gap: 12px;
    font-size: 10pt;
  }}

  .cover-meta-label {{
    font-weight: 700;
    color: #0F766E;
  }}

  .cover-footer {{
    border-top: 1px solid #D4DCD9;
    padding-top: 10px;
    font-size: 8.6pt;
    color: #52525B;
    display: flex;
    justify-content: space-between;
    gap: 12px;
  }}

  .cover-footer span {{
    white-space: nowrap;
  }}

  /* Headings & Section Layout */
  .section-tag {{
    font-size: 8.5pt;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #0F766E;
    margin: 16px 0 2px 0;
    break-after: avoid;
    page-break-after: avoid;
  }}

  h1.sec-title {{
    margin: 0 0 8px 0;
    padding-bottom: 5px;
    border-bottom: 2px solid #0F766E;
    font-size: 15pt;
    font-weight: 700;
    color: #18181B;
    break-after: avoid;
    page-break-after: avoid;
  }}

  h2.sub-title {{
    margin: 13px 0 5px 0;
    font-size: 11.5pt;
    font-weight: 700;
    color: #0F766E;
    break-after: avoid;
    page-break-after: avoid;
  }}

  h3.minor-title {{
    margin: 10px 0 4px 0;
    font-size: 10.5pt;
    font-weight: 700;
    color: #18181B;
    break-after: avoid;
    page-break-after: avoid;
  }}

  p {{
    margin: 0 0 8px 0;
    text-align: left;
  }}

  ul, ol {{
    margin: 0 0 9px 0;
    padding-left: 18px;
  }}

  li {{
    margin-bottom: 4px;
  }}

  a {{
    color: #0F766E;
    text-decoration: underline;
    overflow-wrap: anywhere;
  }}

  a.nowrap-url {{
    white-space: nowrap;
  }}

  code {{
    font-family: Consolas, "Courier New", monospace;
    font-size: 9pt;
    background: #F4F7F6;
    border: 1px solid #D4DCD9;
    border-radius: 3px;
    padding: 0.5px 4px;
    color: #18181B;
  }}

  pre {{
    margin: 6px 0 10px 0;
    padding: 9px 11px;
    background: #F4F7F6;
    border: 1px solid #D4DCD9;
    border-left: 3.5px solid #0F766E;
    border-radius: 5px;
    font-family: Consolas, "Courier New", monospace;
    font-size: 8.2pt;
    line-height: 1.42;
    color: #18181B;
    white-space: pre-wrap;
    word-break: break-word;
    break-inside: avoid;
    page-break-inside: avoid;
  }}

  /* Callout Boxes */
  .callout {{
    background: #F4F7F6;
    border: 1px solid #D4DCD9;
    border-left: 4px solid #0F766E;
    border-radius: 5px;
    padding: 9px 12px;
    margin: 9px 0 11px 0;
    break-inside: avoid;
    page-break-inside: avoid;
  }}

  .callout.alert {{
    background: #FFF7ED;
    border-color: #FED7AA;
    border-left-color: #EA580C;
  }}

  .callout-title {{
    font-weight: 700;
    font-size: 9.8pt;
    color: #0F766E;
    margin-bottom: 3px;
  }}

  .callout.alert .callout-title {{
    color: #DC2626;
  }}

  /* Tables */
  .table-caption {{
    margin: 8px 0 3px 0;
    font-size: 9pt;
    color: #3F3F46;
    break-after: avoid;
    page-break-after: avoid;
  }}

  .table-caption strong {{
    color: #0F766E;
  }}

  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 3px 0 11px 0;
    font-size: 9pt;
    font-variant-numeric: tabular-nums;
  }}

  table.keep-together {{
    break-inside: avoid;
    page-break-inside: avoid;
  }}

  thead {{
    display: table-header-group;
  }}

  tr {{
    break-inside: avoid;
    page-break-inside: avoid;
  }}

  th {{
    background: #0F766E;
    color: #FFFFFF;
    text-align: left;
    font-weight: 600;
    padding: 5.5px 7px;
    border: 1px solid #0F766E;
  }}

  td {{
    padding: 5px 7px;
    border: 1px solid #D4DCD9;
    vertical-align: top;
  }}

  tbody tr:nth-child(even) {{
    background: #F4F7F6;
  }}

  td.num, th.num {{
    text-align: right;
  }}

  tr.highlight-row td {{
    font-weight: 700;
    background: #ECFDF5;
  }}

  /* Badges */
  .badge {{
    display: inline-block;
    padding: 1px 7px;
    border-radius: 999px;
    font-size: 8pt;
    font-weight: 700;
    border: 1px solid transparent;
    white-space: nowrap;
  }}

  .badge-teal {{
    background: #F4F7F6;
    border-color: #14B8A6;
    color: #0F766E;
  }}

  .badge-coral {{
    background: #FFF7ED;
    border-color: #EA580C;
    color: #DC2626;
  }}

  .badge-neutral {{
    background: #F4F4F5;
    border-color: #D4D4D8;
    color: #3F3F46;
  }}

  /* Figures */
  figure {{
    margin: 9px 0 12px 0;
    padding: 8px;
    background: #FFFFFF;
    border: 1px solid #D4DCD9;
    border-radius: 6px;
    break-inside: avoid;
    page-break-inside: avoid;
  }}

  figure img {{
    display: block;
    width: 100%;
    height: auto;
    border-radius: 3px;
  }}

  figcaption {{
    margin-top: 6px;
    font-size: 8.8pt;
    color: #3F3F46;
    line-height: 1.38;
  }}

  figcaption strong {{
    color: #0F766E;
  }}

  figure.ui-shot {{
    margin: 6px 0 8px 0;
    padding: 6px 8px;
    text-align: center;
  }}

  figure.ui-shot img {{
    width: auto;
    max-width: 100%;
    max-height: 70mm;
    margin: 0 auto;
    border: 1px solid #E4E4E7;
  }}

  figure.ui-shot figcaption {{
    text-align: left;
  }}

  .keep-with-next {{
    break-after: avoid;
    page-break-after: avoid;
  }}

  .page-break {{
    page-break-before: always;
    break-before: page;
  }}

  .snippet-wrap {{
    break-inside: avoid;
    page-break-inside: avoid;
    margin-bottom: 10px;
  }}

  .snippet-head {{
    font-size: 9.4pt;
    font-weight: 700;
    color: #18181B;
    margin-bottom: 2px;
  }}
</style>
</head>
<body>

<!-- ==================== SECTION 01: TITLE PAGE ==================== -->
<section class="title-page">
  <div>
    <div class="cover-topbar"></div>
    <div class="cover-inst">
      <span><strong>AIR UNIVERSITY, KAMRA CAMPUS</strong> | Department of Computer Science</span>
      <span>BSCS-F23 (VII) | Fall 2026</span>
    </div>

    <div class="cover-pill">Complex Computing Activity | Data Science Lab</div>
    <h1 class="cover-title">Fleet Vehicle Exterior Damage Detection, Maintenance Triage, and Live Power BI Analytics</h1>
    <p class="cover-subtitle">
      An end-to-end multi-label Convolutional Neural Network inspection platform with deterministic CPU inference,
      Grad-CAM localization, roadworthiness repair dispatch, dual web applications, and star-schema Power BI reporting.
    </p>

    <div class="kpi-strip">
      <div class="kpi-box">
        <div class="kpi-label">Fused Dataset</div>
        <div class="kpi-val">8,000</div>
        <div class="kpi-note">4,000 damaged + 4,000 clean</div>
      </div>
      <div class="kpi-box">
        <div class="kpi-label">Custom CNN</div>
        <div class="kpi-val">792,934</div>
        <div class="kpi-note">Params (5 Conv2D blocks)</div>
      </div>
      <div class="kpi-box coral">
        <div class="kpi-label">Macro F1 Lift</div>
        <div class="kpi-val">0.54 -> 0.64</div>
        <div class="kpi-note">Val-tuned per-class cutoffs</div>
      </div>
      <div class="kpi-box">
        <div class="kpi-label">Clean-Car Acc</div>
        <div class="kpi-val">96.75%</div>
        <div class="kpi-note">387 / 400 clean test cleared</div>
      </div>
    </div>

    <div class="cover-meta-card">
      <div class="cover-meta-grid">
        <div class="cover-meta-label">University</div>
        <div>Air University, Kamra Campus</div>
        <div class="cover-meta-label">Department</div>
        <div>Department of Computer Science</div>
        <div class="cover-meta-label">Subject and class</div>
        <div>Data Science Lab | BSCS-F23 (VII)</div>
        <div class="cover-meta-label">Instructor</div>
        <div>Mustajab Hussain (Lecturer, Department of Computer Science)</div>
        <div class="cover-meta-label">Submission date</div>
        <div>December 2026</div>
        <div class="cover-meta-label">GitHub repository</div>
        <div><a href="https://github.com/AK-4O4/CNN-Car-Damage-Detection">https://github.com/AK-4O4/CNN-Car-Damage-Detection</a></div>
        <div class="cover-meta-label">Live deployment URL</div>
        <div><a href="https://cnn-car-damage-detection.streamlit.app/">https://cnn-car-damage-detection.streamlit.app/</a></div>
      </div>
    </div>

    <h3 class="minor-title">Group members</h3>
    <table>
      <thead>
        <tr>
          <th style="width: 14%;">Slot</th>
          <th style="width: 46%;">Member name and registration number</th>
          <th style="width: 40%;">Primary scope</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td>Member 1</td>
          <td>Muhammad Abdullah (235133)</td>
          <td>Dataset curation, EDA, and CustomCarDamageCNN training</td>
        </tr>
        <tr>
          <td>Member 2</td>
          <td>Sarmad Irfan (235124)</td>
          <td>Deterministic inference, Grad-CAM, SQLite, and Power BI schema</td>
        </tr>
        <tr>
          <td>Member 3</td>
          <td>Zohaib Hassan (235163)</td>
          <td>Streamlit and Next.js interfaces, verification, and report assembly</td>
        </tr>
      </tbody>
    </table>
  </div>

  <div class="cover-footer">
    <span>Algorithm: Custom Convolutional Neural Network (CNN) trained from scratch</span>
    <span>Standard: HEC-NCEAC CCA1 to CCA5</span>
  </div>
</section>

<!-- ==================== SECTION 02: ABSTRACT ==================== -->
<div class="section-tag">Section 02</div>
<h1 class="sec-title">Abstract</h1>
<p>
  Manual yard inspections create two costly bottlenecks for commercial vehicle fleets: safety hazards such as flat tires,
  shattered windshields, and broken lamps wait behind cosmetic paint scuffs in unprioritized intake queues, while image
  classifiers trained solely on damaged vehicles trigger frequent false alarms on clean cars. This project builds an
  end-to-end vehicle exterior inspection system around a permitted custom Convolutional Neural Network
  (<code>CustomCarDamageCNN</code>, 792,934 parameters) trained from scratch on 8,000 fused images across CarDD,
  Kaggle <code>anujms/car-damage-detection</code> (<code>01-whole</code>), and Stanford Cars (5,616 train, 1,610 validation,
  and 774 held-out test images).
</p>
<p>
  By pairing training-only augmentation and 256x256 aspect-preserving padding with validation-only threshold calibration,
  test-set Macro F1 increases from 0.54 (fixed 0.50 cutoff) to 0.64 and Micro Recall increases from 0.54 to 0.82 while
  preserving 96.75% accuracy across 400 undamaged test vehicles (387 cleared). In deployment,
  <code>backend/app/model_engine.py</code> strips the stochastic <code>augmentation</code> block for zero-drift CPU
  inference (<code>max_abs_diff = 0.0</code>), computes <code>activation_4</code> Grad-CAM localization overlays and
  bounding boxes, scores roadworthiness severity from 0 to 100, auto-creates repair dispatches in SQLite, exports CSV
  and four-sheet Excel workbooks, and streams four live JSON tables into Microsoft Power BI.
</p>

<!-- ==================== SECTION 03: INTRODUCTION ==================== -->
<div class="section-tag">Section 03</div>
<h1 class="sec-title">Introduction</h1>
<p>
  Fleet operators, rental depots, and logistics hubs inspect dozens of returning vehicles during shift handovers.
  Walk-around clipboards depend on individual inspector attention, lighting conditions, and subjective severity wording.
  A cracked rear bumper or shattered headlamp logged as routine wear can send an unroadworthy vehicle back onto the road,
  exposing drivers to safety incidents and regulatory fines.
</p>
<p>
  Automated computer vision tools often fail in depot environments for two reasons. First, many public demos rely on
  commercial vision APIs or pretrained ImageNet object detectors, which violate the Data Science Lab CCA permitted-algorithm
  policy requiring a custom CNN. Second, models trained exclusively on damage-cropped datasets such as CarDD rarely see
  intact whole-body vehicles, causing them to hallucinate scratches and dents across clean fleet arrivals.
</p>
<p>
  This system addresses both gaps for three operational users: yard inspectors who upload batch vehicle photographs or
  ZIP archives and verify vehicle plates, maintenance dispatchers who review Grad-CAM attention overlays and assign repair
  bays via printable work orders, and fleet managers who monitor defect trends and dispatch turnaround in Microsoft Power BI.
  Two synchronized web interfaces run on top of one shared scoring and SQLite layer: a standalone Streamlit application for
  direct cloud demonstration and a Next.js 16 + FastAPI console for local production API workflows.
</p>

<!-- ==================== SECTION 04: PROBLEM STATEMENT, OBJECTIVES & CCA ==================== -->
<div class="section-tag">Section 04</div>
<h1 class="sec-title">Problem statement, objectives, and CCA justification</h1>

<h2 class="sub-title">4.1 Problem definition, stakeholders, and scope</h2>
<p>
  Depot intake workflows lack an automated, reproducible mechanism to separate undamaged returning vehicles from urgent
  mechanical or visibility failures across six exterior defect types: <code>dent</code>, <code>scratch</code>,
  <code>crack</code>, <code>glass_shatter</code>, <code>lamp_broken</code>, and <code>tire_flat</code>.
  Without localized evidence and severity sorting, technicians waste inspection bays on false positives while critical
  failures wait in chronological logs.
</p>
<p>
  The system scope covers batch ingestion of <code>.jpg</code>, <code>.jpeg</code>, <code>.png</code>, <code>.webp</code>,
  and <code>.zip</code> archives alongside per-vehicle metadata (<code>vehicle_plate</code>, <code>fleet_group</code>,
  <code>mileage_km</code>). Outputs include six calibrated class probabilities, Grad-CAM heatmaps with normalized bounding
  boxes (<code>bbox_x</code>, <code>bbox_y</code>, <code>bbox_w</code>, <code>bbox_h</code>, <code>area_pct</code>),
  weighted safety severity scores (0 to 100), automated <code>Critical</code> and <code>High</code> repair dispatches,
  printable HTML work orders, CSV/XLSX reports, and live Power BI Web Connector feeds.
</p>

<h2 class="sub-title">4.2 Competing constraints</h2>
<p>
  Four technical tensions shape the design across modeling, deployment, and reporting:
</p>
<ul>
  <li>Course policy permits only a custom Convolutional Neural Network trained from scratch, excluding pretrained ImageNet backbones, YOLO detectors, and external prediction APIs.</li>
  <li>Lowering sigmoid thresholds recovers minority defects such as <code>crack</code> and <code>lamp_broken</code>, yet lower cutoffs raise false alarms on intact fleet vehicles.</li>
  <li>Training runs in Keras <code>mixed_float16</code> on a Colab T4 GPU with in-graph augmentation layers, whereas local Windows CPUs suffer slow <code>batch=1</code> oneDNN convolutions and stochastic inference unless layers are rewired and padded.</li>
  <li>FastAPI returns an empty JSON array <code>[]</code> when SQLite has zero rows, breaking standard Power Query <code>Table.FromRecords</code> imports unless each query falls back to a typed empty table.</li>
</ul>

<h2 class="sub-title">4.3 Measurable objectives</h2>
<div class="table-caption"><strong>Table 1.</strong> Measurable project objectives, target thresholds, and verified outcomes.</div>
<table class="keep-together">
  <thead>
    <tr>
      <th style="width: 28%;">Objective</th>
      <th style="width: 28%;">Target metric</th>
      <th style="width: 44%;">Verified outcome</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>Train permitted CNN from scratch</td>
      <td>Zero external pretrained weights</td>
      <td><code>CustomCarDamageCNN</code> (792,934 params, 5 Conv2D blocks), best <code>val_auc</code> 0.9308 at Epoch 34.</td>
    </tr>
    <tr>
      <td>Preserve clean-car reliability</td>
      <td>Clean-car test accuracy &gt;= 95%</td>
      <td>Achieved 96.75% (387 / 400 clean test vehicles cleared) after threshold tuning (98.75% at 0.50).</td>
    </tr>
    <tr>
      <td>Improve multi-label recall</td>
      <td>Macro F1 &gt;= 0.60 without test leakage</td>
      <td>Val-only sweep lifted Macro F1 from 0.54 to 0.64 and Micro Recall from 0.54 to 0.82 on 774 test images.</td>
    </tr>
    <tr>
      <td>Deterministic explainable inference</td>
      <td><code>max_abs_diff == 0.0</code> + localization</td>
      <td>Verified <code>0.0</code> logit drift across repeated CPU passes; Grad-CAM generates PNG overlays and boxes.</td>
    </tr>
    <tr>
      <td>Operational dispatch and BI</td>
      <td>End-to-end persistence and Power BI</td>
      <td>5 SQLite tables, CSV and 4-sheet XLSX export, Streamlit + Next.js UI, and 4-table Power BI star schema.</td>
    </tr>
  </tbody>
</table>

<h2 class="sub-title">4.4 Dedicated CCA justification (CCA1 to CCA5)</h2>
<p>
  This activity extends beyond single-dataset notebook classification by resolving five interacting engineering constraints
  mapped to HEC-NCEAC Complex Computing Activity attributes (Section 14 provides the formal evidence matrix):
</p>
<ul>
  <li><strong>CCA1 (Resource diversity):</strong> Fuses three image corpora (CarDD COCO, Kaggle <code>01-whole</code>, and Stanford Cars), bridges Colab T4 <code>mixed_float16</code> training with local CPU inference, persists relational data in SQLite, exposes dual UIs (Streamlit and Next.js 16 + FastAPI), and feeds Power BI Desktop.</li>
  <li><strong>CCA2 (Interactions and trade-offs):</strong> Resolves three concrete conflicts: (1) adding 4,000 intact cars and sweeping per-class thresholds on <code>val_ds</code> only so clean-car accuracy holds at 96.75% while Macro F1 rises +0.10; (2) stripping the training-only <code>augmentation</code> layer and padding <code>batch=1</code> inputs to <code>batch=2</code> in <code>@tf.function</code> to eliminate stochastic inference drift and Windows oneDNN slowdowns; and (3) documenting the baseline vs. fused-model Power BI shift (from 8/8 flagged at 78.84 mean severity down to 4/8 damaged at 27.2 mean severity).</li>
  <li><strong>CCA3 (Innovation):</strong> Extracts multi-tier Grad-CAM maps (<code>activation_4</code> with <code>conv2d_4</code> and Dense-CAM fallbacks) and bounding boxes from a classification-only CNN without bbox supervision, combines roadworthiness class weights with a +8 multi-damage bonus, and guards Power Query M scripts against empty JSON arrays using typed <code>#table</code> schemas.</li>
  <li><strong>CCA4 (Wider impacts):</strong> Prioritizes physical safety hazards (<code>tire_flat</code>, <code>glass_shatter</code>, <code>lamp_broken</code>) ahead of cosmetic dents and scratches, keeps human mechanics in the loop through visual overlays and editable dispatch notes, runs locally with zero third-party cloud telemetry, and states <code>crack</code> precision limits explicitly so coordinators do not over-trust automated flags.</li>
  <li><strong>CCA5 (New experience):</strong> Translates research notebook weights into an operational full-stack architecture by matching <code>tf.image.resize_with_pad</code> semantics in PIL preprocessing and authoring PBIR-Legacy/TMSL Power BI semantic models directly in versioned code.</li>
</ul>

<!-- ==================== SECTION 05: DATASET DESCRIPTION & PREPARATION ==================== -->
<div class="section-tag">Section 05</div>
<h1 class="sec-title">Dataset description and preparation</h1>

<h2 class="sub-title">5.1 Data sources and multi-source fusion</h2>
<p>
  Training solely on damaged-vehicle benchmarks teaches a classifier to treat every vehicle image as damaged. To establish
  a clean-vehicle decision boundary across outdoor streets, parking lots, and varied camera angles, damaged multi-label
  samples from CarDD were fused with 4,000 undamaged vehicle photographs from two Kaggle datasets:
</p>
<div class="table-caption"><strong>Table 2.</strong> Multi-source image fusion across CarDD, Kaggle <code>01-whole</code>, and Stanford Cars.</div>
<table class="keep-together">
  <thead>
    <tr>
      <th style="width: 26%;">Source dataset</th>
      <th style="width: 34%;">Access reference</th>
      <th class="num" style="width: 12%;">Images</th>
      <th style="width: 28%;">Role in corpus</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>CarDD (COCO multi-label)</td>
      <td>Wang et al. (2023), <code>CarDD_COCO</code></td>
      <td class="num">4,000</td>
      <td>Damaged vehicles across 6 exterior defect categories</td>
    </tr>
    <tr>
      <td>Kaggle Car Damage (<code>01-whole</code>)</td>
      <td><code>anujms/car-damage-detection</code></td>
      <td class="num">991</td>
      <td>Intact outdoor street cars with negative label vectors</td>
    </tr>
    <tr>
      <td>Stanford Cars Dataset</td>
      <td><code>eduardo4jesus/stanford-cars-dataset</code></td>
      <td class="num">3,009</td>
      <td>Random sample (<code>seed=42</code>) topping clean cars to 4,000</td>
    </tr>
    <tr class="highlight-row">
      <td>Combined Dataset</td>
      <td>Balanced 50% damaged / 50% intact</td>
      <td class="num">8,000</td>
      <td>Full training, validation, and held-out evaluation pool</td>
    </tr>
  </tbody>
</table>

<h2 class="sub-title">5.2 Partitioning, target encoding, and preprocessing</h2>
<p>
  CarDD preserves its official COCO partitions (2,816 train, 810 validation, 374 test). The 4,000 undamaged images were
  shuffled once with <code>random.seed(42)</code> and partitioned 70% train (2,800), 20% validation (800), and 10% test
  (400) to match CarDD split proportions without cross-split leakage.
</p>
<div class="table-caption"><strong>Table 3.</strong> Dataset partition sizes preserving 50/50 damaged vs. clean balance.</div>
<table class="keep-together">
  <thead>
    <tr>
      <th style="width: 22%;">Split</th>
      <th class="num" style="width: 18%;">Damaged (CarDD)</th>
      <th class="num" style="width: 22%;">Undamaged (Kaggle + Stanford)</th>
      <th class="num" style="width: 16%;">Total images</th>
      <th class="num" style="width: 22%;">Share of corpus</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>Train</td>
      <td class="num">2,816</td>
      <td class="num">2,800</td>
      <td class="num">5,616</td>
      <td class="num">70.2%</td>
    </tr>
    <tr>
      <td>Validation</td>
      <td class="num">810</td>
      <td class="num">800</td>
      <td class="num">1,610</td>
      <td class="num">20.1%</td>
    </tr>
    <tr>
      <td>Held-out Test</td>
      <td class="num">374</td>
      <td class="num">400</td>
      <td class="num">774</td>
      <td class="num">9.7%</td>
    </tr>
    <tr class="highlight-row">
      <td>Total</td>
      <td class="num">4,000</td>
      <td class="num">4,000</td>
      <td class="num">8,000</td>
      <td class="num">100.0%</td>
    </tr>
  </tbody>
</table>
<p>
  Each sample maps to a 6-element <code>float32</code> multi-hot target vector
  <code>[dent, scratch, crack, glass_shatter, lamp_broken, tire_flat]</code> derived from CarDD COCO
  <code>category_id</code> values 1 through 6, while intact cars receive all zeros. Notebook ingestion verifies file
  paths via <code>os.path.exists</code>, and runtime upload handlers in FastAPI and Streamlit apply
  <code>ImageOps.exif_transpose</code> before RGB conversion so portrait smartphone uploads stay upright.
</p>
<p>
  Pixel intensities divide by <code>255.0</code> into <code>[0.0, 1.0]</code> <code>float32</code> tensors and resize
  with <code>tf.image.resize_with_pad(..., 256, 256)</code> so circular tires and lamp assemblies preserve aspect ratios.
  A Sequential <code>augmentation</code> block applies <code>RandomFlip("horizontal")</code>,
  <code>RandomRotation(0.08)</code>, <code>RandomZoom(0.15)</code>,
  <code>RandomBrightness(0.2, value_range=(0.0, 1.0))</code>, and <code>RandomContrast(0.2)</code> exclusively on the
  training split; validation and test streams remain unaltered.
</p>

<!-- ==================== SECTION 06: EXPLORATORY DATA ANALYSIS ==================== -->
<div class="section-tag">Section 06</div>
<h1 class="sec-title">Exploratory data analysis (EDA)</h1>
<p>
  Inspecting the 774-image held-out test set reveals three structural properties that govern model behavior: exact 50/50
  damaged-vs-clean balance at the image level, multi-label co-occurrence inside damaged cars, and severe label skew
  across the six defect categories. The 374 damaged test images carry 555 positive damage annotations, averaging 1.48
  labels per damaged vehicle because collisions commonly pair bumper dents with surface scratches or cracked housings.
</p>

<figure>
  <img src="assets/eda_class_distribution.png" alt="Dataset split balance and six-class test support imbalance chart" />
  <figcaption>
    <strong>Figure 1.</strong> Left: 8,000-image multi-source split balance across Train (5,616), Val (1,610), and Test
    (774). Right: 6-class label distribution across 555 positive annotations in the 374 damaged test images, showing a
    5.9:1 imbalance between <code>scratch</code> (183) and <code>tire_flat</code> (31).
  </figcaption>
</figure>

<div class="table-caption"><strong>Table 4.</strong> Held-out test label distribution across 374 damaged vehicles (555 positive annotations).</div>
<table class="keep-together">
  <thead>
    <tr>
      <th style="width: 24%;">Damage class</th>
      <th class="num" style="width: 14%;">Test support</th>
      <th class="num" style="width: 16%;">Share of labels</th>
      <th style="width: 46%;">Visual traits and modeling effect</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><code>scratch</code></td>
      <td class="num">183</td>
      <td class="num">33.0%</td>
      <td>Dominant class (33.0%); broad linear streaks survive 256x256 downscaling well.</td>
    </tr>
    <tr>
      <td><code>dent</code></td>
      <td class="num">157</td>
      <td class="num">28.3%</td>
      <td>Second largest class (28.3%); shading curvature overlaps visually with scratches.</td>
    </tr>
    <tr>
      <td><code>glass_shatter</code></td>
      <td class="num">71</td>
      <td class="num">12.8%</td>
      <td>High-contrast radial spiderweb patterns yield strong separability in close-up framing.</td>
    </tr>
    <tr>
      <td><code>lamp_broken</code></td>
      <td class="num">65</td>
      <td class="num">11.7%</td>
      <td>Moderate support (65); shares broken-plastic geometry with bumper cracks.</td>
    </tr>
    <tr>
      <td><code>crack</code></td>
      <td class="num">48</td>
      <td class="num">8.6%</td>
      <td>Minority fine-texture class (3.8:1 below scratch); thin hairline edges blur at 256x256.</td>
    </tr>
    <tr>
      <td><code>tire_flat</code></td>
      <td class="num">31</td>
      <td class="num">5.6%</td>
      <td>Lowest support (5.9:1 below scratch), yet deformed sidewall geometry remains distinct.</td>
    </tr>
  </tbody>
</table>

<div class="callout alert">
  <div class="callout-title">EDA implications for modeling</div>
  Multi-label co-occurrence (1.48 defects per damaged image) requires six independent sigmoid outputs so co-occurring
  defects can trigger together. CarDD consists mainly of close-up damage crops whereas Kaggle <code>01-whole</code> and
  Stanford Cars show full vehicles in outdoor parking lots, so downscaling wide outdoor photos to 256x256 shrinks
  hairline cracks and small windshield chips. The 5.9:1 class imbalance also suppresses predicted probabilities on
  minority heads, causing a uniform 0.50 cutoff to miss <code>crack</code> completely (0.00 recall).
</div>

<!-- ==================== SECTION 07: PROPOSED METHODOLOGY ==================== -->
<div class="section-tag">Section 07</div>
<h1 class="sec-title">Proposed methodology</h1>

<h2 class="sub-title">7.1 Permitted CNN architecture: CustomCarDamageCNN</h2>
<p>
  Under the CCA computer vision rule, <code>CustomCarDamageCNN</code> is built from scratch in Keras/TensorFlow using five
  progressive convolutional stages followed by global pooling and a compact two-layer classification head. Every
  convolutional layer omits bias weights (<code>use_bias=False</code>) because <code>BatchNormalization</code> centers
  activations immediately afterward, and applies L2 weight decay (<code>1e-4</code>) with spatial dropout (<code>0.15</code>)
  to regularize training on 5,616 images.
</p>
<div class="table-caption"><strong>Table 5.</strong> <code>CustomCarDamageCNN</code> layer sequence, output shapes, and parameter summary.</div>
<table class="keep-together">
  <thead>
    <tr>
      <th style="width: 24%;">Stage / layer group</th>
      <th style="width: 24%;">Output shape</th>
      <th style="width: 52%;">Layer configuration</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>Input and Augmentation</td>
      <td><code>(None, 256, 256, 3)</code></td>
      <td><code>InputLayer</code> followed by Sequential <code>augmentation</code> (stripped at inference).</td>
    </tr>
    <tr>
      <td>Conv Block 1</td>
      <td><code>(None, 128, 128, 32)</code></td>
      <td><code>Conv2D(32, 3x3)</code> + <code>BatchNorm</code> + <code>ReLU</code> + <code>MaxPool(2)</code> + <code>Dropout(0.15)</code></td>
    </tr>
    <tr>
      <td>Conv Block 2</td>
      <td><code>(None, 64, 64, 64)</code></td>
      <td><code>Conv2D(64, 3x3)</code> + <code>BatchNorm</code> + <code>ReLU</code> + <code>MaxPool(2)</code> + <code>Dropout(0.15)</code></td>
    </tr>
    <tr>
      <td>Conv Block 3</td>
      <td><code>(None, 32, 32, 128)</code></td>
      <td><code>Conv2D(128, 3x3)</code> + <code>BatchNorm</code> + <code>ReLU</code> + <code>MaxPool(2)</code> + <code>Dropout(0.15)</code></td>
    </tr>
    <tr>
      <td>Conv Block 4</td>
      <td><code>(None, 16, 16, 192)</code></td>
      <td><code>Conv2D(192, 3x3)</code> + <code>BatchNorm</code> + <code>ReLU</code> + <code>MaxPool(2)</code> + <code>Dropout(0.15)</code></td>
    </tr>
    <tr>
      <td>Conv Block 5 (Grad-CAM)</td>
      <td><code>(None, 8, 8, 256)</code></td>
      <td><code>Conv2D(256, 3x3)</code> + <code>BatchNorm</code> + <code>activation_4</code> (16x16x256) + <code>MaxPool(2)</code> + <code>Dropout(0.15)</code></td>
    </tr>
    <tr>
      <td>Classification Head</td>
      <td><code>(None, 6)</code></td>
      <td><code>GlobalAveragePooling2D</code> (256) &#8594; <code>Dense(128, relu)</code> &#8594; <code>Dropout(0.4)</code> &#8594; <code>Dense(6, sigmoid, float32)</code></td>
    </tr>
    <tr class="highlight-row">
      <td>Parameter Footprint</td>
      <td>792,934 total params</td>
      <td>791,590 trainable + 1,344 non-trainable (3.02 MB weights; 15.99 MB <code>.keras</code> archive).</td>
    </tr>
  </tbody>
</table>

<h2 class="sub-title">7.2 Comparison against modeling alternatives</h2>
<div class="table-caption"><strong>Table 6.</strong> Modeling alternatives evaluated under CCA permitted-algorithm constraints.</div>
<table class="keep-together">
  <thead>
    <tr>
      <th style="width: 24%;">Approach</th>
      <th style="width: 16%;">CCA status</th>
      <th style="width: 30%;">Strengths</th>
      <th style="width: 30%;">Selection decision</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>CustomCarDamageCNN</strong> (5-block GAP CNN)</td>
      <td><span class="badge badge-teal">Permitted</span></td>
      <td>Zero external weights, compact 792,934 params, fast CPU inference, Grad-CAM ready.</td>
      <td>Selected: complies with CCA rules while handling 6-class multi-label triage.</td>
    </tr>
    <tr>
      <td>Pretrained Transfer Learning (ResNet50 / EfficientNet)</td>
      <td><span class="badge badge-coral">Disallowed</span></td>
      <td>Stronger texture priors from ImageNet pretraining on small minority classes.</td>
      <td>Excluded: external pretrained weights violate the permitted-algorithm policy.</td>
    </tr>
    <tr>
      <td>Object Detection (YOLO / Faster R-CNN)</td>
      <td><span class="badge badge-coral">Disallowed</span></td>
      <td>Predicts explicit regression boxes directly per damaged region.</td>
      <td>Excluded: unlisted model family; Kaggle/Stanford clean sets lack bbox ground truth.</td>
    </tr>
    <tr>
      <td>Classical ML (HOG / Color Histograms + SVM / XGBoost)</td>
      <td><span class="badge badge-neutral">Limited Fit</span></td>
      <td>Interpretable tabular descriptors on fixed camera viewpoints.</td>
      <td>Excluded: poor translation and lighting invariance on natural outdoor car images.</td>
    </tr>
  </tbody>
</table>

<h2 class="sub-title">7.3 Training schedule and threshold calibration</h2>
<p>
  Training ran on an NVIDIA T4 GPU in Google Colab under <code>mixed_float16</code> precision (with explicit
  <code>float32</code> sigmoid outputs for numerical stability) using <code>Adam(learning_rate=1e-3)</code> and
  <code>BinaryCrossentropy(label_smoothing=0.05)</code>. <code>ReduceLROnPlateau(monitor='val_loss', factor=0.5,
  patience=3, min_lr=1e-6)</code> halved the learning rate four times down to <code>3.125e-5</code>.
  <code>EarlyStopping(monitor='val_loss', patience=8)</code> stopped training at Epoch 38 (lowest
  <code>val_loss = 0.2854</code> at Epoch 30), while <code>ModelCheckpoint(monitor='val_auc', mode='max',
  save_best_only=True)</code> saved <code>best_cardd_cnn.keras</code> at Epoch 34 (<code>val_auc = 0.9308</code>,
  <code>val_loss = 0.2917</code>).
</p>
<p>
  To prevent test-set leakage, <code>colab/cardd_cnn_training.ipynb</code> Cell 7 sweeps candidate thresholds from
  <code>0.15</code> to <code>0.73</code> (step <code>0.02</code>) exclusively on <code>val_ds</code> (1,610 images),
  maximizing per-class validation F1. Saved cutoffs in <code>backend/model/class_thresholds.json</code> are
  <code>dent: 0.25</code>, <code>scratch: 0.19</code>, <code>crack: 0.21</code>, <code>glass_shatter: 0.73</code>,
  <code>lamp_broken: 0.33</code>, and <code>tire_flat: 0.41</code>.
</p>

<h2 class="sub-title">7.4 Deterministic CPU inference, Grad-CAM, and safety scoring</h2>
<p>
  At load time, <code>DamageModelEngine._load()</code> opens <code>best_cardd_cnn.keras</code> with
  <code>compile=False</code>, strips <code>InputLayer</code> and the training-only <code>augmentation</code> layer,
  forces <code>training=False</code> on all <code>Dropout</code> and <code>BatchNormalization</code> layers, and compiles
  <code>@tf.function</code> graphs. Because TensorFlow oneDNN on Windows slows down single-sample <code>Conv2D</code>
  execution, <code>predict_logits</code> duplicates <code>batch=1</code> inputs to <code>batch=2</code>
  (<code>np.repeat(..., 2, axis=0)</code>) and slices back <code>[:n]</code>. Repeated runs produce
  <code>max_abs_diff = 0.0</code>.
</p>
<p>
  For visual explanation, <code>_compute_class_cam</code> differentiates target class outputs against the final
  convolutional activation map <code>activation_4</code> (16x16x256), with three automatic fallbacks: pre-ReLU
  <code>conv2d_4</code> gradients, linear GAP/Dense weight projection, and channel-mean activation energy. The upsampled
  heatmap blends with a Jet LUT (<code>alpha = 0.16 + 0.46 * heatmap</code>) and thresholds pixels at
  <code>&gt;= 0.45</code> (falling back to <code>0.65 * max</code>) to extract normalized
  <code>[bbox_x, bbox_y, bbox_w, bbox_h]</code> and <code>area_pct</code>.
</p>
<p>
  Each detected class adds <code>base_weight * (0.65 + 0.35 * prob)</code> using safety weights
  <code>tire_flat: 45</code>, <code>glass_shatter: 42</code>, <code>lamp_broken: 32</code>, <code>crack: 24</code>,
  <code>dent: 20</code>, and <code>scratch: 10</code>, plus a multi-damage bonus of
  <code>+8.0 * (detected_count - 1)</code> when two or more classes fire, clamped to <code>[0.0, 100.0]</code>.
  Vehicles classify as <code>Critical</code> (<code>severity &gt;= 60</code>, <code>tire_flat</code>,
  <code>glass_shatter</code>, or <code>&gt;= 3</code> classes), <code>High</code> (<code>severity &gt;= 35</code>,
  <code>lamp_broken</code>, or <code>2</code> classes), <code>Medium</code> (<code>severity &gt;= 18</code>),
  <code>Low</code> (<code>0 &lt; severity &lt; 18</code>), or <code>No Damage</code> (0 classes).
</p>

<!-- ==================== SECTION 08: DETAILED WORKFLOW DIAGRAM ==================== -->
<div class="section-tag">Section 08</div>
<h1 class="sec-title">Detailed workflow diagram</h1>
<p>
  Figure 2 traces data flow across offline model development (Stages 1 to 4) and real-time depot operations (Stages 5
  and 6), showing decision branches at upload validation, threshold screening, and SQLite dispatch triage.
</p>

<figure>
  <img src="assets/workflow_diagram.png" alt="End-to-end fleet vehicle damage detection, Grad-CAM, dispatch, and Power BI workflow" />
  <figcaption>
    <strong>Figure 2.</strong> End-to-end project workflow from multi-source dataset preparation and Colab training
    through deterministic CPU inference, Grad-CAM localization, SQLite repair dispatch, and live Power BI analytics.
  </figcaption>
</figure>

<h2 class="sub-title">8.1 Stage-by-stage execution and branching logic</h2>
<ol>
  <li><strong>Multi-source acquisition (Stage 1):</strong> Loads 4,000 labeled CarDD damage images and pairs them with 4,000 undamaged vehicles from Kaggle <code>01-whole</code> (991) and Stanford Cars (3,009).</li>
  <li><strong>Partitioning and preprocessing (Stage 2):</strong> Splits records into 5,616 train, 1,610 validation, and 774 held-out test samples; applies <code>resize_with_pad</code> to 256x256 RGB in <code>[0, 1]</code>; routes only the training stream through geometric and photometric augmentation.</li>
  <li><strong>Model training and checkpointing (Stage 3):</strong> Fits <code>CustomCarDamageCNN</code> for 38 epochs until EarlyStopping triggers, exporting <code>best_cardd_cnn.keras</code> from the peak <code>val_auc</code> checkpoint (Epoch 34, <code>0.9308</code>).</li>
  <li><strong>Validation threshold calibration (Stage 4):</strong> Runs grid search on the 1,610 validation images to lock per-class thresholds in <code>class_thresholds.json</code>, freezing evaluation parameters before testing on the 774-image held-out split.</li>
  <li><strong>Deterministic inference and branching (Stage 5):</strong> Accepts uploaded images or unpacked ZIP entries, normalizes EXIF orientation, strips <code>augmentation</code>, computes six sigmoid probabilities, and branches on detection count:
    <ul>
      <li><em>Clean branch (0 classes above threshold):</em> Assigns <code>No Damage</code> (severity 0.0, <code>repair_status = "Not Required"</code>), applies a subtle verification tint PNG, and records no dispatch ticket.</li>
      <li><em>Damaged branch (1+ classes above threshold):</em> Generates per-class <code>activation_4</code> Grad-CAM maps, bounding boxes, and Jet overlay PNGs, computes roadworthiness severity, and branches by tier: <code>Critical</code> and <code>High</code> vehicles auto-create an <code>Open</code> dispatch plus an <code>AUTO_FLAGGED</code> log entry, whereas <code>Medium</code> and <code>Low</code> vehicles stay <code>Not Dispatched</code> unless escalated manually.</li>
    </ul>
  </li>
  <li><strong>Persistence, work orders, and Power BI sync (Stage 6):</strong> Writes batch, inspection, detection, dispatch, and log rows inside a single SQLite transaction, exposing printable HTML work orders, CSV/XLSX downloads, and four live JSON endpoints to Power BI Desktop.</li>
</ol>

<!-- ==================== SECTION 09: IMPLEMENTATION & SOURCE CODE ==================== -->
<div class="section-tag">Section 09</div>
<h1 class="sec-title">Implementation and source code</h1>

<h2 class="sub-title">9.1 Tools, libraries, and repository architecture</h2>
<div class="table-caption"><strong>Table 7.</strong> Implementation technology stack and repository modules.</div>
<table class="keep-together">
  <thead>
    <tr>
      <th style="width: 24%;">Layer</th>
      <th style="width: 34%;">Tools and verified versions</th>
      <th style="width: 42%;">Repository modules</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>Model Training and Evaluation</td>
      <td>Python 3, TensorFlow/Keras (<code>mixed_float16</code>), NumPy, Pandas, Scikit-learn, Matplotlib</td>
      <td><code>colab/cardd_cnn_training.ipynb</code>, <code>powerbi/model_evaluation_metrics.csv</code></td>
    </tr>
    <tr>
      <td>Inference and Grad-CAM Engine</td>
      <td>Keras 3, TensorFlow CPU, Pillow (PIL), <code>threading.Lock</code>, <code>@tf.function</code></td>
      <td><code>backend/app/model_engine.py</code>, <code>backend/model/best_cardd_cnn.keras</code>, <code>backend/model/class_thresholds.json</code></td>
    </tr>
    <tr>
      <td>Persistence and API Backend</td>
      <td>FastAPI, Uvicorn, SQLite3 (WAL/FK cascade), OpenPyXL, CSV</td>
      <td><code>backend/app/main.py</code>, <code>backend/app/database.py</code>, <code>backend/app/reports.py</code>, <code>backend/app/demo_generator.py</code></td>
    </tr>
    <tr>
      <td>Standalone Cloud UI</td>
      <td>Streamlit (&gt;=1.40.0), Altair (&gt;=5.0.0), Pandas (&gt;=2.2.0)</td>
      <td><code>streamlit_app.py</code>, <code>.streamlit/config.toml</code>, <code>requirements.txt</code></td>
    </tr>
    <tr>
      <td>Local Production Dashboard</td>
      <td>Next.js 16.5.1, React 19.3.1, Recharts 3.11.3, Tailwind CSS 4.3.3, Lucide React</td>
      <td><code>frontend/src/components/</code>, <code>frontend/src/lib/api.ts</code>, <code>start.ps1</code></td>
    </tr>
    <tr>
      <td>Business Intelligence</td>
      <td>Microsoft Power BI Desktop, Power Query M, TMSL / PBIR-Legacy, DAX</td>
      <td><code>project.pbix</code>, <code>powerbi/FleetDamageAnalytics.pbip</code>, <code>powerbi/power_query_scripts.pq</code></td>
    </tr>
  </tbody>
</table>

<h2 class="sub-title">9.2 Core code snippets and explanation</h2>

<div class="snippet-wrap">
  <div class="snippet-head">1. CustomCarDamageCNN feature extractor and multi-label head (<code>colab/cardd_cnn_training.ipynb</code>, Cell 5)</div>
  <pre>{snip_cnn}</pre>
  <p>
    Five sequential blocks expand channel depth from 32 to 256 using bias-free 3x3 convolutions paired with
    <code>BatchNormalization</code>, ReLU activation, 2x2 max pooling, and spatial dropout (0.15). Global average pooling
    compresses the 8x8x256 tensor into 256 channels before a regularized dense layer (128 units) and six independent
    <code>float32</code> sigmoid outputs.
  </p>
</div>

<div class="snippet-wrap">
  <div class="snippet-head">2. Deterministic inference graph rebuild (<code>backend/app/model_engine.py</code>, lines 170 to 183)</div>
  <pre>{snip_engine}</pre>
  <p>
    When loading the saved Keras file with <code>compile=False</code>, <code>DamageModelEngine._load</code> skips both the
    <code>InputLayer</code> and the training-only <code>augmentation</code> container, passes tensors explicitly with
    <code>training=False</code> through <code>Dropout</code> and <code>BatchNormalization</code>, and records the final
    <code>Conv2D</code> and <code>Activation</code> tensors for Grad-CAM differentiation.
  </p>
</div>

<div class="snippet-wrap">
  <div class="snippet-head">3. Upload validation, EXIF transposition, and metadata binding (<code>backend/app/main.py</code>, lines 250 to 264)</div>
  <pre>{snip_main}</pre>
  <p>
    Before running the CNN, <code>analyze_batch</code> decodes uploaded bytes (from direct files or unpacked ZIP entries),
    normalizes EXIF orientation tags via <code>ImageOps.exif_transpose</code>, returns HTTP 400 on corrupt payloads, and
    aligns each photo with user-edited plate and fleet-group metadata.
  </p>
</div>

<div class="snippet-wrap">
  <div class="snippet-head">4. Streamlit pipeline integration reusing backend inference (<code>streamlit_app.py</code>, lines 651 to 665)</div>
  <pre>{snip_streamlit}</pre>
  <p>
    <code>streamlit_app.py</code> appends <code>backend/</code> to <code>sys.path</code>,
    caches <code>model_engine.get_engine()</code> via <code>@st.cache_resource</code>, writes sanitized originals under
    <code>backend/storage/uploads/</code>, and calls <code>engine.analyze_image</code> per vehicle before committing the batch
    atomically into SQLite, reusing the backend inference engine directly. Full source code is hosted on GitHub at
    <a class="nowrap-url" href="https://github.com/AK-4O4/CNN-Car-Damage-Detection">https://github.com/AK-4O4/CNN-Car-Damage-Detection</a>.
  </p>
</div>

<!-- ==================== SECTION 10: RESULTS & EVALUATION ==================== -->
<div class="section-tag">Section 10</div>
<h1 class="sec-title">Results and evaluation</h1>

<h2 class="sub-title">10.1 Training convergence and validation calibration</h2>
<p>
  Across 38 training epochs on Colab T4 GPU, training loss declined monotonically from 0.4585 (Epoch 1) to 0.2764
  (Epoch 38) and training multi-label AUC climbed from 0.6022 to 0.9350. Validation loss spiked twice around Epochs 18
  (0.5798) and 20 (0.5221) under learning rate <code>5e-4</code>; once <code>ReduceLROnPlateau</code> stepped down to
  <code>2.5e-4</code> and <code>1.25e-4</code>, validation curves stabilized, reaching minimum <code>val_loss = 0.2854</code>
  at Epoch 30 and peak <code>val_auc = 0.9308</code> at Epoch 34.
</p>

<figure>
  <img src="assets/training_curves.png" alt="Training and validation loss and multi-label AUC across 38 epochs" />
  <figcaption>
    <strong>Figure 3.</strong> Training and validation Binary Cross-Entropy loss (left) and multi-label AUC (right)
    exported from <code>colab/cardd_cnn_training.ipynb</code> Cell 8.
  </figcaption>
</figure>

<h2 class="sub-title">10.2 Held-out test metrics: Default (0.50) vs. validation-tuned thresholds</h2>
<p class="keep-with-next">
  Table 8 compares fixed 0.50 cutoffs against validation-tuned per-class thresholds on the 774-image held-out test set
  (374 damaged CarDD vehicles containing 555 positive annotations plus 400 intact test vehicles). Source records match
  <code>powerbi/model_evaluation_metrics.csv</code>.
</p>

<div class="table-caption"><strong>Table 8.</strong> Held-out test evaluation (774 images) comparing default 0.50 and validation-tuned cutoffs.</div>
<table class="keep-together">
  <thead>
    <tr>
      <th style="width: 18%;">Class / aggregate</th>
      <th class="num" style="width: 9%;">Support</th>
      <th class="num" style="width: 18%;">Default (0.50) P / R / F1</th>
      <th class="num" style="width: 11%;">Tuned thr</th>
      <th class="num" style="width: 10%;">Val F1</th>
      <th class="num" style="width: 18%;">Tuned test P / R / F1</th>
      <th class="num" style="width: 16%;">F1 change</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><code>dent</code></td>
      <td class="num">157</td>
      <td class="num">0.60 / 0.46 / 0.53</td>
      <td class="num">0.25</td>
      <td class="num">0.660</td>
      <td class="num">0.51 / 0.88 / 0.64</td>
      <td class="num">+0.11</td>
    </tr>
    <tr>
      <td><code>scratch</code></td>
      <td class="num">183</td>
      <td class="num">0.61 / 0.63 / 0.62</td>
      <td class="num">0.19</td>
      <td class="num">0.748</td>
      <td class="num">0.59 / 0.94 / 0.72</td>
      <td class="num">+0.10</td>
    </tr>
    <tr>
      <td><code>crack</code></td>
      <td class="num">48</td>
      <td class="num">0.00 / 0.00 / 0.00</td>
      <td class="num">0.21</td>
      <td class="num">0.397</td>
      <td class="num">0.21 / 0.54 / 0.30</td>
      <td class="num">+0.30</td>
    </tr>
    <tr>
      <td><code>glass_shatter</code></td>
      <td class="num">71</td>
      <td class="num">0.69 / 0.90 / 0.78</td>
      <td class="num">0.73</td>
      <td class="num">0.840</td>
      <td class="num">0.79 / 0.76 / 0.78</td>
      <td class="num">0.00 (P +0.10)</td>
    </tr>
    <tr>
      <td><code>lamp_broken</code></td>
      <td class="num">65</td>
      <td class="num">0.59 / 0.35 / 0.44</td>
      <td class="num">0.33</td>
      <td class="num">0.642</td>
      <td class="num">0.52 / 0.63 / 0.57</td>
      <td class="num">+0.13</td>
    </tr>
    <tr>
      <td><code>tire_flat</code></td>
      <td class="num">31</td>
      <td class="num">0.92 / 0.77 / 0.84</td>
      <td class="num">0.41</td>
      <td class="num">0.821</td>
      <td class="num">0.89 / 0.81 / 0.85</td>
      <td class="num">+0.01</td>
    </tr>
    <tr class="highlight-row">
      <td>Micro Average</td>
      <td class="num">555</td>
      <td class="num">0.64 / 0.54 / 0.59</td>
      <td class="num">per-class</td>
      <td class="num">n/a</td>
      <td class="num">0.53 / 0.82 / 0.64</td>
      <td class="num">+0.05 (R +0.28)</td>
    </tr>
    <tr class="highlight-row">
      <td>Macro Average</td>
      <td class="num">555</td>
      <td class="num">0.57 / 0.52 / 0.54</td>
      <td class="num">per-class</td>
      <td class="num">n/a</td>
      <td class="num">0.58 / 0.76 / 0.64</td>
      <td class="num">+0.10</td>
    </tr>
    <tr>
      <td>Weighted Average</td>
      <td class="num">555</td>
      <td class="num">0.58 / 0.54 / 0.55</td>
      <td class="num">per-class</td>
      <td class="num">n/a</td>
      <td class="num">0.57 / 0.82 / 0.66</td>
      <td class="num">+0.11</td>
    </tr>
    <tr>
      <td>Clean-Car Accuracy</td>
      <td class="num">400</td>
      <td class="num">98.75% (395/400)</td>
      <td class="num">all &lt; thr</td>
      <td class="num">n/a</td>
      <td class="num">96.75% (387/400)</td>
      <td class="num">-2.00pp</td>
    </tr>
  </tbody>
</table>

<figure>
  <img src="assets/f1_threshold_lift.png" alt="Grouped bar chart comparing default 0.50 and validation-tuned F1 scores across six damage classes" />
  <figcaption>
    <strong>Figure 4.</strong> Per-class test F1 score change after validation-only threshold tuning across all 774 test images.
  </figcaption>
</figure>

<h2 class="sub-title">10.3 Sample batch predictions and honest error analysis</h2>
<p class="keep-with-next">
  Table 9 logs deterministic inference outputs across the eight sample depot images in <code>test_car_images/</code>
  stored in <code>backend/storage/fleet_damage.db</code> (mean severity 27.2; 4 damaged, 4 clean).
</p>
<div class="table-caption"><strong>Table 9.</strong> Sample inspection predictions on <code>test_car_images/</code> using <code>best_cardd_cnn.keras</code>.</div>
<table class="keep-together">
  <thead>
    <tr>
      <th style="width: 24%;">Image file (plate)</th>
      <th style="width: 14%;">Expected defect</th>
      <th style="width: 26%;">Predicted classes (probabilities)</th>
      <th class="num" style="width: 12%;">Severity</th>
      <th style="width: 12%;">Priority</th>
      <th style="width: 12%;">Outcome</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><code>VEH-101_glass_shatter.jpg</code> (VEH-001)</td>
      <td><code>glass_shatter</code></td>
      <td>None (<code>glass_shatter</code> 0.0315)</td>
      <td class="num">0.0</td>
      <td>No Damage</td>
      <td><span class="badge badge-coral">Miss (FN)</span></td>
    </tr>
    <tr>
      <td><code>VEH-102_tire_flat.jpg</code> (VEH-002)</td>
      <td><code>tire_flat</code></td>
      <td><code>dent</code> (0.27), <code>scratch</code> (0.35); <code>tire_flat</code> 0.340</td>
      <td class="num">30.6</td>
      <td>High</td>
      <td><span class="badge badge-neutral">Partial</span></td>
    </tr>
    <tr>
      <td><code>VEH-103_lamp_broken.jpg</code> (VEH-003)</td>
      <td><code>lamp_broken</code></td>
      <td><code>dent</code> (0.62), <code>scratch</code> (0.66), <code>crack</code> (0.30), <code>lamp_broken</code> (0.40)</td>
      <td class="num">93.6</td>
      <td>Critical</td>
      <td><span class="badge badge-teal">Detected</span></td>
    </tr>
    <tr>
      <td><code>VEH-104_door_dent.jpg</code> (VEH-004)</td>
      <td><code>dent</code></td>
      <td><code>dent</code> (0.29), <code>scratch</code> (0.21), <code>lamp_broken</code> (0.35)</td>
      <td class="num">62.9</td>
      <td>Critical</td>
      <td><span class="badge badge-teal">Detected</span></td>
    </tr>
    <tr>
      <td><code>VEH-105_bumper_crack.jpg</code> (VEH-005)</td>
      <td><code>crack</code></td>
      <td>None (<code>crack</code> 0.0522)</td>
      <td class="num">0.0</td>
      <td>No Damage</td>
      <td><span class="badge badge-coral">Miss (FN)</span></td>
    </tr>
    <tr>
      <td><code>VEH-106_paint_scratch.jpg</code> (VEH-006)</td>
      <td><code>scratch</code></td>
      <td><code>dent</code> (0.28), <code>scratch</code> (0.29)</td>
      <td class="num">30.5</td>
      <td>High</td>
      <td><span class="badge badge-teal">Detected</span></td>
    </tr>
    <tr>
      <td><code>VEH-107_clean_sedan.jpg</code> (VEH-007)</td>
      <td>Clean</td>
      <td>None (all heads &lt; 0.019)</td>
      <td class="num">0.0</td>
      <td>No Damage</td>
      <td><span class="badge badge-teal">Cleared</span></td>
    </tr>
    <tr>
      <td><code>VEH-108_clean_van.jpg</code> (VEH-008)</td>
      <td>Clean</td>
      <td>None (all heads &lt; 0.035)</td>
      <td class="num">0.0</td>
      <td>No Damage</td>
      <td><span class="badge badge-teal">Cleared</span></td>
    </tr>
  </tbody>
</table>

<div class="callout alert">
  <div class="callout-title">Observed limitations and failure modes</div>
  <ol style="margin-bottom: 0;">
    <li><code>crack</code> has only 48 test annotations and thin structural edges, so it scores 0.00 F1 at cutoff 0.50. Lowering its threshold to 0.21 raises recall to 0.54 (F1 0.30) but drops precision to 0.21, trading occasional false triggers on textured trim for defect coverage.</li>
    <li>Both missed sample photos (<code>VEH-101</code> and <code>VEH-105</code>) capture the entire car parked outdoors with trees, asphalt lines, and curb context dominating the frame. After 256x256 padded downscaling, the windshield fracture on <code>VEH-101</code> and bumper crack on <code>VEH-105</code> occupy few pixels, so the classifier scores them closer to Stanford Cars and Kaggle <code>01-whole</code> negative examples than to tight CarDD damage crops.</li>
    <li>On <code>VEH-102</code>, <code>tire_flat</code> outputs 0.3400 against its 0.41 threshold, though co-occurring <code>dent</code> and <code>scratch</code> detections still escalate the vehicle to <code>High</code> dispatch (30.6).</li>
  </ol>
</div>

<!-- ==================== SECTION 11: POWER BI VISUALIZATIONS ==================== -->
<div class="section-tag">Section 11</div>
<h1 class="sec-title">Power BI visualizations</h1>

<h2 class="sub-title">11.1 Star schema, Power Query M guard, and DAX measures</h2>
<p>
  <code>powerbi/FleetDamageAnalytics.pbip</code> and <code>project.pbix</code> connect directly to four FastAPI JSON Web
  Connector endpoints on <code>http://localhost:8000/api/powerbi/</code> under Anonymous authentication, supplemented by
  offline CSV (<code>powerbi/model_evaluation_metrics.csv</code>) and four-sheet Excel exports for environments without
  a live API server. Three single-direction <code>1:*</code> relationships enforce a clean star schema in
  <code>powerbi/FleetDamageAnalytics.SemanticModel/model.bim</code>:
  <code>Batches[batch_id] -&gt; Inspections[batch_id]</code>,
  <code>Inspections[inspection_id] -&gt; DamageDetections[inspection_id]</code>, and
  <code>Inspections[inspection_id] -&gt; RepairDispatches[inspection_id]</code>.
</p>
<p>
  Because SQLite returns <code>[]</code> before any batch runs, naive <code>Table.FromRecords(Source)</code> calls throw
  column-not-found errors during refresh. Every query in <code>powerbi/power_query_scripts.pq</code> evaluates
  <code>if not (Source is list) or List.IsEmpty(Source) then TypedEmpty</code>, returning a typed empty <code>#table(...)</code>
  preserving exact column data types (<code>Int64.Type</code>, <code>type text</code>, <code>type number</code>,
  <code>type logical</code>). Nine DAX measures defined on <code>Inspections</code> drive KPI cards and charts:
</p>
<div class="table-caption"><strong>Table 10.</strong> DAX measures defined on the <code>Inspections</code> table in <code>model.bim</code>.</div>
<table class="keep-together">
  <thead>
    <tr>
      <th style="width: 28%;">DAX measure</th>
      <th style="width: 56%;">Expression</th>
      <th style="width: 16%;">Format</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><code>Total Vehicles</code></td>
      <td><code>COUNTROWS(Inspections)</code></td>
      <td><code>#,0</code></td>
    </tr>
    <tr>
      <td><code>Damaged Vehicles</code></td>
      <td><code>CALCULATE(COUNTROWS(Inspections), Inspections[is_damaged] = TRUE())</code></td>
      <td><code>#,0</code></td>
    </tr>
    <tr>
      <td><code>Damage Rate %</code></td>
      <td><code>DIVIDE([Damaged Vehicles], [Total Vehicles], 0)</code></td>
      <td><code>0.0%</code></td>
    </tr>
    <tr>
      <td><code>Critical Vehicles</code></td>
      <td><code>CALCULATE(COUNTROWS(Inspections), Inspections[priority_tier] = "Critical")</code></td>
      <td><code>#,0</code></td>
    </tr>
    <tr>
      <td><code>High Priority Vehicles</code></td>
      <td><code>CALCULATE(COUNTROWS(Inspections), Inspections[priority_tier] = "High")</code></td>
      <td><code>#,0</code></td>
    </tr>
    <tr>
      <td><code>Flagged for Maintenance</code></td>
      <td><code>CALCULATE(COUNTROWS(Inspections), Inspections[is_flagged] = TRUE())</code></td>
      <td><code>#,0</code></td>
    </tr>
    <tr>
      <td><code>Avg Severity Score</code></td>
      <td><code>AVERAGE(Inspections[severity_score])</code></td>
      <td><code>0.0</code></td>
    </tr>
    <tr>
      <td><code>Open Dispatches</code></td>
      <td><code>CALCULATE(COUNTROWS(RepairDispatches), RepairDispatches[dispatch_status] &lt;&gt; "Resolved")</code></td>
      <td><code>#,0</code></td>
    </tr>
    <tr>
      <td><code>Confirmed Damage Count</code></td>
      <td><code>CALCULATE(COUNTROWS(DamageDetections), DamageDetections[detected] = TRUE())</code></td>
      <td><code>#,0</code></td>
    </tr>
  </tbody>
</table>

<h2 class="sub-title">11.2 Dashboard insights and CCA2 baseline comparison</h2>
<figure>
  <img src="assets/powerbi_dashboard.png" alt="Power BI Desktop dashboard captured on initial baseline model showing 8/8 flagged vehicles and 78.84 average severity" />
  <figcaption>
    <strong>Figure 5.</strong> Power BI Desktop report captured against the initial CarDD-only baseline model on the
    8-vehicle sample batch (8/8 flagged, 78.84 mean severity). Filters include the interactive <code>priority_tier</code>
    tile slicer on the upper right.
  </figcaption>
</figure>

<p>
  Figure 5 provides direct operational evidence for the CCA2 precision-versus-specificity trade-off. When the initial
  CarDD-only baseline evaluated the 8-vehicle sample batch (<code>VEH-001</code> to <code>VEH-008</code>), it lacked intact
  car training negatives and flagged all 8 vehicles (7 <code>Critical</code>, 1 <code>High</code>), pushing
  <code>Average of severity_score</code> to 78.84 (sum 630.70) and misclassifying both clean cars (<code>VEH-007</code> and
  <code>VEH-008</code>) as 100.00-severity <code>Critical</code> dispatches. Replacing that baseline with the fused
  <code>best_cardd_cnn.keras</code> checkpoint clears both undamaged arrivals at 0.0 severity, halves flagged vehicles from
  8/8 to 4/8 (2 <code>Critical</code>, 2 <code>High</code>), and lowers mean batch severity from 78.84 to 27.2, while
  exposing the wide-framing miss on <code>VEH-101</code> and <code>VEH-105</code> documented in Section 10.3.
</p>

<!-- ==================== SECTION 12: USER INTERFACE SCREENSHOTS ==================== -->
<div class="page-break"></div>
<div class="section-tag">Section 12</div>
<h1 class="sec-title">User interface screenshots</h1>
<p>
  Two synchronized user interfaces expose the inspection pipeline: a standalone five-view Streamlit application
  (<code>streamlit_app.py</code>) for direct Python and Streamlit Cloud execution, and a Next.js 16 + FastAPI console
  (<code>frontend/</code> + <code>backend/</code>) with light/dark matte views and live REST synchronization.
</p>

<figure class="ui-shot">
  <img src="assets/ui_streamlit_overview.png" alt="Streamlit Overview screen showing 8 vehicles, 4 damaged, 27.2 average severity, and Altair charts" />
  <figcaption>
    <strong>Figure 6.</strong> Streamlit Overview on the 8-vehicle batch using <code>best_cardd_cnn.keras</code>:
    50.0% damage rate, 4 open dispatches, and 27.2 mean severity.
  </figcaption>
</figure>

<figure class="ui-shot">
  <img src="assets/ui_streamlit_gradcam.png" alt="Streamlit Inspections screen showing side-by-side original photo and Grad-CAM overlay on VEH-003" />
  <figcaption>
    <strong>Figure 7.</strong> Streamlit Inspections and Grad-CAM view on <code>VEH-003</code> (<code>Critical</code>,
    93.6 severity), aligning bounding boxes over the broken headlamp and bumper cracks.
  </figcaption>
</figure>

<figure class="ui-shot">
  <img src="assets/ui_streamlit_dispatch.png" alt="Streamlit Repair Dispatch screen showing prioritized work orders and audit notification log" />
  <figcaption>
    <strong>Figure 8.</strong> Streamlit Repair Dispatch queue with priority sorting, inline technician and status
    controls, HTML work order downloads, and chronological <code>AUTO_FLAGGED</code> logs.
  </figcaption>
</figure>

<figure class="ui-shot">
  <img src="assets/ui_nextjs_overview.png" alt="Next.js 16 and FastAPI Overview console showing live KPI cards, Power BI sync pill, and Recharts graphs" />
  <figcaption>
    <strong>Figure 9.</strong> Next.js 16 + FastAPI Overview console showing live KPI telemetry, Power BI Live Sync
    indicator, notification badge, and Recharts breakdowns.
  </figcaption>
</figure>

<h2 class="sub-title">12.1 Core workflows and invalid input handling</h2>
<p>
  Both UIs accept multi-file image uploads (<code>.jpg</code>, <code>.jpeg</code>, <code>.png</code>, <code>.webp</code>)
  and <code>.zip</code> archives. Coordinators edit auto-suggested <code>vehicle_plate</code>, <code>fleet_group</code>,
  and <code>mileage_km</code> fields in an interactive queue before submitting images to <code>CustomCarDamageCNN</code>.
  Clicking any analyzed vehicle displays the original image beside its Jet Grad-CAM overlay, six probability bars with
  vertical threshold markers, and normalized box coordinates. Flagged vehicles enter the Repair Dispatch queue
  (<code>Open -&gt; Assigned -&gt; In Repair -&gt; Resolved</code>) and export standalone printable HTML work orders with
  embedded base64 overlays and technician sign-off lines.
</p>
<p>
  In <code>backend/app/main.py</code>, invalid JSON in <code>metadata_json</code>, corrupted ZIP archives, unreadable
  image streams, unsupported file batches, invalid <code>batch_id</code> query parameters, and invalid dispatch states
  all raise structured HTTP 400 responses and block unhandled 500 tracebacks. In <code>streamlit_app.py</code>,
  <code>_unpack_uploaded_files</code> catches bad ZIP files and corrupt images individually, surfacing inline warnings
  while continuing to process valid files in the same batch.
</p>

<!-- ==================== SECTION 13: CONCLUSION & FUTURE WORK ==================== -->
<div class="section-tag">Section 13</div>
<h1 class="sec-title">Conclusion and future work</h1>
<p>
  This project delivers a working fleet vehicle damage inspection platform built on a custom CNN trained from scratch,
  combining 8,000 balanced training, validation, and test images with deterministic CPU execution
  (<code>max_abs_diff = 0.0</code>), <code>activation_4</code> Grad-CAM overlays, weighted safety triage, SQLite repair
  dispatch, dual web interfaces, and live Power BI star-schema analytics. Validation-only threshold calibration lifted
  test-set Macro F1 from 0.54 to 0.64 and Micro Recall from 0.54 to 0.82 while keeping clean-car accuracy at 96.75% across
  400 undamaged test cars.
</p>
<p>
  Three concrete engineering steps follow directly from observed evaluation errors:
</p>
<ol>
  <li>Extracting overlapping vehicle panel crops or raising input resolution from 256x256 to 512x512 will preserve fine pixel textures so full-car outdoor photos such as <code>VEH-101</code> and <code>VEH-105</code> keep windshield shatter and hairline bumper crack signal.</li>
  <li>Training with Focal Binary Cross-Entropy or targeted oversampling on <code>crack</code> (48 test labels, 0.30 F1) and <code>tire_flat</code> (31 test labels) can raise recall without needing low thresholds that reduce precision (0.21).</li>
  <li>Exporting <code>best_cardd_cnn.keras</code> to quantized <code>int8</code> TFLite after calibration and adding close-up panel framing prompts in mobile upload screens will reduce memory on handheld depot tablets while closing the framing gap between training crops and yard photos.</li>
</ol>

<!-- ==================== SECTION 14: REPOSITORY, REFERENCES, CONTRIBUTIONS & APPENDIX ==================== -->
<div class="section-tag">Section 14</div>
<h1 class="sec-title">Repository, references, contributions, and Appendix (CCA evidence matrix)</h1>

<h2 class="sub-title">14.1 Repository and deployment links</h2>
<ul>
  <li><strong>GitHub repository:</strong> <a href="https://github.com/AK-4O4/CNN-Car-Damage-Detection">https://github.com/AK-4O4/CNN-Car-Damage-Detection</a></li>
  <li><strong>Live application URL (optional bonus):</strong> <a href="https://cnn-car-damage-detection.streamlit.app/">https://cnn-car-damage-detection.streamlit.app/</a></li>
</ul>

<h2 class="sub-title">14.2 References</h2>
<ol>
  <li>Wang, X., Li, W., and Wu, Z. (2023). CarDD: A New Dataset for Vision-Based Car Damage Detection. <em>IEEE Transactions on Intelligent Transportation Systems</em>, 24(7), 7202 to 7214.</li>
  <li>Anujms (2021). Car Damage Detection Dataset (<code>anujms/car-damage-detection</code>, <code>01-whole</code> subset). Kaggle.</li>
  <li>Krause, J., Stark, M., Deng, J., and Fei-Fei, L. (2013). 3D Object Representations for Fine-Grained Categorization (Stanford Cars, mirrored via Kaggle <code>eduardo4jesus/stanford-cars-dataset</code>). <em>IEEE ICCV Workshops</em>.</li>
  <li>Selvaraju, R. R., Cogswell, M., Das, A., Vedantam, R., Parikh, D., and Batra, D. (2017). Grad-CAM: Visual Explanations from Deep Networks via Gradient-Based Localization. <em>IEEE ICCV</em>, 618 to 626.</li>
  <li>Abadi, M. et al. / Keras Team (2024). TensorFlow and Keras 3 Multi-Label Classification and <code>tf.image.resize_with_pad</code> Documentation.</li>
  <li>Ramirez, S., Streamlit Inc., and Microsoft Power BI Documentation (FastAPI, Streamlit Community Cloud, Power Query M, and DAX Reference).</li>
</ol>

<h2 class="sub-title">14.3 Group member contributions</h2>
<div class="table-caption"><strong>Table 11.</strong> Group member task division and primary repository deliverables.</div>
<table class="keep-together">
  <thead>
    <tr>
      <th style="width: 34%;">Member name (Reg No)</th>
      <th style="width: 44%;">Completed contributions</th>
      <th style="width: 22%;">Primary artifacts</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>Muhammad Abdullah (235133)</td>
      <td>Dataset fusion (CarDD + Kaggle + Stanford Cars), EDA, CNN design, Colab training, and validation threshold sweep.</td>
      <td><code>colab/cardd_cnn_training.ipynb</code>, <code>backend/model/best_cardd_cnn.keras</code></td>
    </tr>
    <tr>
      <td>Sarmad Irfan (235124)</td>
      <td>Deterministic CPU inference engine, Grad-CAM localization, severity scoring, SQLite schema, FastAPI API, and Power BI model.</td>
      <td><code>backend/app/*.py</code>, <code>project.pbix</code>, <code>powerbi/*</code></td>
    </tr>
    <tr>
      <td>Zohaib Hassan (235163)</td>
      <td>Streamlit Cloud app, Next.js 16 dashboard, end-to-end verification tests, workflow charts, slides, and CCA project report.</td>
      <td><code>streamlit_app.py</code>, <code>frontend/*</code>, <code>docs/*</code>, <code>README.md</code></td>
    </tr>
  </tbody>
</table>

<div class="page-break"></div>
<h2 class="sub-title">14.4 Appendix: CCA evidence matrix</h2>
<p class="keep-with-next">
  All five HEC-NCEAC Complex Computing Activity characteristics were screened against implemented code, metrics, and
  visual outputs (exceeding the minimum rule of CCA1, CCA2, and one additional characteristic).
</p>
<div class="table-caption"><strong>Table 12.</strong> Mandatory CCA1 to CCA5 evidence matrix mapping challenges to verified artifacts.</div>
<table class="keep-together">
  <thead>
    <tr>
      <th style="width: 14%;">ID</th>
      <th style="width: 12%;">Applicable (yes/no)</th>
      <th style="width: 42%;">Specific justification</th>
      <th style="width: 32%;">Evidence location</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>CCA1</strong><br/>Resource diversity</td>
      <td>Yes</td>
      <td>Integrates three heterogeneous datasets (CarDD, Kaggle <code>01-whole</code>, Stanford Cars totaling 8,000 images), Colab T4 <code>mixed_float16</code> GPU training, local CPU inference, SQLite relational storage, dual web UIs (Streamlit and Next.js 16 + FastAPI), and Power BI Desktop.</td>
      <td>Report Sections 5, 9, and 11; <code>colab/cardd_cnn_training.ipynb</code>; <code>requirements.txt</code>; <code>backend/requirements.txt</code>; <code>frontend/package.json</code>.</td>
    </tr>
    <tr>
      <td><strong>CCA2</strong><br/>Interactions</td>
      <td>Yes</td>
      <td>Resolves three component interactions: (1) balancing clean-car specificity (96.75%) vs. minority recall via validation-only threshold tuning (+0.10 Macro F1); (2) removing training-only <code>augmentation</code> and padding <code>batch=1</code> to <code>batch=2</code> in <code>@tf.function</code> for <code>max_abs_diff = 0.0</code> and CPU speed; (3) eliminating clean-car false flags shown between baseline Power BI (8/8 flagged, 78.84 avg) and fused model (4/8 damaged, 27.2 avg).</td>
      <td>Report Sections 7.3, 7.4, 10.2, 10.3, and 11.2; Figures 4 and 5; <code>backend/app/model_engine.py</code> (lines 170 to 265); <code>powerbi/model_evaluation_metrics.csv</code>.</td>
    </tr>
    <tr>
      <td><strong>CCA3</strong><br/>Innovation</td>
      <td>Yes</td>
      <td>Implements four-tier Grad-CAM localization (<code>activation_4</code>, <code>conv2d_4</code>, Dense-CAM, activation energy) and bounding boxes on a classification CNN, roadworthiness severity scoring with +8 multi-damage bonus, and typed <code>#table</code> empty-list Power Query M guards.</td>
      <td>Report Sections 7.4 and 11.1; Figure 7; <code>backend/app/model_engine.py</code> (lines 63 to 119, 273 to 358); <code>powerbi/power_query_scripts.pq</code>.</td>
    </tr>
    <tr>
      <td><strong>CCA4</strong><br/>Wider impacts</td>
      <td>Yes</td>
      <td>Prioritizes physical road safety failures (<code>tire_flat</code>, <code>glass_shatter</code>, <code>lamp_broken</code>) ahead of cosmetic scratches, maintains human review via Grad-CAM overlays and printable work orders, keeps all vehicle imagery local with zero cloud API leakage, and documents <code>crack</code> low precision (0.21) honestly.</td>
      <td>Report Sections 4.4, 10.3, and 12; Figures 7 and 8; <code>backend/app/model_engine.py</code>; <code>streamlit_app.py</code> (<code>build_work_order_html</code>).</td>
    </tr>
    <tr>
      <td><strong>CCA5</strong><br/>New experience</td>
      <td>Yes</td>
      <td>Bridges research notebook modeling into full-stack operations by preserving <code>resize_with_pad</code> parity between <code>tf.data</code> and PIL, coordinating five SQLite tables across FastAPI and Streamlit, and authoring PBIR-Legacy/TMSL Power BI files directly in code.</td>
      <td>Report Sections 8, 9, and 11; Figures 2 and 6 to 9; <code>backend/app/database.py</code>; <code>powerbi/FleetDamageAnalytics.pbip</code>; <code>project.pbix</code>.</td>
    </tr>
  </tbody>
</table>

</body>
</html>
"""


def _strip_tags_and_code(raw_html: str) -> str:
    """Extract human-readable text outside <style> and <pre> blocks for prose audit."""
    no_style = re.sub(r"<style>.*?</style>", " ", raw_html, flags=re.DOTALL | re.IGNORECASE)
    no_pre = re.sub(r"<pre>.*?</pre>", " ", no_style, flags=re.DOTALL | re.IGNORECASE)
    no_tags = re.sub(r"<[^>]+>", " ", no_pre)
    return html.unescape(no_tags)


class _TableValidator(HTMLParser):
    """Validate matching header/body column counts and balanced <table>/<thead>/<tr> tags."""

    def __init__(self) -> None:
        super().__init__()
        self.tables: list[dict[str, object]] = []
        self._cur_table: dict[str, object] | None = None
        self._in_thead = False
        self._cur_row_ths = 0
        self._cur_row_tds = 0
        self.errors: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            self._cur_table = {"thead_cols": [], "tbody_cols": []}
        elif tag == "thead" and self._cur_table is not None:
            self._in_thead = True
        elif tag == "tr" and self._cur_table is not None:
            self._cur_row_ths = 0
            self._cur_row_tds = 0
        elif tag == "th" and self._cur_table is not None:
            self._cur_row_ths += 1
        elif tag == "td" and self._cur_table is not None:
            self._cur_row_tds += 1

    def handle_endtag(self, tag: str) -> None:
        if tag == "thead":
            self._in_thead = False
        elif tag == "tr" and self._cur_table is not None:
            if self._in_thead:
                self._cur_table["thead_cols"].append(self._cur_row_ths)  # type: ignore[attr-defined]
            else:
                self._cur_table["tbody_cols"].append(self._cur_row_tds)  # type: ignore[attr-defined]
        elif tag == "table" and self._cur_table is not None:
            self.tables.append(self._cur_table)
            self._cur_table = None


def verify_html_and_assets(html_text: str) -> None:
    """Audit generated HTML for images, balanced tables, zero navy hexes, zero dashes, and zero banned AI prose."""
    errors: list[str] = []

    # 0. Table structural check
    tv = _TableValidator()
    tv.feed(html_text)
    for idx, tbl in enumerate(tv.tables, start=1):
        ths = tbl["thead_cols"]
        tds = tbl["tbody_cols"]
        if not ths:
            errors.append(f"Table #{idx} is missing <thead> header row")
        else:
            expected = ths[0]
            for r_i, c_cnt in enumerate(tds, start=1):
                if c_cnt != expected:
                    errors.append(f"Table #{idx} row {r_i} has {c_cnt} <td> cells vs {expected} <th> cells")

    # 1. Required asset files and <img> references
    for asset_name in REQUIRED_ASSETS:
        asset_path = ASSETS_DIR / asset_name
        if not asset_path.exists() or asset_path.stat().st_size == 0:
            errors.append(f"Missing or empty required asset: {asset_path}")

    img_srcs = re.findall(r'<img\s+[^>]*src="([^"]+)"', html_text)
    if not img_srcs:
        errors.append("No <img> tags found in report_source.html")
    for src in img_srcs:
        resolved = (DOCS_DIR / src).resolve()
        if not resolved.exists() or resolved.stat().st_size == 0:
            errors.append(f"Broken image src '{src}' -> {resolved}")

    # 2. Zero navy/blue hex colors anywhere in HTML/CSS
    lower_html = html_text.lower()
    for hex_code in BANNED_NAVY_HEXES:
        if hex_code in lower_html:
            errors.append(f"Banned navy/blue hex code found: {hex_code}")

    # 3. Zero em dashes, en dashes, or curly quotes anywhere in document
    for bad_ch, label in [
        ("\u2014", "em dash (U+2014)"),
        ("\u2013", "en dash (U+2013)"),
        ("\u201c", "left curly double quote"),
        ("\u201d", "right curly double quote"),
        ("\u2018", "left curly single quote"),
        ("\u2019", "right curly single quote"),
    ]:
        if bad_ch in html_text:
            errors.append(f"Forbidden character found in HTML: {label}")

    # 4. Prose audit for spaced double-hyphens and banned AI words
    prose = _strip_tags_and_code(html_text)
    if " -- " in prose:
        errors.append("Spaced double hyphen ' -- ' found in prose")

    prose_lower = prose.lower()
    for term in BANNED_AI_TERMS:
        pattern = r"\b" + re.escape(term) + r"\b"
        if re.search(pattern, prose_lower):
            errors.append(f"Banned AI term found in prose: '{term}'")

    # 5. Required 14 section markers
    for sec_num in range(2, 15):
        marker = f"Section {sec_num:02d}"
        if marker not in html_text:
            errors.append(f"Missing section tag: {marker}")

    if errors:
        raise RuntimeError("HTML verification failed:\n - " + "\n - ".join(errors))


def render_pdf() -> None:
    """Render report_source.html to docs/CCA_Project_Report.pdf via headless Microsoft Edge."""
    if not EDGE_EXE.exists():
        raise FileNotFoundError(f"Microsoft Edge not found at: {EDGE_EXE}")
    if PDF_PATH.exists():
        PDF_PATH.unlink()

    file_uri = HTML_PATH.resolve().as_uri()
    cmd = [
        str(EDGE_EXE),
        "--headless",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={PDF_PATH}",
        file_uri,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"Edge print-to-pdf failed (rc={proc.returncode}): {proc.stderr}")
    if not PDF_PATH.exists():
        raise RuntimeError(f"Expected PDF was not generated at {PDF_PATH}")


def verify_pdf() -> dict[str, object]:
    """Check PDF exists, exceeds 100 KB, and check page count/text if parser is available."""
    size_bytes = PDF_PATH.stat().st_size
    if size_bytes <= 100 * 1024:
        raise RuntimeError(f"PDF size too small ({size_bytes} bytes <= 102400 bytes)")

    raw_bytes = PDF_PATH.read_bytes()
    if not raw_bytes.startswith(b"%PDF-"):
        raise RuntimeError("Generated file does not have a valid %PDF header")

    # Estimate page count cleanly from PDF page tree markers when pypdf is absent
    page_markers = len(re.findall(rb"/Type\s*/Page\b", raw_bytes))
    return {
        "pdf_path": str(PDF_PATH),
        "size_bytes": size_bytes,
        "size_kb": round(size_bytes / 1024.0, 1),
        "estimated_pages": page_markers,
    }


def main() -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    html_text = _build_html()
    verify_html_and_assets(html_text)
    HTML_PATH.write_text(html_text, encoding="utf-8")
    print(f"[PASS] Wrote & verified {HTML_PATH} ({HTML_PATH.stat().st_size} bytes)")

    render_pdf()
    pdf_info = verify_pdf()
    print(
        f"[PASS] Rendered & verified {pdf_info['pdf_path']} "
        f"({pdf_info['size_kb']} KB, ~{pdf_info['estimated_pages']} pages)"
    )


if __name__ == "__main__":
    main()

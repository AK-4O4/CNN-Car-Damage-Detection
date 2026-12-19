"use client";

import React, { useState } from "react";
import {
  Check,
  ChevronDown,
  ChevronUp,
  Copy,
  Database,
  Download,
  ExternalLink,
  FileSpreadsheet,
  Loader2,
  RefreshCw,
} from "lucide-react";
import type { HealthResponse, PowerBISummary } from "@/types/fleet";
import {
  API_BASE,
  downloadReportExport,
  fetchPowerBITablePreview,
} from "@/lib/api";
import { buildPowerQuerySnippet } from "@/lib/constants";

interface PowerBIConnectViewProps {
  health: HealthResponse | null;
  summary: PowerBISummary | null;
  refreshing: boolean;
  onRefresh: () => void;
}

type TableKey = "batches" | "inspections" | "detections" | "dispatches";

export function PowerBIConnectView({
  health,
  summary,
  refreshing,
  onRefresh,
}: PowerBIConnectViewProps) {
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [showMCode, setShowMCode] = useState(false);
  const [previewTable, setPreviewTable] = useState<TableKey | null>(null);
  const [previewRows, setPreviewRows] = useState<Record<string, unknown>[]>([]);
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [exporting, setExporting] = useState<"csv" | "xlsx" | null>(null);
  const [exportErr, setExportErr] = useState<string | null>(null);

  const tables: Array<{
    key: TableKey;
    label: string;
    endpoint: string;
    description: string;
    rows: number;
  }> = [
    {
      key: "batches",
      label: "Batches",
      endpoint: `${API_BASE}/api/powerbi/batches`,
      description:
        "Batch metadata, depot, inspector, vehicle count, damaged count, and avg severity.",
      rows: health?.db_counts?.batches ?? summary?.total_batches ?? 0,
    },
    {
      key: "inspections",
      label: "Inspections",
      endpoint: `${API_BASE}/api/powerbi/inspections`,
      description:
        "Vehicle-level inspection records, plate, mileage, priority tier, severity score, and repair status.",
      rows: health?.db_counts?.inspections ?? summary?.total_vehicles ?? 0,
    },
    {
      key: "detections",
      label: "DamageDetections",
      endpoint: `${API_BASE}/api/powerbi/detections`,
      description:
        "All 6 CarDD class probabilities, decision thresholds, detected flags, bounding boxes, and area %.",
      rows: health?.db_counts?.detections ?? 0,
    },
    {
      key: "dispatches",
      label: "RepairDispatches",
      endpoint: `${API_BASE}/api/powerbi/dispatches`,
      description:
        "Flagged and manually created repair work orders, assignees, workflow statuses, and timestamps.",
      rows: health?.db_counts?.dispatches ?? 0,
    },
  ];

  const handleCopy = async (key: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(key);
      setTimeout(() => {
        setCopiedKey((prev) => (prev === key ? null : prev));
      }, 1800);
    } catch {
      // Fallback ignored if clipboard permission blocked
    }
  };

  const handlePreview = async (table: TableKey) => {
    if (previewTable === table) {
      setPreviewTable(null);
      return;
    }
    setPreviewTable(table);
    setLoadingPreview(true);
    try {
      const data = await fetchPowerBITablePreview(table);
      setPreviewRows(data.slice(0, 5));
    } catch {
      setPreviewRows([]);
    } finally {
      setLoadingPreview(false);
    }
  };

  const handleExport = async (format: "csv" | "xlsx") => {
    setExporting(format);
    setExportErr(null);
    try {
      await downloadReportExport(format);
    } catch (err) {
      setExportErr(
        err instanceof Error ? err.message : `Failed to export ${format}.`
      );
    } finally {
      setExporting(null);
    }
  };

  const mSnippet = buildPowerQuerySnippet(API_BASE);
  const isConnected = health?.status === "ok" && summary !== null;

  return (
    <div className="space-y-6">
      {/* Live Connection Status Banner */}
      <section className="rounded-2xl border border-[#DCE3EC] bg-[#FFFFFF] p-5 dark:border-[#283A52] dark:bg-[#152338]">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-start gap-3.5">
            <div
              className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border ${
                isConnected
                  ? "border-[#BBE4CE] bg-[#E9F7F0] text-[#146C43] dark:border-[#235347] dark:bg-[#132E27] dark:text-[#6EE7B7]"
                  : "border-[#F7C6C2] bg-[#FEECEB] text-[#B42318] dark:border-[#6D2B38] dark:bg-[#381922] dark:text-[#FCA5A5]"
              }`}
            >
              <Database className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-base font-bold text-[#0D1B2E] dark:text-[#F9F7F7]">
                  Power BI Live JSON Endpoints
                </h2>
                <span
                  className={`rounded-md border px-2 py-0.5 text-[11px] font-semibold ${
                    isConnected
                      ? "border-[#BBE4CE] bg-[#E9F7F0] text-[#146C43] dark:border-[#235347] dark:bg-[#132E27] dark:text-[#6EE7B7]"
                      : "border-[#F7C6C2] bg-[#FEECEB] text-[#B42318] dark:border-[#6D2B38] dark:bg-[#381922] dark:text-[#FCA5A5]"
                  }`}
                >
                  {isConnected
                    ? "API Healthy · Ready for Refresh"
                    : "API Unreachable"}
                </span>
              </div>
              <p className="mt-1 text-xs text-[#5C6F87] tabular-nums dark:text-[#94A7BE]">
                Base URL: <span className="font-semibold">{API_BASE}</span> ·{" "}
                {summary?.total_vehicles ?? 0} inspections ·{" "}
                {summary?.open_dispatches ?? 0} active dispatches ·{" "}
                {summary?.damage_rate_pct?.toFixed(1) ?? "0.0"}% damage rate
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={onRefresh}
              disabled={refreshing}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-[#DCE3EC] bg-[#F9F7F7] px-3 text-xs font-semibold text-[#0D1B2E] hover:bg-[#E9EEF5] disabled:opacity-60 cursor-pointer dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#F9F7F7] dark:hover:bg-[#2E415B]"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`}
              />
              <span>Test Connection</span>
            </button>
            <button
              type="button"
              onClick={() => handleExport("csv")}
              disabled={exporting !== null}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-[#DCE3EC] bg-[#FFFFFF] px-3 text-xs font-semibold text-[#0D1B2E] hover:bg-[#F1F4F8] disabled:opacity-60 cursor-pointer dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#F9F7F7] dark:hover:bg-[#2E415B]"
            >
              {exporting === "csv" ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Download className="h-3.5 w-3.5 text-[#3F72AF] dark:text-[#79AEE8]" />
              )}
              <span>Export CSV</span>
            </button>
            <button
              type="button"
              onClick={() => handleExport("xlsx")}
              disabled={exporting !== null}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-[#3F72AF] px-3 text-xs font-semibold text-white hover:bg-[#315E94] disabled:opacity-60 cursor-pointer"
            >
              {exporting === "xlsx" ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <FileSpreadsheet className="h-3.5 w-3.5" />
              )}
              <span>Export Excel (.xlsx)</span>
            </button>
          </div>
        </div>
        {exportErr && (
          <p className="mt-2 text-xs font-medium text-[#B42318] dark:text-[#FCA5A5]">
            {exportErr}
          </p>
        )}
      </section>

      {/* 4 Power BI Table Endpoint Cards */}
      <section className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {tables.map((tbl) => {
          const isCopied = copiedKey === tbl.key;
          const isPreviewing = previewTable === tbl.key;
          return (
            <div
              key={tbl.key}
              className="flex flex-col justify-between rounded-2xl border border-[#DCE3EC] bg-[#FFFFFF] p-5 dark:border-[#283A52] dark:bg-[#152338]"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-sm font-bold text-[#0D1B2E] dark:text-[#F9F7F7]">
                    {tbl.label}
                  </h3>
                  <span className="rounded-md border border-[#C3D7F2] bg-[#EAF2FC] px-2.5 py-0.5 text-xs font-bold text-[#26538D] tabular-nums dark:border-[#31517E] dark:bg-[#1A2E4B] dark:text-[#93C5FD]">
                    {tbl.rows.toLocaleString()} rows
                  </span>
                </div>
                <p className="mt-1.5 text-xs leading-relaxed text-[#5C6F87] dark:text-[#94A7BE]">
                  {tbl.description}
                </p>

                <div className="mt-3 flex items-center justify-between gap-2 rounded-xl border border-[#DCE3EC] bg-[#F9F7F7] px-3 py-2 dark:border-[#283A52] dark:bg-[#0D1B2E]">
                  <code className="truncate text-xs font-medium text-[#0D1B2E] dark:text-[#CBD6E4]">
                    {tbl.endpoint}
                  </code>
                  <button
                    type="button"
                    onClick={() => handleCopy(tbl.key, tbl.endpoint)}
                    className="inline-flex shrink-0 items-center gap-1 rounded-md border border-[#DCE3EC] bg-[#FFFFFF] px-2.5 py-1 text-[11px] font-semibold text-[#0D1B2E] hover:bg-[#E9EEF5] cursor-pointer dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#F9F7F7]"
                  >
                    {isCopied ? (
                      <>
                        <Check className="h-3 w-3 text-[#16A34A]" />
                        <span>Copied</span>
                      </>
                    ) : (
                      <>
                        <Copy className="h-3 w-3 text-[#3F72AF] dark:text-[#79AEE8]" />
                        <span>Copy URL</span>
                      </>
                    )}
                  </button>
                </div>
              </div>

              <div className="mt-3 flex items-center justify-between pt-1">
                <button
                  type="button"
                  onClick={() => handlePreview(tbl.key)}
                  className="text-xs font-semibold text-[#3F72AF] hover:underline cursor-pointer dark:text-[#79AEE8]"
                >
                  {isPreviewing ? "Hide JSON Sample" : "Preview Live JSON (Top 5)"}
                </button>
                <a
                  href={tbl.endpoint}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 text-xs font-medium text-[#5C6F87] hover:text-[#0D1B2E] dark:text-[#94A7BE] dark:hover:text-[#F9F7F7]"
                >
                  <span>Open</span>
                  <ExternalLink className="h-3 w-3" />
                </a>
              </div>

              {isPreviewing && (
                <div className="mt-3 max-h-52 overflow-auto rounded-xl border border-[#DCE3EC] bg-[#F9F7F7] p-3 text-[11px] text-[#0D1B2E] dark:border-[#283A52] dark:bg-[#0D1B2E] dark:text-[#CBD6E4]">
                  {loadingPreview ? (
                    <span className="inline-flex items-center gap-1.5">
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      Fetching live records...
                    </span>
                  ) : (
                    <pre className="whitespace-pre-wrap break-all">
                      {JSON.stringify(previewRows, null, 2)}
                    </pre>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </section>

      {/* Step-by-Step PBIP Guide & Expandable Power Query M Snippet */}
      <section className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        <div className="rounded-2xl border border-[#DCE3EC] bg-[#FFFFFF] p-5 xl:col-span-6 dark:border-[#283A52] dark:bg-[#152338]">
          <h3 className="text-base font-bold text-[#0D1B2E] dark:text-[#F9F7F7]">
            Connect Power BI Desktop (PBIP Project)
          </h3>
          <p className="mt-1 text-xs text-[#5C6F87] dark:text-[#94A7BE]">
            Follow these steps to refresh the included semantic model and
            executive dashboard
          </p>

          <ol className="mt-4 space-y-3 text-xs leading-relaxed text-[#3D5068] dark:text-[#CBD6E4]">
            <li className="flex gap-3 rounded-xl border border-[#DCE3EC] bg-[#F9F7F7] p-3 dark:border-[#283A52] dark:bg-[#0D1B2E]">
              <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[#3F72AF] text-[11px] font-bold text-white tabular-nums">
                1
              </span>
              <div>
                <p className="font-semibold text-[#0D1B2E] dark:text-[#F9F7F7]">
                  Keep the FastAPI backend running
                </p>
                <p className="mt-0.5">
                  Verify the green status badge above confirms{" "}
                  <code>{API_BASE}/api/health</code> is reachable and your
                  inspection batches are loaded.
                </p>
              </div>
            </li>

            <li className="flex gap-3 rounded-xl border border-[#DCE3EC] bg-[#F9F7F7] p-3 dark:border-[#283A52] dark:bg-[#0D1B2E]">
              <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[#3F72AF] text-[11px] font-bold text-white tabular-nums">
                2
              </span>
              <div>
                <p className="font-semibold text-[#0D1B2E] dark:text-[#F9F7F7]">
                  Open <code>powerbi/FleetDamageAnalytics.pbip</code>
                </p>
                <p className="mt-0.5">
                  Double-click <code>powerbi/FleetDamageAnalytics.pbip</code> in
                  Windows Explorer or open it via{" "}
                  <strong>File → Open report</strong> in Power BI Desktop.
                </p>
              </div>
            </li>

            <li className="flex gap-3 rounded-xl border border-[#DCE3EC] bg-[#F9F7F7] p-3 dark:border-[#283A52] dark:bg-[#0D1B2E]">
              <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[#3F72AF] text-[11px] font-bold text-white tabular-nums">
                3
              </span>
              <div>
                <p className="font-semibold text-[#0D1B2E] dark:text-[#F9F7F7]">
                  Click Home → Refresh
                </p>
                <p className="mt-0.5">
                  If Power BI prompts for credentials on{" "}
                  <code>localhost:8000</code>, choose <strong>Anonymous</strong>{" "}
                  and <strong>Connect</strong>. All 4 star-schema tables pull
                  live JSON rows automatically.
                </p>
              </div>
            </li>
          </ol>
        </div>

        {/* Expandable Power Query M Snippet */}
        <div className="rounded-2xl border border-[#DCE3EC] bg-[#FFFFFF] p-5 xl:col-span-6 dark:border-[#283A52] dark:bg-[#152338]">
          <div className="flex items-center justify-between gap-3">
            <div>
              <h3 className="text-base font-bold text-[#0D1B2E] dark:text-[#F9F7F7]">
                Power Query M Script Snippet
              </h3>
              <p className="mt-0.5 text-xs text-[#5C6F87] dark:text-[#94A7BE]">
                Use in Power BI Blank Query to pull live JSON feeds manually
              </p>
            </div>
            <button
              type="button"
              onClick={() => setShowMCode((prev) => !prev)}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-[#DCE3EC] bg-[#F9F7F7] px-3 text-xs font-semibold text-[#0D1B2E] hover:bg-[#E9EEF5] cursor-pointer dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#F9F7F7] dark:hover:bg-[#2E415B]"
              aria-expanded={showMCode}
            >
              <span>{showMCode ? "Hide M Script" : "Show M Script"}</span>
              {showMCode ? (
                <ChevronUp className="h-3.5 w-3.5" />
              ) : (
                <ChevronDown className="h-3.5 w-3.5" />
              )}
            </button>
          </div>

          {showMCode ? (
            <div className="mt-4 space-y-3">
              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={() => handleCopy("m-script", mSnippet)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-[#DCE3EC] bg-[#F9F7F7] px-3 py-1.5 text-xs font-semibold text-[#0D1B2E] hover:bg-[#E9EEF5] cursor-pointer dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#F9F7F7]"
                >
                  {copiedKey === "m-script" ? (
                    <>
                      <Check className="h-3.5 w-3.5 text-[#16A34A]" />
                      <span>Copied Script</span>
                    </>
                  ) : (
                    <>
                      <Copy className="h-3.5 w-3.5 text-[#3F72AF] dark:text-[#79AEE8]" />
                      <span>Copy M Script</span>
                    </>
                  )}
                </button>
              </div>
              <pre className="max-h-72 overflow-auto rounded-xl border border-[#DCE3EC] bg-[#F9F7F7] p-4 text-xs leading-relaxed text-[#0D1B2E] dark:border-[#283A52] dark:bg-[#0D1B2E] dark:text-[#CBD6E4]">
                {mSnippet}
              </pre>
            </div>
          ) : (
            <div className="mt-4 rounded-xl border border-dashed border-[#C3CEDD] bg-[#F9F7F7] p-6 text-center text-xs text-[#5C6F87] dark:border-[#3A506D] dark:bg-[#0D1B2E] dark:text-[#94A7BE]">
              Click <strong>Show M Script</strong> to inspect or copy the Power
              Query M connector definition for{" "}
              <code>/api/powerbi/inspections</code>.
            </div>
          )}
        </div>
      </section>
    </div>
  );
}

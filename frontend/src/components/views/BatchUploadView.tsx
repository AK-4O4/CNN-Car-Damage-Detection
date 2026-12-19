/* eslint-disable @next/next/no-img-element */
"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  Archive,
  ArrowRight,
  CheckCircle2,
  FileImage,
  Loader2,
  Play,
  Sparkles,
  Trash2,
  UploadCloud,
} from "lucide-react";
import type {
  AnalyzeBatchResponse,
  QueuedUploadFile,
  UploadQueueMetadataItem,
} from "@/types/fleet";
import { analyzeBatch, resolveAssetUrl } from "@/lib/api";
import {
  FLEET_GROUPS,
  formatDamageClass,
  suggestVehiclePlate,
} from "@/lib/constants";
import { DamageClassTag, PriorityBadge } from "@/components/PriorityBadge";

interface BatchUploadViewProps {
  seedingDemo: boolean;
  onSeedSampleBatch: () => Promise<AnalyzeBatchResponse | null>;
  onAnalysisComplete: (result: AnalyzeBatchResponse) => void;
  onViewBatchInspections: (batchId: number) => void;
}

const ACCEPTED_EXTS = new Set([".jpg", ".jpeg", ".png", ".webp", ".zip"]);

function getExtension(name: string): string {
  const idx = name.lastIndexOf(".");
  return idx >= 0 ? name.slice(idx).toLowerCase() : "";
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function BatchUploadView({
  seedingDemo,
  onSeedSampleBatch,
  onAnalysisComplete,
  onViewBatchInspections,
}: BatchUploadViewProps) {
  const [batchName, setBatchName] = useState("Morning Fleet Intake");
  const [depot, setDepot] = useState("Main Depot");
  const [inspector, setInspector] = useState("Fleet Coordinator");
  const [queue, setQueue] = useState<QueuedUploadFile[]>([]);
  const [isDragging, setIsDragging] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [progressText, setProgressText] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [lastResult, setLastResult] = useState<AnalyzeBatchResponse | null>(
    null
  );
  const fileInputRef = useRef<HTMLInputElement>(null);
  const queueRef = useRef<QueuedUploadFile[]>([]);

  useEffect(() => {
    queueRef.current = queue;
  }, [queue]);

  useEffect(() => {
    return () => {
      for (const item of queueRef.current) {
        if (item.previewUrl) URL.revokeObjectURL(item.previewUrl);
      }
    };
  }, []);

  const addFilesToQueue = (fileList: FileList | File[]) => {
    const incoming = Array.from(fileList);
    if (incoming.length === 0) return;

    const rejected: string[] = [];
    setQueue((prev) => {
      const next = [...prev];
      incoming.forEach((file) => {
        const ext = getExtension(file.name);
        if (!ACCEPTED_EXTS.has(ext)) {
          rejected.push(file.name);
          return;
        }
        const isZip = ext === ".zip";
        const idx = next.length;
        next.push({
          id: `${file.name}-${file.size}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
          file,
          isZip,
          previewUrl: isZip ? null : URL.createObjectURL(file),
          filename: file.name,
          sizeBytes: file.size,
          vehicle_plate: isZip
            ? "ZIP-ARCHIVE"
            : suggestVehiclePlate(file.name, idx),
          fleet_group: "Sedan",
          mileage_km: 32000 + idx * 4500,
        });
      });
      return next;
    });

    if (rejected.length > 0) {
      setErrorMsg(
        `Ignored unsupported file(s): ${rejected.join(", ")}. Supported: .jpg, .jpeg, .png, .webp, .zip`
      );
    } else {
      setErrorMsg(null);
    }
  };

  const handleRemoveRow = (id: string) => {
    setQueue((prev) => {
      const target = prev.find((item) => item.id === id);
      if (target?.previewUrl) URL.revokeObjectURL(target.previewUrl);
      return prev.filter((item) => item.id !== id);
    });
  };

  const handleClearQueue = () => {
    for (const item of queue) {
      if (item.previewUrl) URL.revokeObjectURL(item.previewUrl);
    }
    setQueue([]);
  };

  const updateRow = (
    id: string,
    patch: Partial<Pick<QueuedUploadFile, "vehicle_plate" | "fleet_group" | "mileage_km">>
  ) => {
    setQueue((prev) =>
      prev.map((item) => (item.id === id ? { ...item, ...patch } : item))
    );
  };

  const handleRunAnalysis = async () => {
    if (queue.length === 0) {
      setErrorMsg("Add at least one vehicle photo or .zip archive first.");
      return;
    }

    setSubmitting(true);
    setErrorMsg(null);
    setProgressText(
      `Uploading ${queue.length} file${queue.length === 1 ? "" : "s"} & executing CNN + Grad-CAM inference...`
    );

    try {
      const metadata: UploadQueueMetadataItem[] = queue
        .filter((item) => !item.isZip)
        .map((item) => ({
          filename: item.filename,
          vehicle_plate: item.vehicle_plate.trim() || "VEH-001",
          fleet_group: item.fleet_group || "General",
          mileage_km: Math.max(0, Number(item.mileage_km) || 0),
        }));

      const result = await analyzeBatch({
        batch_name: batchName,
        depot,
        inspector,
        metadata,
        files: queue.map((item) => item.file),
      });

      setLastResult(result);
      handleClearQueue();
      onAnalysisComplete(result);
    } catch (err) {
      setErrorMsg(
        err instanceof Error
          ? err.message
          : "Batch damage analysis failed. Verify FastAPI is running on port 8000."
      );
    } finally {
      setSubmitting(false);
      setProgressText(null);
    }
  };

  const handleRunSample = async () => {
    setErrorMsg(null);
    const result = await onSeedSampleBatch();
    if (result) {
      setLastResult(result);
    }
  };

  return (
    <div className="space-y-6">
      {/* Batch Metadata + Drag & Drop Stage */}
      <section className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        {/* Batch Metadata Form */}
        <div className="rounded-2xl border border-[#DCE3EC] bg-[#FFFFFF] p-5 xl:col-span-4 dark:border-[#283A52] dark:bg-[#152338]">
          <h2 className="text-base font-bold text-[#0D1B2E] dark:text-[#F9F7F7]">
            Batch Metadata
          </h2>
          <p className="mt-1 text-xs text-[#5C6F87] dark:text-[#94A7BE]">
            Applied across all vehicles in this inspection intake
          </p>

          <div className="mt-4 space-y-4">
            <div>
              <label
                htmlFor="batch-name-input"
                className="block text-xs font-semibold text-[#3D5068] dark:text-[#CBD6E4]"
              >
                Batch Name
              </label>
              <input
                id="batch-name-input"
                type="text"
                value={batchName}
                onChange={(e) => setBatchName(e.target.value)}
                placeholder="e.g. Morning Fleet Intake"
                className="mt-1.5 h-10 w-full rounded-[10px] border border-[#DCE3EC] bg-[#F9F7F7] px-3 text-sm text-[#0D1B2E] outline-none focus:border-[#3F72AF] dark:border-[#3A506D] dark:bg-[#0D1B2E] dark:text-[#F9F7F7] dark:focus:border-[#79AEE8]"
              />
            </div>

            <div>
              <label
                htmlFor="batch-depot-input"
                className="block text-xs font-semibold text-[#3D5068] dark:text-[#CBD6E4]"
              >
                Depot
              </label>
              <input
                id="batch-depot-input"
                type="text"
                value={depot}
                onChange={(e) => setDepot(e.target.value)}
                placeholder="e.g. Main Depot"
                className="mt-1.5 h-10 w-full rounded-[10px] border border-[#DCE3EC] bg-[#F9F7F7] px-3 text-sm text-[#0D1B2E] outline-none focus:border-[#3F72AF] dark:border-[#3A506D] dark:bg-[#0D1B2E] dark:text-[#F9F7F7] dark:focus:border-[#79AEE8]"
              />
            </div>

            <div>
              <label
                htmlFor="batch-inspector-input"
                className="block text-xs font-semibold text-[#3D5068] dark:text-[#CBD6E4]"
              >
                Inspector
              </label>
              <input
                id="batch-inspector-input"
                type="text"
                value={inspector}
                onChange={(e) => setInspector(e.target.value)}
                placeholder="e.g. Fleet Coordinator"
                className="mt-1.5 h-10 w-full rounded-[10px] border border-[#DCE3EC] bg-[#F9F7F7] px-3 text-sm text-[#0D1B2E] outline-none focus:border-[#3F72AF] dark:border-[#3A506D] dark:bg-[#0D1B2E] dark:text-[#F9F7F7] dark:focus:border-[#79AEE8]"
              />
            </div>
          </div>

          <div className="mt-6 border-t border-[#DCE3EC] pt-4 dark:border-[#283A52]">
            <p className="text-xs font-medium text-[#5C6F87] dark:text-[#94A7BE]">
              Want instant end-to-end verification without external images?
            </p>
            <button
              type="button"
              onClick={handleRunSample}
              disabled={seedingDemo || submitting}
              className="mt-2.5 inline-flex h-10 w-full items-center justify-center gap-2 rounded-xl border border-[#DCE3EC] bg-[#F9F7F7] px-4 text-xs font-semibold text-[#0D1B2E] transition-colors hover:bg-[#E9EEF5] disabled:opacity-60 cursor-pointer dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#F9F7F7] dark:hover:bg-[#2E415B]"
            >
              {seedingDemo ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <Sparkles
                  className="h-4 w-4 text-[#3F72AF] dark:text-[#79AEE8]"
                  aria-hidden="true"
                />
              )}
              <span>
                {seedingDemo
                  ? "Generating & Analyzing 6 Vehicles..."
                  : "Run Sample Test Batch"}
              </span>
            </button>
          </div>
        </div>

        {/* Drag and Drop Zone */}
        <div className="rounded-2xl border border-[#DCE3EC] bg-[#FFFFFF] p-5 xl:col-span-8 dark:border-[#283A52] dark:bg-[#152338]">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-bold text-[#0D1B2E] dark:text-[#F9F7F7]">
                Vehicle Photo &amp; Archive Dropzone
              </h2>
              <p className="mt-0.5 text-xs text-[#5C6F87] dark:text-[#94A7BE]">
                Accepts multiple{" "}
                <code className="rounded bg-[#F1F4F8] px-1 py-0.5 text-[11px] font-semibold text-[#0D1B2E] dark:bg-[#27374D] dark:text-[#F9F7F7]">
                  .jpg
                </code>
                ,{" "}
                <code className="rounded bg-[#F1F4F8] px-1 py-0.5 text-[11px] font-semibold text-[#0D1B2E] dark:bg-[#27374D] dark:text-[#F9F7F7]">
                  .jpeg
                </code>
                ,{" "}
                <code className="rounded bg-[#F1F4F8] px-1 py-0.5 text-[11px] font-semibold text-[#0D1B2E] dark:bg-[#27374D] dark:text-[#F9F7F7]">
                  .png
                </code>
                ,{" "}
                <code className="rounded bg-[#F1F4F8] px-1 py-0.5 text-[11px] font-semibold text-[#0D1B2E] dark:bg-[#27374D] dark:text-[#F9F7F7]">
                  .webp
                </code>{" "}
                images and{" "}
                <code className="rounded bg-[#F1F4F8] px-1 py-0.5 text-[11px] font-semibold text-[#0D1B2E] dark:bg-[#27374D] dark:text-[#F9F7F7]">
                  .zip
                </code>{" "}
                archives
              </p>
            </div>
            <span className="rounded-md border border-[#DCE3EC] bg-[#F9F7F7] px-2.5 py-1 text-xs font-semibold text-[#3D5068] tabular-nums dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#CBD6E4]">
              {queue.length} queued
            </span>
          </div>

          <div
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setIsDragging(false);
              if (e.dataTransfer?.files) {
                addFilesToQueue(e.dataTransfer.files);
              }
            }}
            className={`mt-4 flex flex-col items-center justify-center rounded-2xl border-2 border-dashed p-8 text-center transition-colors ${
              isDragging
                ? "border-[#3F72AF] bg-[#EAF2FC] dark:border-[#79AEE8] dark:bg-[#1A2E4B]"
                : "border-[#C3CEDD] bg-[#F9F7F7] dark:border-[#3A506D] dark:bg-[#0D1B2E]"
            }`}
          >
            <div className="flex h-12 w-12 items-center justify-center rounded-xl border border-[#DCE3EC] bg-[#FFFFFF] text-[#3F72AF] dark:border-[#3A506D] dark:bg-[#152338] dark:text-[#79AEE8]">
              <UploadCloud className="h-6 w-6" aria-hidden="true" />
            </div>
            <p className="mt-3 text-sm font-semibold text-[#0D1B2E] dark:text-[#F9F7F7]">
              Drag and drop vehicle inspection images or ZIP archives here
            </p>
            <p className="mt-1 text-xs text-[#5C6F87] dark:text-[#94A7BE]">
              Or browse local files to edit vehicle plates, fleet group, and
              mileage before CNN inference
            </p>
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept=".jpg,.jpeg,.png,.webp,.zip,image/jpeg,image/png,image/webp,application/zip"
              className="hidden"
              onChange={(e) => {
                if (e.target.files) {
                  addFilesToQueue(e.target.files);
                  e.target.value = "";
                }
              }}
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="mt-4 inline-flex h-10 items-center gap-2 rounded-xl bg-[#3F72AF] px-4 text-xs font-semibold text-white transition-colors hover:bg-[#315E94] cursor-pointer"
            >
              <FileImage className="h-4 w-4" aria-hidden="true" />
              <span>Select Photos or ZIP</span>
            </button>
          </div>

          {errorMsg && (
            <div
              role="alert"
              className="mt-4 flex items-start gap-2.5 rounded-xl border border-[#F7C6C2] bg-[#FEECEB] px-4 py-3 text-xs font-medium text-[#B42318] dark:border-[#6D2B38] dark:bg-[#381922] dark:text-[#FCA5A5]"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{errorMsg}</span>
            </div>
          )}

          {progressText && (
            <div className="mt-4 flex items-center gap-3 rounded-xl border border-[#C3D7F2] bg-[#EAF2FC] px-4 py-3 text-xs font-semibold text-[#26538D] dark:border-[#31517E] dark:bg-[#1A2E4B] dark:text-[#93C5FD]">
              <Loader2 className="h-4 w-4 shrink-0 animate-spin" />
              <span>{progressText}</span>
            </div>
          )}
        </div>
      </section>

      {/* Editable Pre-Inference Queue Table */}
      <section className="rounded-2xl border border-[#DCE3EC] bg-[#FFFFFF] dark:border-[#283A52] dark:bg-[#152338]">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#DCE3EC] px-5 py-4 dark:border-[#283A52]">
          <div>
            <h2 className="text-base font-bold text-[#0D1B2E] dark:text-[#F9F7F7]">
              Pre-Inference Vehicle Queue
            </h2>
            <p className="mt-0.5 text-xs text-[#5C6F87] dark:text-[#94A7BE]">
              Verify vehicle plates, fleet categories, and mileage prior to
              running the CNN detector
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {queue.length > 0 && (
              <button
                type="button"
                onClick={handleClearQueue}
                disabled={submitting}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-[#DCE3EC] px-3 text-xs font-semibold text-[#3D5068] hover:bg-[#F1F4F8] disabled:opacity-60 cursor-pointer dark:border-[#3A506D] dark:text-[#CBD6E4] dark:hover:bg-[#27374D]"
              >
                Clear Queue
              </button>
            )}
            <button
              type="button"
              onClick={handleRunAnalysis}
              disabled={submitting || queue.length === 0}
              className="inline-flex h-10 items-center gap-2 rounded-xl bg-[#3F72AF] px-4 text-xs font-semibold text-white transition-colors hover:bg-[#315E94] disabled:cursor-not-allowed disabled:opacity-50 cursor-pointer"
            >
              {submitting ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <Play className="h-4 w-4" aria-hidden="true" />
              )}
              <span>
                {submitting ? "Running Damage Analysis..." : "Run Damage Analysis"}
              </span>
            </button>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[780px] border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-[#DCE3EC] bg-[#F1F4F8] text-xs font-semibold uppercase tracking-wide text-[#3D5068] dark:border-[#283A52] dark:bg-[#27374D] dark:text-[#CBD6E4]">
                <th className="px-5 py-3">Preview</th>
                <th className="px-4 py-3">Filename</th>
                <th className="px-4 py-3">Vehicle Plate</th>
                <th className="px-4 py-3">Fleet Group</th>
                <th className="px-4 py-3">Mileage (km)</th>
                <th className="px-5 py-3 text-right">Remove</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DCE3EC] dark:divide-[#283A52]">
              {queue.map((item) => (
                <tr key={item.id}>
                  <td className="px-5 py-3">
                    {item.isZip ? (
                      <div className="flex h-12 w-16 flex-col items-center justify-center rounded-lg border border-[#C3D7F2] bg-[#EAF2FC] text-[#26538D] dark:border-[#31517E] dark:bg-[#1A2E4B] dark:text-[#93C5FD]">
                        <Archive className="h-4 w-4" />
                        <span className="mt-0.5 text-[10px] font-bold">
                          ZIP
                        </span>
                      </div>
                    ) : (
                      <img
                        src={item.previewUrl || ""}
                        alt={item.filename}
                        className="h-12 w-16 rounded-lg border border-[#DCE3EC] object-cover dark:border-[#3A506D]"
                      />
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <p className="max-w-[210px] truncate font-semibold text-[#0D1B2E] dark:text-[#F9F7F7]">
                      {item.filename}
                    </p>
                    <p className="text-xs text-[#5C6F87] tabular-nums dark:text-[#94A7BE]">
                      {formatBytes(item.sizeBytes)}
                      {item.isZip ? " · Extracted server-side" : ""}
                    </p>
                  </td>
                  <td className="px-4 py-3">
                    {item.isZip ? (
                      <span className="inline-flex rounded-md border border-[#DCE3EC] bg-[#F1F4F8] px-2.5 py-1 text-xs font-medium text-[#5C6F87] dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#94A7BE]">
                        Auto-derived per image
                      </span>
                    ) : (
                      <input
                        type="text"
                        value={item.vehicle_plate}
                        onChange={(e) =>
                          updateRow(item.id, {
                            vehicle_plate: e.target.value.toUpperCase(),
                          })
                        }
                        aria-label={`Vehicle plate for ${item.filename}`}
                        className="h-9 w-36 rounded-[10px] border border-[#DCE3EC] bg-[#F9F7F7] px-2.5 text-xs font-semibold text-[#0D1B2E] tabular-nums outline-none focus:border-[#3F72AF] dark:border-[#3A506D] dark:bg-[#0D1B2E] dark:text-[#F9F7F7] dark:focus:border-[#79AEE8]"
                      />
                    )}
                  </td>
                  <td className="px-4 py-3">
                    {item.isZip ? (
                      <span className="text-xs text-[#5C6F87] dark:text-[#94A7BE]">
                        General
                      </span>
                    ) : (
                      <select
                        value={item.fleet_group}
                        onChange={(e) =>
                          updateRow(item.id, { fleet_group: e.target.value })
                        }
                        aria-label={`Fleet group for ${item.filename}`}
                        className="h-9 rounded-[10px] border border-[#DCE3EC] bg-[#F9F7F7] px-2.5 text-xs font-medium text-[#0D1B2E] outline-none focus:border-[#3F72AF] dark:border-[#3A506D] dark:bg-[#0D1B2E] dark:text-[#F9F7F7] dark:focus:border-[#79AEE8]"
                      >
                        {FLEET_GROUPS.map((grp) => (
                          <option key={grp} value={grp}>
                            {grp}
                          </option>
                        ))}
                      </select>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    {item.isZip ? (
                      <span className="text-xs text-[#5C6F87] dark:text-[#94A7BE]">
                        —
                      </span>
                    ) : (
                      <input
                        type="number"
                        min={0}
                        value={item.mileage_km}
                        onChange={(e) =>
                          updateRow(item.id, {
                            mileage_km: Math.max(0, Number(e.target.value) || 0),
                          })
                        }
                        aria-label={`Mileage in km for ${item.filename}`}
                        className="h-9 w-28 rounded-[10px] border border-[#DCE3EC] bg-[#F9F7F7] px-2.5 text-xs font-medium text-[#0D1B2E] tabular-nums outline-none focus:border-[#3F72AF] dark:border-[#3A506D] dark:bg-[#0D1B2E] dark:text-[#F9F7F7] dark:focus:border-[#79AEE8]"
                      />
                    )}
                  </td>
                  <td className="px-5 py-3 text-right">
                    <button
                      type="button"
                      onClick={() => handleRemoveRow(item.id)}
                      className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-[#DCE3EC] text-[#B42318] hover:bg-[#FEECEB] cursor-pointer dark:border-[#3A506D] dark:text-[#FCA5A5] dark:hover:bg-[#381922]"
                      aria-label={`Remove ${item.filename} from queue`}
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </td>
                </tr>
              ))}
              {queue.length === 0 && (
                <tr>
                  <td
                    colSpan={6}
                    className="px-5 py-10 text-center text-xs text-[#5C6F87] dark:text-[#94A7BE]"
                  >
                    Queue is empty. Drop vehicle photos or a ZIP archive above,
                    or click <strong>Run Sample Test Batch</strong>.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      {/* Immediate Analyzed Results Summary */}
      {lastResult && (
        <section className="rounded-2xl border border-[#BBE4CE] bg-[#FFFFFF] p-5 dark:border-[#235347] dark:bg-[#152338]">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-start gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#E9F7F0] text-[#146C43] dark:bg-[#132E27] dark:text-[#6EE7B7]">
                <CheckCircle2 className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-base font-bold text-[#0D1B2E] dark:text-[#F9F7F7]">
                  Analysis Complete: {lastResult.batch.batch_name}
                </h3>
                <p className="mt-0.5 text-xs text-[#3D5068] tabular-nums dark:text-[#CBD6E4]">
                  {lastResult.inspections.length} vehicles analyzed ·{" "}
                  {lastResult.batch.damaged_count} damaged ·{" "}
                  {lastResult.dispatches_created} repair dispatch
                  {lastResult.dispatches_created === 1 ? "" : "es"} auto-created ·
                  Avg severity {lastResult.batch.avg_severity.toFixed(1)}
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => onViewBatchInspections(lastResult.batch.batch_id)}
              className="inline-flex h-10 items-center gap-2 rounded-xl bg-[#3F72AF] px-4 text-xs font-semibold text-white hover:bg-[#315E94] cursor-pointer"
            >
              <span>Inspect Results &amp; Grad-CAM</span>
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>

          <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {lastResult.inspections.map((insp) => (
              <div
                key={insp.inspection_id}
                className="flex items-center gap-3 rounded-xl border border-[#DCE3EC] bg-[#F9F7F7] p-3 dark:border-[#283A52] dark:bg-[#0D1B2E]"
              >
                <img
                  src={resolveAssetUrl(insp.heatmap_url)}
                  alt={`Grad-CAM preview for ${insp.vehicle_plate}`}
                  className="h-14 w-16 shrink-0 rounded-lg border border-[#DCE3EC] object-cover dark:border-[#3A506D]"
                />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate text-xs font-bold text-[#0D1B2E] dark:text-[#F9F7F7]">
                      {insp.vehicle_plate}
                    </span>
                    <PriorityBadge priority={insp.priority_tier} size="xs" />
                  </div>
                  <p className="mt-1 text-xs text-[#5C6F87] tabular-nums dark:text-[#94A7BE]">
                    Severity {insp.severity_score.toFixed(1)} ·{" "}
                    {insp.fleet_group}
                  </p>
                  <div className="mt-1.5 flex flex-wrap gap-1">
                    {insp.detected_damages.length > 0 ? (
                      insp.detected_damages.map((cls) => (
                        <DamageClassTag key={cls} damageClass={cls} />
                      ))
                    ) : (
                      <span className="text-[11px] font-medium text-[#146C43] dark:text-[#6EE7B7]">
                        {formatDamageClass("No Damage")}
                      </span>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

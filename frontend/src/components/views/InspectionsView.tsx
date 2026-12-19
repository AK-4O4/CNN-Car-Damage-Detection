/* eslint-disable @next/next/no-img-element */
"use client";

import React, { useMemo, useState } from "react";
import {
  Download,
  Eye,
  FileSpreadsheet,
  FilterX,
  Loader2,
  Search,
} from "lucide-react";
import type { BatchSummary, InspectionItem } from "@/types/fleet";
import {
  DAMAGE_CLASSES,
  PRIORITY_ORDER,
  formatDamageClass,
} from "@/lib/constants";
import { downloadReportExport, resolveAssetUrl } from "@/lib/api";
import {
  DamageClassTag,
  PriorityBadge,
  RepairStatusBadge,
} from "@/components/PriorityBadge";

interface InspectionsViewProps {
  batches: BatchSummary[];
  inspections: InspectionItem[];
  loading: boolean;
  selectedBatchId: number | null;
  onSelectBatchId: (batchId: number | null) => void;
  onInspectVehicle: (item: InspectionItem) => void;
  onGoToUpload: () => void;
}

export function InspectionsView({
  batches,
  inspections,
  loading,
  selectedBatchId,
  onSelectBatchId,
  onInspectVehicle,
  onGoToUpload,
}: InspectionsViewProps) {
  const [priorityFilter, setPriorityFilter] = useState<string>("All");
  const [damageClassFilter, setDamageClassFilter] = useState<string>("All");
  const [damagedOnly, setDamagedOnly] = useState(false);
  const [searchTerm, setSearchTerm] = useState("");
  const [exportingFormat, setExportingFormat] = useState<"csv" | "xlsx" | null>(
    null
  );
  const [exportError, setExportError] = useState<string | null>(null);

  const filtered = useMemo(() => {
    const q = searchTerm.trim().toLowerCase();
    return inspections.filter((item) => {
      if (selectedBatchId && item.batch_id !== selectedBatchId) return false;
      if (priorityFilter !== "All" && item.priority_tier !== priorityFilter) {
        return false;
      }
      if (damagedOnly && !item.is_damaged) return false;
      if (
        damageClassFilter !== "All" &&
        !item.detected_damages.includes(
          damageClassFilter as InspectionItem["detected_damages"][number]
        )
      ) {
        return false;
      }
      if (q) {
        const hay =
          `${item.vehicle_plate} ${item.filename} ${item.fleet_group} ${item.batch_name}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [
    inspections,
    selectedBatchId,
    priorityFilter,
    damagedOnly,
    damageClassFilter,
    searchTerm,
  ]);

  const hasFilters =
    selectedBatchId !== null ||
    priorityFilter !== "All" ||
    damageClassFilter !== "All" ||
    damagedOnly ||
    searchTerm.trim() !== "";

  const handleResetFilters = () => {
    onSelectBatchId(null);
    setPriorityFilter("All");
    setDamageClassFilter("All");
    setDamagedOnly(false);
    setSearchTerm("");
  };

  const handleExport = async (format: "csv" | "xlsx") => {
    setExportingFormat(format);
    setExportError(null);
    try {
      await downloadReportExport(format, selectedBatchId);
    } catch (err) {
      setExportError(
        err instanceof Error ? err.message : `Failed to export ${format}.`
      );
    } finally {
      setExportingFormat(null);
    }
  };

  return (
    <div className="space-y-5">
      {/* Filter & Export Bar */}
      <section className="rounded-2xl border border-[#DCE3EC] bg-[#FFFFFF] p-4 dark:border-[#283A52] dark:bg-[#152338]">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#DCE3EC] pb-4 dark:border-[#283A52]">
          <div>
            <h2 className="text-base font-bold text-[#0D1B2E] dark:text-[#F9F7F7]">
              Vehicle Inspection Registry
            </h2>
            <p className="mt-0.5 text-xs text-[#5C6F87] tabular-nums dark:text-[#94A7BE]">
              Showing {filtered.length} of {inspections.length} inspected
              vehicles · Click any row for Grad-CAM overlay &amp; per-class
              scores
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => handleExport("csv")}
              disabled={exportingFormat !== null}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-[#DCE3EC] bg-[#F9F7F7] px-3 text-xs font-semibold text-[#0D1B2E] hover:bg-[#E9EEF5] disabled:opacity-60 cursor-pointer dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#F9F7F7] dark:hover:bg-[#2E415B]"
            >
              {exportingFormat === "csv" ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Download className="h-3.5 w-3.5 text-[#3F72AF] dark:text-[#79AEE8]" />
              )}
              <span>Export CSV</span>
            </button>
            <button
              type="button"
              onClick={() => handleExport("xlsx")}
              disabled={exportingFormat !== null}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-[#3F72AF] px-3 text-xs font-semibold text-white hover:bg-[#315E94] disabled:opacity-60 cursor-pointer"
            >
              {exportingFormat === "xlsx" ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <FileSpreadsheet className="h-3.5 w-3.5" />
              )}
              <span>Export Excel (.xlsx)</span>
            </button>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-12">
          <div className="lg:col-span-3">
            <label
              htmlFor="filter-search"
              className="block text-[11px] font-semibold uppercase tracking-wide text-[#5C6F87] dark:text-[#94A7BE]"
            >
              Search Plate / File
            </label>
            <div className="relative mt-1">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#5C6F87] dark:text-[#94A7BE]" />
              <input
                id="filter-search"
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Plate, filename, group..."
                className="h-9 w-full rounded-[10px] border border-[#DCE3EC] bg-[#F9F7F7] pl-9 pr-3 text-xs text-[#0D1B2E] outline-none focus:border-[#3F72AF] dark:border-[#3A506D] dark:bg-[#0D1B2E] dark:text-[#F9F7F7]"
              />
            </div>
          </div>

          <div className="lg:col-span-3">
            <label
              htmlFor="filter-batch"
              className="block text-[11px] font-semibold uppercase tracking-wide text-[#5C6F87] dark:text-[#94A7BE]"
            >
              Batch
            </label>
            <select
              id="filter-batch"
              value={selectedBatchId ?? ""}
              onChange={(e) =>
                onSelectBatchId(
                  e.target.value ? Number(e.target.value) : null
                )
              }
              className="mt-1 h-9 w-full rounded-[10px] border border-[#DCE3EC] bg-[#F9F7F7] px-2.5 text-xs font-medium text-[#0D1B2E] outline-none focus:border-[#3F72AF] dark:border-[#3A506D] dark:bg-[#0D1B2E] dark:text-[#F9F7F7]"
            >
              <option value="">All Batches</option>
              {batches.map((b) => (
                <option key={b.batch_id} value={b.batch_id}>
                  #{b.batch_id} — {b.batch_name} ({b.total_vehicles})
                </option>
              ))}
            </select>
          </div>

          <div className="lg:col-span-2">
            <label
              htmlFor="filter-priority"
              className="block text-[11px] font-semibold uppercase tracking-wide text-[#5C6F87] dark:text-[#94A7BE]"
            >
              Priority Tier
            </label>
            <select
              id="filter-priority"
              value={priorityFilter}
              onChange={(e) => setPriorityFilter(e.target.value)}
              className="mt-1 h-9 w-full rounded-[10px] border border-[#DCE3EC] bg-[#F9F7F7] px-2.5 text-xs font-medium text-[#0D1B2E] outline-none focus:border-[#3F72AF] dark:border-[#3A506D] dark:bg-[#0D1B2E] dark:text-[#F9F7F7]"
            >
              <option value="All">All Priorities</option>
              {PRIORITY_ORDER.map((tier) => (
                <option key={tier} value={tier}>
                  {tier}
                </option>
              ))}
            </select>
          </div>

          <div className="lg:col-span-2">
            <label
              htmlFor="filter-class"
              className="block text-[11px] font-semibold uppercase tracking-wide text-[#5C6F87] dark:text-[#94A7BE]"
            >
              Damage Class
            </label>
            <select
              id="filter-class"
              value={damageClassFilter}
              onChange={(e) => setDamageClassFilter(e.target.value)}
              className="mt-1 h-9 w-full rounded-[10px] border border-[#DCE3EC] bg-[#F9F7F7] px-2.5 text-xs font-medium text-[#0D1B2E] outline-none focus:border-[#3F72AF] dark:border-[#3A506D] dark:bg-[#0D1B2E] dark:text-[#F9F7F7]"
            >
              <option value="All">All Classes</option>
              {DAMAGE_CLASSES.map((cls) => (
                <option key={cls} value={cls}>
                  {formatDamageClass(cls)}
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-end justify-between gap-2 lg:col-span-2">
            <label className="inline-flex h-9 cursor-pointer items-center gap-2 rounded-[10px] border border-[#DCE3EC] bg-[#F9F7F7] px-3 text-xs font-semibold text-[#0D1B2E] dark:border-[#3A506D] dark:bg-[#0D1B2E] dark:text-[#F9F7F7]">
              <input
                type="checkbox"
                checked={damagedOnly}
                onChange={(e) => setDamagedOnly(e.target.checked)}
                className="h-3.5 w-3.5 accent-[#3F72AF]"
              />
              <span>Damaged Only</span>
            </label>

            {hasFilters && (
              <button
                type="button"
                onClick={handleResetFilters}
                className="inline-flex h-9 items-center gap-1 rounded-[10px] border border-[#DCE3EC] px-2.5 text-xs font-semibold text-[#3D5068] hover:bg-[#F1F4F8] cursor-pointer dark:border-[#3A506D] dark:text-[#CBD6E4] dark:hover:bg-[#27374D]"
                title="Clear active filters"
              >
                <FilterX className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        </div>

        {exportError && (
          <p className="mt-3 text-xs font-medium text-[#B42318] dark:text-[#FCA5A5]">
            {exportError}
          </p>
        )}
      </section>

      {/* Inspections Table */}
      <section className="overflow-hidden rounded-2xl border border-[#DCE3EC] bg-[#FFFFFF] dark:border-[#283A52] dark:bg-[#152338]">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[780px] xl:min-w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-[#DCE3EC] bg-[#F1F4F8] text-[11px] font-semibold uppercase tracking-wide text-[#3D5068] dark:border-[#283A52] dark:bg-[#27374D] dark:text-[#CBD6E4]">
                <th className="py-3 pl-4 pr-2.5">Preview</th>
                <th className="px-2.5 py-3">Vehicle</th>
                <th className="px-2.5 py-3">Fleet Group</th>
                <th className="px-2.5 py-3">Batch</th>
                <th className="px-2.5 py-3">Priority</th>
                <th className="px-2.5 py-3">Severity</th>
                <th className="px-2.5 py-3">Damages</th>
                <th className="px-2.5 py-3">Status</th>
                <th className="py-3 pl-2.5 pr-4 text-right">Detail</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DCE3EC] dark:divide-[#283A52]">
              {loading && inspections.length === 0 ? (
                <tr>
                  <td
                    colSpan={9}
                    className="px-5 py-12 text-center text-xs text-[#5C6F87] dark:text-[#94A7BE]"
                  >
                    <Loader2 className="mx-auto mb-2 h-5 w-5 animate-spin text-[#3F72AF]" />
                    Loading vehicle inspections...
                  </td>
                </tr>
              ) : filtered.length === 0 ? (
                <tr>
                  <td
                    colSpan={9}
                    className="px-5 py-12 text-center text-xs text-[#5C6F87] dark:text-[#94A7BE]"
                  >
                    {inspections.length === 0 ? (
                      <div className="space-y-3">
                        <p>No inspected vehicles in the database yet.</p>
                        <button
                          type="button"
                          onClick={onGoToUpload}
                          className="inline-flex h-9 items-center rounded-lg bg-[#3F72AF] px-4 text-xs font-semibold text-white hover:bg-[#315E94] cursor-pointer"
                        >
                          Go to Batch Upload
                        </button>
                      </div>
                    ) : (
                      "No vehicles match the current filter combination."
                    )}
                  </td>
                </tr>
              ) : (
                filtered.map((item) => (
                  <tr
                    key={item.inspection_id}
                    onClick={() => onInspectVehicle(item)}
                    className="cursor-pointer transition-colors hover:bg-[#F9F7F7] dark:hover:bg-[#1D2E47]"
                  >
                    <td className="py-2.5 pl-4 pr-2.5">
                      <img
                        src={resolveAssetUrl(item.heatmap_url)}
                        alt={`Thumbnail for ${item.vehicle_plate}`}
                        className="h-11 w-14 rounded-lg border border-[#DCE3EC] bg-[#0D1B2E] object-cover dark:border-[#3A506D]"
                      />
                    </td>
                    <td className="px-2.5 py-2.5">
                      <p className="font-bold text-[#0D1B2E] tabular-nums dark:text-[#F9F7F7]">
                        {item.vehicle_plate}
                      </p>
                      <p className="max-w-[125px] truncate text-xs text-[#5C6F87] dark:text-[#94A7BE]">
                        {item.filename}
                      </p>
                    </td>
                    <td className="px-2.5 py-2.5 whitespace-nowrap">
                      <p className="font-medium text-[#0D1B2E] dark:text-[#F9F7F7]">
                        {item.fleet_group}
                      </p>
                      <p className="text-xs text-[#5C6F87] tabular-nums dark:text-[#94A7BE]">
                        {item.mileage_km.toLocaleString()} km
                      </p>
                    </td>
                    <td className="px-2.5 py-2.5">
                      <p className="max-w-[130px] truncate font-medium text-[#0D1B2E] dark:text-[#F9F7F7]">
                        {item.batch_name}
                      </p>
                      <p className="max-w-[130px] truncate text-xs text-[#5C6F87] dark:text-[#94A7BE]">
                        {item.depot}
                      </p>
                    </td>
                    <td className="px-2.5 py-2.5">
                      <PriorityBadge priority={item.priority_tier} size="xs" />
                    </td>
                    <td className="px-2.5 py-2.5">
                      <div className="flex items-center gap-2 tabular-nums">
                        <span className="w-9 text-xs font-bold text-[#0D1B2E] dark:text-[#F9F7F7]">
                          {item.severity_score.toFixed(1)}
                        </span>
                        <div className="h-2 w-14 overflow-hidden rounded-full bg-[#E9EEF5] dark:bg-[#27374D]">
                          <div
                            className={`h-full rounded-full ${
                              item.severity_score >= 60
                                ? "bg-[#DC2626]"
                                : item.severity_score >= 35
                                  ? "bg-[#EA580C]"
                                  : item.severity_score > 0
                                    ? "bg-[#3F72AF]"
                                    : "bg-[#16A34A]"
                            }`}
                            style={{
                              width: `${Math.min(100, item.severity_score)}%`,
                            }}
                          />
                        </div>
                      </div>
                    </td>
                    <td className="px-2.5 py-2.5">
                      <div className="flex max-w-[165px] flex-wrap gap-1">
                        {item.detected_damages.length > 0 ? (
                          item.detected_damages.map((cls) => (
                            <DamageClassTag key={cls} damageClass={cls} />
                          ))
                        ) : (
                          <span className="text-xs font-medium text-[#146C43] dark:text-[#6EE7B7]">
                            No Damage
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-2.5 py-2.5">
                      <RepairStatusBadge status={item.repair_status} />
                    </td>
                    <td className="py-2.5 pl-2.5 pr-4 text-right">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          onInspectVehicle(item);
                        }}
                        className="inline-flex h-8 items-center gap-1.5 whitespace-nowrap rounded-lg border border-[#DCE3EC] bg-[#FFFFFF] px-2.5 text-xs font-semibold text-[#0D1B2E] hover:bg-[#F1F4F8] cursor-pointer dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#F9F7F7] dark:hover:bg-[#2E415B]"
                      >
                        <Eye className="h-3.5 w-3.5 text-[#3F72AF] dark:text-[#79AEE8]" />
                        <span>Inspect</span>
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

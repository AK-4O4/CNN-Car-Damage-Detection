/* eslint-disable @next/next/no-img-element */
"use client";

import React, { useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Columns2,
  Eye,
  Loader2,
  Save,
  Wrench,
  X,
} from "lucide-react";
import type { InspectionDetail, InspectionItem } from "@/types/fleet";
import {
  createDispatch,
  getInspectionDetail,
  resolveAssetUrl,
  updateInspection,
} from "@/lib/api";
import {
  FLEET_GROUPS,
  formatDamageClass,
  formatTimestamp,
} from "@/lib/constants";
import {
  DamageClassTag,
  PriorityBadge,
  RepairStatusBadge,
} from "@/components/PriorityBadge";

interface InspectionDetailModalProps {
  inspection: InspectionItem | null;
  onClose: () => void;
  onUpdated: (updated: InspectionDetail) => void;
  onOpenDispatchView: () => void;
}

type VisualCompareMode = "side-by-side" | "original" | "gradcam";

export function InspectionDetailModal(props: InspectionDetailModalProps) {
  if (!props.inspection) return null;
  return (
    <InspectionDetailModalInner
      key={props.inspection.inspection_id}
      {...props}
      inspection={props.inspection}
    />
  );
}

function InspectionDetailModalInner({
  inspection,
  onClose,
  onUpdated,
  onOpenDispatchView,
}: Omit<InspectionDetailModalProps, "inspection"> & {
  inspection: InspectionItem;
}) {
  const [detail, setDetail] = useState<InspectionDetail | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(true);
  const [compareMode, setCompareMode] =
    useState<VisualCompareMode>("side-by-side");

  const [vehiclePlate, setVehiclePlate] = useState(inspection.vehicle_plate);
  const [fleetGroup, setFleetGroup] = useState(inspection.fleet_group);
  const [mileageKm, setMileageKm] = useState(inspection.mileage_km);
  const [notes, setNotes] = useState(inspection.notes || "");

  const [savingMeta, setSavingMeta] = useState(false);
  const [creatingDispatch, setCreatingDispatch] = useState(false);
  const [feedback, setFeedback] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  useEffect(() => {
    let active = true;
    getInspectionDetail(inspection.inspection_id)
      .then((res) => {
        if (!active) return;
        setDetail(res);
        setVehiclePlate(res.vehicle_plate);
        setFleetGroup(res.fleet_group);
        setMileageKm(res.mileage_km);
        setNotes(res.notes || "");
      })
      .catch(() => {
        if (!active) return;
        setDetail({ ...inspection, dispatch: null });
      })
      .finally(() => {
        if (active) setLoadingDetail(false);
      });

    return () => {
      active = false;
    };
  }, [inspection]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  const current = detail ?? { ...inspection, dispatch: null };
  const fleetGroupOptions =
    fleetGroup &&
    !(FLEET_GROUPS as readonly string[]).includes(fleetGroup)
      ? [fleetGroup, ...FLEET_GROUPS]
      : [...FLEET_GROUPS];
  const detectedWithBox = current.detections.filter(
    (d) => d.detected || d.area_pct > 0
  );
  const topLocalized =
    detectedWithBox.sort((a, b) => b.probability - a.probability)[0] ??
    current.detections[0];

  const handleSaveMetadata = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingMeta(true);
    setFeedback(null);
    try {
      const updated = await updateInspection(current.inspection_id, {
        vehicle_plate: vehiclePlate.trim() || current.vehicle_plate,
        fleet_group: fleetGroup,
        mileage_km: Math.max(0, Number(mileageKm) || 0),
        notes,
      });
      setDetail(updated);
      onUpdated(updated);
      setFeedback({ type: "success", text: "Vehicle metadata saved." });
    } catch (err) {
      setFeedback({
        type: "error",
        text:
          err instanceof Error ? err.message : "Failed to save inspection.",
      });
    } finally {
      setSavingMeta(false);
    }
  };

  const handleCreateDispatch = async () => {
    setCreatingDispatch(true);
    setFeedback(null);
    try {
      await createDispatch({
        inspection_id: current.inspection_id,
        notes:
          notes.trim() ||
          `Manual dispatch created from inspection #${current.inspection_id} (${current.primary_damage}).`,
      });
      const refreshed = await getInspectionDetail(current.inspection_id);
      setDetail(refreshed);
      onUpdated(refreshed);
      setFeedback({
        type: "success",
        text: "Repair dispatch created and logged.",
      });
    } catch (err) {
      setFeedback({
        type: "error",
        text:
          err instanceof Error
            ? err.message
            : "Could not create repair dispatch.",
      });
    } finally {
      setCreatingDispatch(false);
    }
  };

  return (
    <div
      className="no-print fixed inset-0 z-50 flex items-center justify-center bg-[#0D1B2E]/75 p-3 sm:p-6"
      role="dialog"
      aria-modal="true"
      aria-labelledby="inspection-modal-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="flex max-h-[92dvh] w-full max-w-6xl flex-col overflow-hidden rounded-2xl border border-[#DCE3EC] bg-[#FFFFFF] shadow-2xl dark:border-[#3A506D] dark:bg-[#152338]">
        {/* Modal Header */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#DCE3EC] px-5 py-4 dark:border-[#283A52]">
          <div className="flex min-w-0 flex-wrap items-center gap-3">
            <h2
              id="inspection-modal-title"
              className="text-lg font-bold tracking-tight text-[#0D1B2E] dark:text-[#F9F7F7]"
            >
              {current.vehicle_plate}
            </h2>
            <PriorityBadge priority={current.priority_tier} />
            <RepairStatusBadge status={current.repair_status} />
            <span className="text-xs font-medium text-[#5C6F87] tabular-nums dark:text-[#94A7BE]">
              Severity {current.severity_score.toFixed(1)}/100 ·{" "}
              {current.batch_name}
            </span>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-[#DCE3EC] bg-[#F9F7F7] text-[#0D1B2E] hover:bg-[#E9EEF5] cursor-pointer dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#F9F7F7] dark:hover:bg-[#2E415B]"
            aria-label="Close inspection detail modal"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Scrollable Modal Body */}
        <div className="flex-1 overflow-y-auto p-5">
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
            {/* Left 7 Cols: Original vs Grad-CAM + Probability Bars */}
            <div className="space-y-6 xl:col-span-7">
              {/* Image Comparison Card */}
              <div className="rounded-2xl border border-[#DCE3EC] bg-[#F9F7F7] p-4 dark:border-[#283A52] dark:bg-[#0D1B2E]">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-bold text-[#0D1B2E] dark:text-[#F9F7F7]">
                      Grad-CAM Attention Localization (CNN layer activation_7)
                    </h3>
                    <p className="mt-0.5 text-xs text-[#5C6F87] dark:text-[#94A7BE]">
                      {topLocalized && topLocalized.area_pct > 0
                        ? `Primary region (${formatDamageClass(topLocalized.damage_class)}): bbox [${topLocalized.bbox_x.toFixed(2)}, ${topLocalized.bbox_y.toFixed(2)}, ${topLocalized.bbox_w.toFixed(2)}, ${topLocalized.bbox_h.toFixed(2)}] · Area ${topLocalized.area_pct.toFixed(1)}%`
                        : "No localized bounding region exceeded heatmap threshold"}
                    </p>
                  </div>

                  <div className="inline-flex rounded-lg border border-[#DCE3EC] bg-[#FFFFFF] p-0.5 dark:border-[#3A506D] dark:bg-[#152338]">
                    <button
                      type="button"
                      onClick={() => setCompareMode("side-by-side")}
                      className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-semibold cursor-pointer ${
                        compareMode === "side-by-side"
                          ? "bg-[#3F72AF] text-white"
                          : "text-[#3D5068] hover:text-[#0D1B2E] dark:text-[#CBD6E4]"
                      }`}
                    >
                      <Columns2 className="h-3.5 w-3.5" />
                      <span>Split</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => setCompareMode("original")}
                      className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-semibold cursor-pointer ${
                        compareMode === "original"
                          ? "bg-[#3F72AF] text-white"
                          : "text-[#3D5068] hover:text-[#0D1B2E] dark:text-[#CBD6E4]"
                      }`}
                    >
                      <Eye className="h-3.5 w-3.5" />
                      <span>Original</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => setCompareMode("gradcam")}
                      className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-semibold cursor-pointer ${
                        compareMode === "gradcam"
                          ? "bg-[#3F72AF] text-white"
                          : "text-[#3D5068] hover:text-[#0D1B2E] dark:text-[#CBD6E4]"
                      }`}
                    >
                      <span>Grad-CAM</span>
                    </button>
                  </div>
                </div>

                <div
                  className={`mt-3 grid gap-3 ${
                    compareMode === "side-by-side"
                      ? "grid-cols-1 sm:grid-cols-2"
                      : "grid-cols-1"
                  }`}
                >
                  {(compareMode === "side-by-side" ||
                    compareMode === "original") && (
                    <figure className="overflow-hidden rounded-xl border border-[#DCE3EC] bg-[#FFFFFF] dark:border-[#283A52] dark:bg-[#152338]">
                      <div className="border-b border-[#DCE3EC] px-3 py-1.5 text-[11px] font-semibold uppercase tracking-wide text-[#5C6F87] dark:border-[#283A52] dark:text-[#94A7BE]">
                        Original Photo ({current.filename})
                      </div>
                      <img
                        src={resolveAssetUrl(current.original_url)}
                        alt={`Original vehicle photo for ${current.vehicle_plate}`}
                        className="h-60 w-full object-contain bg-[#0D1B2E]"
                      />
                    </figure>
                  )}

                  {(compareMode === "side-by-side" ||
                    compareMode === "gradcam") && (
                    <figure className="overflow-hidden rounded-xl border border-[#DCE3EC] bg-[#FFFFFF] dark:border-[#283A52] dark:bg-[#152338]">
                      <div className="border-b border-[#DCE3EC] px-3 py-1.5 text-[11px] font-semibold uppercase tracking-wide text-[#3F72AF] dark:border-[#283A52] dark:text-[#79AEE8]">
                        Grad-CAM Attention Localization Overlay
                      </div>
                      <img
                        src={resolveAssetUrl(current.heatmap_url)}
                        alt={`Grad-CAM attention localization overlay for ${current.vehicle_plate}`}
                        className="h-60 w-full object-contain bg-[#0D1B2E]"
                      />
                    </figure>
                  )}
                </div>
              </div>

              {/* 6-Class Probability Bars */}
              <div className="rounded-2xl border border-[#DCE3EC] bg-[#FFFFFF] p-4 dark:border-[#283A52] dark:bg-[#0D1B2E]">
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-bold text-[#0D1B2E] dark:text-[#F9F7F7]">
                      6-Class CNN Confidence vs Threshold
                    </h3>
                    <p className="mt-0.5 text-xs text-[#5C6F87] dark:text-[#94A7BE]">
                      Vertical dashed marker indicates tuned per-class decision
                      threshold
                    </p>
                  </div>
                  {loadingDetail && (
                    <Loader2 className="h-4 w-4 animate-spin text-[#3F72AF]" />
                  )}
                </div>

                <div className="mt-4 space-y-3">
                  {current.detections.map((det) => {
                    const probPct = Math.min(100, Math.max(0, det.probability * 100));
                    const threshPct = Math.min(100, Math.max(0, det.threshold * 100));
                    return (
                      <div key={det.damage_class} className="space-y-1.5">
                        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                          <div className="flex items-center gap-2">
                            <span className="font-semibold text-[#0D1B2E] dark:text-[#F9F7F7]">
                              {formatDamageClass(det.damage_class)}
                            </span>
                            {det.detected ? (
                              <span className="rounded border border-[#F7C6C2] bg-[#FEECEB] px-1.5 py-0.5 text-[10px] font-bold text-[#B42318] dark:border-[#6D2B38] dark:bg-[#381922] dark:text-[#FCA5A5]">
                                DETECTED
                              </span>
                            ) : (
                              <span className="rounded border border-[#DCE3EC] bg-[#F1F4F8] px-1.5 py-0.5 text-[10px] font-medium text-[#5C6F87] dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#94A7BE]">
                                Below Threshold
                              </span>
                            )}
                          </div>
                          <div className="flex items-center gap-3 tabular-nums">
                            {det.area_pct > 0 && (
                              <span className="text-[11px] text-[#5C6F87] dark:text-[#94A7BE]">
                                bbox [{det.bbox_x.toFixed(2)},{" "}
                                {det.bbox_y.toFixed(2)}, {det.bbox_w.toFixed(2)},{" "}
                                {det.bbox_h.toFixed(2)}] ·{" "}
                                {det.area_pct.toFixed(1)}%
                              </span>
                            )}
                            <span className="font-bold text-[#0D1B2E] dark:text-[#F9F7F7]">
                              {probPct.toFixed(1)}%
                            </span>
                            <span className="text-[#5C6F87] dark:text-[#94A7BE]">
                              / {threshPct.toFixed(0)}% thr
                            </span>
                          </div>
                        </div>

                        <div className="relative h-3 w-full overflow-hidden rounded-full border border-[#DCE3EC] bg-[#F1F4F8] dark:border-[#283A52] dark:bg-[#152338]">
                          <div
                            className={`h-full rounded-full transition-all ${
                              det.detected ? "bg-[#DC2626]" : "bg-[#3F72AF]"
                            }`}
                            style={{ width: `${probPct}%` }}
                          />
                          <div
                            className="absolute inset-y-0 w-0.5 bg-[#0D1B2E] dark:bg-[#F9F7F7]"
                            style={{ left: `${threshPct}%` }}
                            title={`Threshold ${threshPct.toFixed(0)}%`}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>

            {/* Right 5 Cols: Summary, Metadata Editor & Dispatch Link */}
            <div className="space-y-5 xl:col-span-5">
              {/* Telemetry Summary */}
              <div className="rounded-2xl border border-[#DCE3EC] bg-[#F9F7F7] p-4 dark:border-[#283A52] dark:bg-[#0D1B2E]">
                <h3 className="text-sm font-bold text-[#0D1B2E] dark:text-[#F9F7F7]">
                  Inspection Summary
                </h3>
                <dl className="mt-3 grid grid-cols-2 gap-3 text-xs">
                  <div>
                    <dt className="text-[#5C6F87] dark:text-[#94A7BE]">Depot</dt>
                    <dd className="mt-0.5 font-semibold text-[#0D1B2E] dark:text-[#F9F7F7]">
                      {current.depot}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#5C6F87] dark:text-[#94A7BE]">
                      Inspector
                    </dt>
                    <dd className="mt-0.5 font-semibold text-[#0D1B2E] dark:text-[#F9F7F7]">
                      {current.inspector}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#5C6F87] dark:text-[#94A7BE]">
                      Primary Damage
                    </dt>
                    <dd className="mt-0.5 font-semibold text-[#0D1B2E] dark:text-[#F9F7F7]">
                      {formatDamageClass(current.primary_damage)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#5C6F87] dark:text-[#94A7BE]">
                      Inspected At
                    </dt>
                    <dd className="mt-0.5 font-semibold text-[#0D1B2E] tabular-nums dark:text-[#F9F7F7]">
                      {formatTimestamp(current.inspected_at)}
                    </dd>
                  </div>
                </dl>

                <div className="mt-3 border-t border-[#DCE3EC] pt-3 dark:border-[#283A52]">
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-[#5C6F87] dark:text-[#94A7BE]">
                    Detected Classes ({current.damage_count})
                  </p>
                  <div className="mt-1.5 flex flex-wrap gap-1.5">
                    {current.detected_damages.length > 0 ? (
                      current.detected_damages.map((cls) => (
                        <DamageClassTag key={cls} damageClass={cls} />
                      ))
                    ) : (
                      <span className="text-xs font-medium text-[#146C43] dark:text-[#6EE7B7]">
                        No damage classes exceeded threshold
                      </span>
                    )}
                  </div>
                </div>
              </div>

              {/* Inline Metadata Editor */}
              <form
                onSubmit={handleSaveMetadata}
                className="rounded-2xl border border-[#DCE3EC] bg-[#FFFFFF] p-4 dark:border-[#283A52] dark:bg-[#0D1B2E]"
              >
                <h3 className="text-sm font-bold text-[#0D1B2E] dark:text-[#F9F7F7]">
                  Edit Vehicle Metadata
                </h3>
                <div className="mt-3 space-y-3">
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div>
                      <label
                        htmlFor="modal-plate"
                        className="block text-xs font-semibold text-[#3D5068] dark:text-[#CBD6E4]"
                      >
                        Vehicle Plate
                      </label>
                      <input
                        id="modal-plate"
                        type="text"
                        value={vehiclePlate}
                        onChange={(e) =>
                          setVehiclePlate(e.target.value.toUpperCase())
                        }
                        className="mt-1 h-9 w-full rounded-[10px] border border-[#DCE3EC] bg-[#F9F7F7] px-3 text-xs font-semibold text-[#0D1B2E] tabular-nums outline-none focus:border-[#3F72AF] dark:border-[#3A506D] dark:bg-[#152338] dark:text-[#F9F7F7]"
                      />
                    </div>
                    <div>
                      <label
                        htmlFor="modal-fleet-group"
                        className="block text-xs font-semibold text-[#3D5068] dark:text-[#CBD6E4]"
                      >
                        Fleet Group
                      </label>
                      <select
                        id="modal-fleet-group"
                        value={fleetGroup}
                        onChange={(e) => setFleetGroup(e.target.value)}
                        className="mt-1 h-9 w-full rounded-[10px] border border-[#DCE3EC] bg-[#F9F7F7] px-2.5 text-xs font-medium text-[#0D1B2E] outline-none focus:border-[#3F72AF] dark:border-[#3A506D] dark:bg-[#152338] dark:text-[#F9F7F7]"
                      >
                        {fleetGroupOptions.map((g) => (
                          <option key={g} value={g}>
                            {g}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>

                  <div>
                    <label
                      htmlFor="modal-mileage"
                      className="block text-xs font-semibold text-[#3D5068] dark:text-[#CBD6E4]"
                    >
                      Mileage (km)
                    </label>
                    <input
                      id="modal-mileage"
                      type="number"
                      min={0}
                      value={mileageKm}
                      onChange={(e) =>
                        setMileageKm(Math.max(0, Number(e.target.value) || 0))
                      }
                      className="mt-1 h-9 w-full rounded-[10px] border border-[#DCE3EC] bg-[#F9F7F7] px-3 text-xs font-medium text-[#0D1B2E] tabular-nums outline-none focus:border-[#3F72AF] dark:border-[#3A506D] dark:bg-[#152338] dark:text-[#F9F7F7]"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="modal-notes"
                      className="block text-xs font-semibold text-[#3D5068] dark:text-[#CBD6E4]"
                    >
                      Inspector Notes
                    </label>
                    <textarea
                      id="modal-notes"
                      rows={3}
                      value={notes}
                      onChange={(e) => setNotes(e.target.value)}
                      placeholder="Add physical inspection remarks or workshop context..."
                      className="mt-1 w-full rounded-[10px] border border-[#DCE3EC] bg-[#F9F7F7] p-3 text-xs text-[#0D1B2E] outline-none focus:border-[#3F72AF] dark:border-[#3A506D] dark:bg-[#152338] dark:text-[#F9F7F7]"
                    />
                  </div>

                  {feedback && (
                    <div
                      className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-xs font-medium ${
                        feedback.type === "success"
                          ? "border-[#BBE4CE] bg-[#E9F7F0] text-[#146C43] dark:border-[#235347] dark:bg-[#132E27] dark:text-[#6EE7B7]"
                          : "border-[#F7C6C2] bg-[#FEECEB] text-[#B42318] dark:border-[#6D2B38] dark:bg-[#381922] dark:text-[#FCA5A5]"
                      }`}
                    >
                      {feedback.type === "success" ? (
                        <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                      ) : (
                        <AlertCircle className="h-3.5 w-3.5 shrink-0" />
                      )}
                      <span>{feedback.text}</span>
                    </div>
                  )}

                  <button
                    type="submit"
                    disabled={savingMeta}
                    className="inline-flex h-9 w-full items-center justify-center gap-2 rounded-xl bg-[#3F72AF] px-4 text-xs font-semibold text-white hover:bg-[#315E94] disabled:opacity-60 cursor-pointer"
                  >
                    {savingMeta ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Save className="h-3.5 w-3.5" />
                    )}
                    <span>{savingMeta ? "Saving..." : "Save Metadata"}</span>
                  </button>
                </div>
              </form>

              {/* Repair Dispatch Action Card */}
              <div className="rounded-2xl border border-[#DCE3EC] bg-[#F9F7F7] p-4 dark:border-[#283A52] dark:bg-[#0D1B2E]">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-sm font-bold text-[#0D1B2E] dark:text-[#F9F7F7]">
                    Repair Dispatch
                  </h3>
                  <RepairStatusBadge status={current.repair_status} />
                </div>

                {current.dispatch_id || current.dispatch ? (
                  <div className="mt-3 space-y-2.5">
                    <p className="text-xs text-[#3D5068] dark:text-[#CBD6E4]">
                      Dispatch #{current.dispatch_id ?? current.dispatch?.dispatch_id}{" "}
                      · Assigned:{" "}
                      <strong>
                        {current.dispatch?.assigned_to || "Unassigned"}
                      </strong>
                    </p>
                    <button
                      type="button"
                      onClick={() => {
                        onClose();
                        onOpenDispatchView();
                      }}
                      className="inline-flex h-9 w-full items-center justify-center gap-2 rounded-xl border border-[#DCE3EC] bg-[#FFFFFF] px-4 text-xs font-semibold text-[#0D1B2E] hover:bg-[#E9EEF5] cursor-pointer dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#F9F7F7] dark:hover:bg-[#2E415B]"
                    >
                      <Wrench className="h-3.5 w-3.5 text-[#3F72AF] dark:text-[#79AEE8]" />
                      <span>Manage in Repair Dispatch</span>
                    </button>
                  </div>
                ) : (
                  <div className="mt-3 space-y-2.5">
                    <p className="text-xs text-[#5C6F87] dark:text-[#94A7BE]">
                      No repair dispatch exists yet for this vehicle. Create one
                      manually to assign a mechanic.
                    </p>
                    <button
                      type="button"
                      onClick={handleCreateDispatch}
                      disabled={creatingDispatch}
                      className="inline-flex h-9 w-full items-center justify-center gap-2 rounded-xl border border-[#C3D7F2] bg-[#EAF2FC] px-4 text-xs font-semibold text-[#26538D] hover:bg-[#DCE9FA] disabled:opacity-60 cursor-pointer dark:border-[#31517E] dark:bg-[#1A2E4B] dark:text-[#93C5FD] dark:hover:bg-[#233C60]"
                    >
                      {creatingDispatch ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <Wrench className="h-3.5 w-3.5" />
                      )}
                      <span>
                        {creatingDispatch
                          ? "Creating Dispatch..."
                          : "Create Repair Dispatch"}
                      </span>
                    </button>
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

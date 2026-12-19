/* eslint-disable @next/next/no-img-element */
"use client";

import React, { useEffect } from "react";
import { Printer, X } from "lucide-react";
import type { DispatchItem } from "@/types/fleet";
import { resolveAssetUrl } from "@/lib/api";
import { formatDamageClass, formatTimestamp } from "@/lib/constants";
import {
  DamageClassTag,
  PriorityBadge,
  RepairStatusBadge,
} from "@/components/PriorityBadge";

interface WorkOrderPrintModalProps {
  dispatch: DispatchItem | null;
  onClose: () => void;
}

export function WorkOrderPrintModal({
  dispatch,
  onClose,
}: WorkOrderPrintModalProps) {
  useEffect(() => {
    if (!dispatch) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [dispatch, onClose]);

  if (!dispatch) return null;

  return (
    <div
      className="print-work-order-root fixed inset-0 z-50 flex items-center justify-center bg-[#0D1B2E]/75 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="work-order-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="flex max-h-[92dvh] w-full max-w-3xl flex-col overflow-hidden rounded-2xl border border-[#DCE3EC] bg-[#FFFFFF] text-[#0D1B2E] shadow-2xl print:max-h-none print:rounded-none print:border-0 print:shadow-none">
        {/* Non-printing toolbar */}
        <div className="no-print flex items-center justify-between border-b border-[#DCE3EC] bg-[#F9F7F7] px-5 py-3.5">
          <div>
            <p className="text-sm font-bold text-[#0D1B2E]">
              Printable Repair Work Order — WO-{dispatch.dispatch_id}
            </p>
            <p className="text-xs text-[#5C6F87]">
              Clean workshop sheet formatted for A4 / Letter printing
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => window.print()}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-[#3F72AF] px-3.5 text-xs font-semibold text-white hover:bg-[#315E94] cursor-pointer"
            >
              <Printer className="h-4 w-4" />
              <span>Print Work Order</span>
            </button>
            <button
              type="button"
              onClick={onClose}
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-[#DCE3EC] bg-[#FFFFFF] text-[#0D1B2E] hover:bg-[#E9EEF5] cursor-pointer"
              aria-label="Close work order preview"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* Printable Document Content (Always light ink on white paper) */}
        <div className="flex-1 overflow-y-auto bg-[#FFFFFF] p-6 sm:p-8 print:overflow-visible print:p-0">
          <div className="flex flex-wrap items-start justify-between gap-4 border-b-2 border-[#0D1B2E] pb-4">
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-[#3F72AF]">
                CarDD FleetVision · Maintenance Authorization
              </p>
              <h2
                id="work-order-title"
                className="mt-1 text-2xl font-bold text-[#0D1B2E]"
              >
                Repair Work Order #{dispatch.dispatch_id}
              </h2>
              <p className="mt-1 text-xs text-[#5C6F87] tabular-nums">
                Issued {formatTimestamp(dispatch.created_at)} · Last Updated{" "}
                {formatTimestamp(dispatch.updated_at)}
              </p>
            </div>
            <div className="flex flex-col items-end gap-2">
              <PriorityBadge priority={dispatch.priority_tier} />
              <RepairStatusBadge status={dispatch.status} />
            </div>
          </div>

          <div className="mt-5 grid grid-cols-2 gap-4 rounded-xl border border-[#DCE3EC] bg-[#F9F7F7] p-4 sm:grid-cols-4">
            <div>
              <p className="text-[11px] font-semibold uppercase text-[#5C6F87]">
                Vehicle Plate
              </p>
              <p className="mt-1 text-sm font-bold text-[#0D1B2E] tabular-nums">
                {dispatch.vehicle_plate}
              </p>
            </div>
            <div>
              <p className="text-[11px] font-semibold uppercase text-[#5C6F87]">
                Fleet Group
              </p>
              <p className="mt-1 text-sm font-semibold text-[#0D1B2E]">
                {dispatch.fleet_group}
              </p>
            </div>
            <div>
              <p className="text-[11px] font-semibold uppercase text-[#5C6F87]">
                Mileage
              </p>
              <p className="mt-1 text-sm font-semibold text-[#0D1B2E] tabular-nums">
                {dispatch.mileage_km.toLocaleString()} km
              </p>
            </div>
            <div>
              <p className="text-[11px] font-semibold uppercase text-[#5C6F87]">
                Severity Score
              </p>
              <p className="mt-1 text-sm font-bold text-[#B42318] tabular-nums">
                {dispatch.severity_score.toFixed(1)} / 100
              </p>
            </div>
            <div>
              <p className="text-[11px] font-semibold uppercase text-[#5C6F87]">
                Depot
              </p>
              <p className="mt-1 text-sm font-semibold text-[#0D1B2E]">
                {dispatch.depot}
              </p>
            </div>
            <div>
              <p className="text-[11px] font-semibold uppercase text-[#5C6F87]">
                Batch
              </p>
              <p className="mt-1 text-sm font-semibold text-[#0D1B2E]">
                {dispatch.batch_name}
              </p>
            </div>
            <div className="col-span-2">
              <p className="text-[11px] font-semibold uppercase text-[#5C6F87]">
                Assigned Technician / Mechanic
              </p>
              <p className="mt-1 text-sm font-semibold text-[#0D1B2E]">
                {dispatch.assigned_to || "Unassigned — Assign at Service Bay"}
              </p>
            </div>
          </div>

          <div className="mt-5">
            <h3 className="text-xs font-bold uppercase tracking-wide text-[#3D5068]">
              Detected Damage Findings
            </h3>
            <div className="mt-2 flex flex-wrap items-center gap-2">
              {dispatch.detected_damages.length > 0 ? (
                dispatch.detected_damages.map((cls) => (
                  <DamageClassTag key={cls} damageClass={cls} />
                ))
              ) : (
                <span className="text-xs font-medium text-[#3D5068]">
                  Primary finding: {formatDamageClass(dispatch.primary_damage)}
                </span>
              )}
            </div>
          </div>

          <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2">
            <figure className="overflow-hidden rounded-xl border border-[#DCE3EC]">
              <figcaption className="border-b border-[#DCE3EC] bg-[#F1F4F8] px-3 py-1.5 text-[11px] font-semibold text-[#3D5068]">
                Original Inspection Photo
              </figcaption>
              <img
                src={resolveAssetUrl(dispatch.original_url)}
                alt={`Original vehicle photo for ${dispatch.vehicle_plate}`}
                className="h-52 w-full bg-[#0D1B2E] object-contain"
              />
            </figure>
            <figure className="overflow-hidden rounded-xl border border-[#DCE3EC]">
              <figcaption className="border-b border-[#DCE3EC] bg-[#F1F4F8] px-3 py-1.5 text-[11px] font-semibold text-[#3F72AF]">
                Grad-CAM Attention Localization (activation_7)
              </figcaption>
              <img
                src={resolveAssetUrl(dispatch.heatmap_url)}
                alt={`Grad-CAM heatmap for ${dispatch.vehicle_plate}`}
                className="h-52 w-full bg-[#0D1B2E] object-contain"
              />
            </figure>
          </div>

          <div className="mt-5 rounded-xl border border-[#DCE3EC] p-4">
            <h3 className="text-xs font-bold uppercase tracking-wide text-[#3D5068]">
              Work Order Notes &amp; Instructions
            </h3>
            <p className="mt-2 whitespace-pre-wrap text-xs leading-relaxed text-[#0D1B2E]">
              {dispatch.notes ||
                "Inspect highlighted Grad-CAM damage region(s) and confirm safety clearance before releasing vehicle."}
            </p>
          </div>

          <div className="mt-8 grid grid-cols-2 gap-8 border-t border-[#DCE3EC] pt-6 text-xs text-[#5C6F87]">
            <div>
              <div className="h-8 border-b border-dashed border-[#C3CEDD]" />
              <p className="mt-1.5 font-medium">
                Fleet Coordinator Signature &amp; Date
              </p>
            </div>
            <div>
              <div className="h-8 border-b border-dashed border-[#C3CEDD]" />
              <p className="mt-1.5 font-medium">
                Lead Mechanic Sign-Off &amp; Completion Date
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

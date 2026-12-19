/* eslint-disable @next/next/no-img-element */
"use client";

import React, { useMemo, useState } from "react";
import {
  BellRing,
  CheckCircle2,
  Loader2,
  Printer,
  Save,
  Wrench,
} from "lucide-react";
import type {
  DispatchItem,
  DispatchStatus,
  NotificationItem,
} from "@/types/fleet";
import {
  DISPATCH_STATUS_ORDER,
  PRIORITY_ORDER,
  formatDamageClass,
  formatTimestamp,
} from "@/lib/constants";
import { resolveAssetUrl, updateDispatch } from "@/lib/api";
import {
  DamageClassTag,
  PriorityBadge,
  RepairStatusBadge,
} from "@/components/PriorityBadge";

interface DispatchViewProps {
  dispatches: DispatchItem[];
  notifications: NotificationItem[];
  loading: boolean;
  onDispatchUpdated: () => void;
  onPrintWorkOrder: (dispatch: DispatchItem) => void;
}

interface DraftValues {
  assigned_to: string;
  status: DispatchStatus;
  notes: string;
}

export function DispatchView({
  dispatches,
  notifications,
  loading,
  onDispatchUpdated,
  onPrintWorkOrder,
}: DispatchViewProps) {
  const [statusTab, setStatusTab] = useState<"All" | DispatchStatus>("All");
  const [priorityFilter, setPriorityFilter] = useState<string>("All");
  const [drafts, setDrafts] = useState<Record<number, DraftValues>>({});
  const [savingId, setSavingId] = useState<number | null>(null);
  const [savedId, setSavedId] = useState<number | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const statusCounts = useMemo(() => {
    const counts: Record<string, number> = {
      All: dispatches.length,
      Open: 0,
      Assigned: 0,
      "In Repair": 0,
      Resolved: 0,
    };
    for (const d of dispatches) {
      counts[d.status] = (counts[d.status] ?? 0) + 1;
    }
    return counts;
  }, [dispatches]);

  const filteredDispatches = useMemo(() => {
    return dispatches.filter((d) => {
      if (statusTab !== "All" && d.status !== statusTab) return false;
      if (priorityFilter !== "All" && d.priority_tier !== priorityFilter) {
        return false;
      }
      return true;
    });
  }, [dispatches, statusTab, priorityFilter]);

  const getDraft = (item: DispatchItem): DraftValues => {
    return (
      drafts[item.dispatch_id] ?? {
        assigned_to: item.assigned_to || "",
        status: item.status,
        notes: item.notes || "",
      }
    );
  };

  const setDraftField = (
    item: DispatchItem,
    patch: Partial<DraftValues>
  ) => {
    setDrafts((prev) => ({
      ...prev,
      [item.dispatch_id]: {
        ...getDraft(item),
        ...patch,
      },
    }));
  };

  const handleSave = async (item: DispatchItem) => {
    const draft = getDraft(item);
    setSavingId(item.dispatch_id);
    setErrorMsg(null);
    setSavedId(null);
    try {
      await updateDispatch(item.dispatch_id, {
        assigned_to: draft.assigned_to,
        status: draft.status,
        notes: draft.notes,
      });
      setDrafts((prev) => {
        const copy = { ...prev };
        delete copy[item.dispatch_id];
        return copy;
      });
      setSavedId(item.dispatch_id);
      onDispatchUpdated();
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Failed to update dispatch."
      );
    } finally {
      setSavingId(null);
    }
  };

  return (
    <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
      {/* Left 8 Cols: Priority-Sorted Repair Queue */}
      <div className="space-y-4 xl:col-span-8">
        <section className="rounded-2xl border border-[#DCE3EC] bg-[#FFFFFF] p-4 dark:border-[#283A52] dark:bg-[#152338]">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-1.5">
              {(["All", ...DISPATCH_STATUS_ORDER] as const).map((tab) => {
                const active = statusTab === tab;
                return (
                  <button
                    key={tab}
                    type="button"
                    onClick={() => setStatusTab(tab)}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors cursor-pointer ${
                      active
                        ? "bg-[#3F72AF] text-white"
                        : "border border-[#DCE3EC] bg-[#F9F7F7] text-[#3D5068] hover:bg-[#E9EEF5] dark:border-[#3A506D] dark:bg-[#0D1B2E] dark:text-[#CBD6E4] dark:hover:bg-[#27374D]"
                    }`}
                  >
                    <span>{tab}</span>
                    <span
                      className={`rounded px-1.5 py-0.5 text-[11px] tabular-nums ${
                        active
                          ? "bg-white text-[#3F72AF]"
                          : "bg-[#E9EEF5] text-[#0D1B2E] dark:bg-[#27374D] dark:text-[#F9F7F7]"
                      }`}
                    >
                      {statusCounts[tab] ?? 0}
                    </span>
                  </button>
                );
              })}
            </div>

            <select
              aria-label="Filter dispatches by priority tier"
              value={priorityFilter}
              onChange={(e) => setPriorityFilter(e.target.value)}
              className="h-9 rounded-[10px] border border-[#DCE3EC] bg-[#F9F7F7] px-2.5 text-xs font-medium text-[#0D1B2E] outline-none focus:border-[#3F72AF] dark:border-[#3A506D] dark:bg-[#0D1B2E] dark:text-[#F9F7F7]"
            >
              <option value="All">All Priorities</option>
              {PRIORITY_ORDER.filter((p) => p !== "No Damage").map((p) => (
                <option key={p} value={p}>
                  {p}
                </option>
              ))}
            </select>
          </div>

          {errorMsg && (
            <p className="mt-3 text-xs font-semibold text-[#B42318] dark:text-[#FCA5A5]">
              {errorMsg}
            </p>
          )}
        </section>

        {loading && dispatches.length === 0 ? (
          <div className="rounded-2xl border border-[#DCE3EC] bg-[#FFFFFF] p-10 text-center text-xs text-[#5C6F87] dark:border-[#283A52] dark:bg-[#152338] dark:text-[#94A7BE]">
            <Loader2 className="mx-auto mb-2 h-5 w-5 animate-spin text-[#3F72AF]" />
            Loading priority repair queue...
          </div>
        ) : filteredDispatches.length === 0 ? (
          <div className="rounded-2xl border border-[#DCE3EC] bg-[#FFFFFF] p-10 text-center dark:border-[#283A52] dark:bg-[#152338]">
            <Wrench className="mx-auto h-8 w-8 text-[#5C6F87] dark:text-[#94A7BE]" />
            <h3 className="mt-3 text-sm font-bold text-[#0D1B2E] dark:text-[#F9F7F7]">
              No repair dispatches in this view
            </h3>
            <p className="mt-1 text-xs text-[#5C6F87] dark:text-[#94A7BE]">
              Critical and High severity vehicles are auto-flagged here after
              batch analysis, or you can manually dispatch any vehicle from
              Inspections &amp; Reports.
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {filteredDispatches.map((item) => {
              const draft = getDraft(item);
              const isSaving = savingId === item.dispatch_id;
              const isSaved = savedId === item.dispatch_id;
              const isDirty =
                draft.assigned_to !== (item.assigned_to || "") ||
                draft.status !== item.status ||
                draft.notes !== (item.notes || "");

              return (
                <article
                  key={item.dispatch_id}
                  className="rounded-2xl border border-[#DCE3EC] bg-[#FFFFFF] p-5 dark:border-[#283A52] dark:bg-[#152338]"
                >
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div className="flex min-w-0 items-start gap-4">
                      <img
                        src={resolveAssetUrl(item.heatmap_url)}
                        alt={`Grad-CAM preview for ${item.vehicle_plate}`}
                        className="h-20 w-24 shrink-0 rounded-xl border border-[#DCE3EC] bg-[#0D1B2E] object-cover dark:border-[#3A506D]"
                      />
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <h3 className="text-base font-bold text-[#0D1B2E] tabular-nums dark:text-[#F9F7F7]">
                            {item.vehicle_plate}
                          </h3>
                          <PriorityBadge priority={item.priority_tier} size="xs" />
                          <RepairStatusBadge status={item.status} />
                        </div>
                        <p className="mt-1 text-xs text-[#5C6F87] tabular-nums dark:text-[#94A7BE]">
                          WO-{item.dispatch_id} · {item.fleet_group} ·{" "}
                          {item.mileage_km.toLocaleString()} km · {item.depot} ·{" "}
                          Severity{" "}
                          <strong className="text-[#0D1B2E] dark:text-[#F9F7F7]">
                            {item.severity_score.toFixed(1)}
                          </strong>
                        </p>
                        <div className="mt-2 flex flex-wrap gap-1">
                          {item.detected_damages.length > 0 ? (
                            item.detected_damages.map((cls) => (
                              <DamageClassTag key={cls} damageClass={cls} />
                            ))
                          ) : (
                            <span className="text-xs text-[#5C6F87] dark:text-[#94A7BE]">
                              {formatDamageClass(item.primary_damage)}
                            </span>
                          )}
                        </div>
                      </div>
                    </div>

                    <button
                      type="button"
                      onClick={() => onPrintWorkOrder(item)}
                      className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-[#DCE3EC] bg-[#F9F7F7] px-3 text-xs font-semibold text-[#0D1B2E] hover:bg-[#E9EEF5] cursor-pointer dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#F9F7F7] dark:hover:bg-[#2E415B]"
                    >
                      <Printer className="h-3.5 w-3.5 text-[#3F72AF] dark:text-[#79AEE8]" />
                      <span>Work Order</span>
                    </button>
                  </div>

                  {/* Inline Coordinator Edit Row */}
                  <div className="mt-4 grid grid-cols-1 gap-3 border-t border-[#DCE3EC] pt-4 sm:grid-cols-12 dark:border-[#283A52]">
                    <div className="sm:col-span-4">
                      <label
                        htmlFor={`tech-${item.dispatch_id}`}
                        className="block text-[11px] font-semibold uppercase tracking-wide text-[#5C6F87] dark:text-[#94A7BE]"
                      >
                        Technician / Mechanic
                      </label>
                      <input
                        id={`tech-${item.dispatch_id}`}
                        type="text"
                        value={draft.assigned_to}
                        onChange={(e) =>
                          setDraftField(item, { assigned_to: e.target.value })
                        }
                        placeholder="e.g. Tariq Mahmood (Bay 3)"
                        className="mt-1 h-9 w-full rounded-[10px] border border-[#DCE3EC] bg-[#F9F7F7] px-3 text-xs text-[#0D1B2E] outline-none focus:border-[#3F72AF] dark:border-[#3A506D] dark:bg-[#0D1B2E] dark:text-[#F9F7F7]"
                      />
                    </div>

                    <div className="sm:col-span-3">
                      <label
                        htmlFor={`status-${item.dispatch_id}`}
                        className="block text-[11px] font-semibold uppercase tracking-wide text-[#5C6F87] dark:text-[#94A7BE]"
                      >
                        Workflow Status
                      </label>
                      <select
                        id={`status-${item.dispatch_id}`}
                        value={draft.status}
                        onChange={(e) =>
                          setDraftField(item, {
                            status: e.target.value as DispatchStatus,
                          })
                        }
                        className="mt-1 h-9 w-full rounded-[10px] border border-[#DCE3EC] bg-[#F9F7F7] px-2.5 text-xs font-semibold text-[#0D1B2E] outline-none focus:border-[#3F72AF] dark:border-[#3A506D] dark:bg-[#0D1B2E] dark:text-[#F9F7F7]"
                      >
                        {DISPATCH_STATUS_ORDER.map((s) => (
                          <option key={s} value={s}>
                            {s}
                          </option>
                        ))}
                      </select>
                    </div>

                    <div className="sm:col-span-5">
                      <label
                        htmlFor={`notes-${item.dispatch_id}`}
                        className="block text-[11px] font-semibold uppercase tracking-wide text-[#5C6F87] dark:text-[#94A7BE]"
                      >
                        Workshop Notes
                      </label>
                      <div className="mt-1 flex gap-2">
                        <input
                          id={`notes-${item.dispatch_id}`}
                          type="text"
                          value={draft.notes}
                          onChange={(e) =>
                            setDraftField(item, { notes: e.target.value })
                          }
                          placeholder="Parts needed, bay instructions..."
                          className="h-9 min-w-0 flex-1 rounded-[10px] border border-[#DCE3EC] bg-[#F9F7F7] px-3 text-xs text-[#0D1B2E] outline-none focus:border-[#3F72AF] dark:border-[#3A506D] dark:bg-[#0D1B2E] dark:text-[#F9F7F7]"
                        />
                        <button
                          type="button"
                          onClick={() => handleSave(item)}
                          disabled={isSaving || !isDirty}
                          className="inline-flex h-9 shrink-0 items-center gap-1.5 rounded-[10px] bg-[#3F72AF] px-3 text-xs font-semibold text-white hover:bg-[#315E94] disabled:cursor-not-allowed disabled:opacity-45 cursor-pointer"
                        >
                          {isSaving ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin" />
                          ) : (
                            <Save className="h-3.5 w-3.5" />
                          )}
                          <span>Save</span>
                        </button>
                      </div>
                    </div>
                  </div>

                  {isSaved && (
                    <p className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-[#146C43] dark:text-[#6EE7B7]">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Dispatch updated &amp; logged
                    </p>
                  )}
                </article>
              );
            })}
          </div>
        )}
      </div>

      {/* Right 4 Cols: Chronological Notification Log */}
      <aside className="xl:col-span-4">
        <div className="rounded-2xl border border-[#DCE3EC] bg-[#FFFFFF] dark:border-[#283A52] dark:bg-[#152338]">
          <div className="flex items-center justify-between border-b border-[#DCE3EC] px-5 py-4 dark:border-[#283A52]">
            <div className="flex items-center gap-2">
              <BellRing
                className="h-4 w-4 text-[#3F72AF] dark:text-[#79AEE8]"
                aria-hidden="true"
              />
              <h2 className="text-sm font-bold text-[#0D1B2E] dark:text-[#F9F7F7]">
                Notification Log
              </h2>
            </div>
            <span className="rounded-md border border-[#DCE3EC] bg-[#F9F7F7] px-2 py-0.5 text-[11px] font-semibold text-[#3D5068] tabular-nums dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#CBD6E4]">
              {notifications.length} events
            </span>
          </div>

          <div className="max-h-[720px] divide-y divide-[#DCE3EC] overflow-y-auto dark:divide-[#283A52]">
            {notifications.length === 0 ? (
              <div className="px-5 py-10 text-center text-xs text-[#5C6F87] dark:text-[#94A7BE]">
                Auto-flagged alerts and status changes appear here in
                chronological order.
              </div>
            ) : (
              notifications.map((n) => (
                <div key={n.id} className="px-5 py-3.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold text-[#0D1B2E] tabular-nums dark:text-[#F9F7F7]">
                      {n.vehicle_plate}
                    </span>
                    <PriorityBadge priority={n.priority_tier} size="xs" />
                  </div>
                  <p className="mt-1.5 text-xs leading-relaxed text-[#3D5068] dark:text-[#CBD6E4]">
                    {n.message}
                  </p>
                  <div className="mt-1.5 flex items-center justify-between gap-2 text-[11px] text-[#5C6F87] tabular-nums dark:text-[#94A7BE]">
                    <span className="font-semibold">{n.event_type}</span>
                    <span>{formatTimestamp(n.created_at)}</span>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </aside>
    </div>
  );
}

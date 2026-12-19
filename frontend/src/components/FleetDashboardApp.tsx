"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, RefreshCw, X } from "lucide-react";
import type {
  AnalyzeBatchResponse,
  BatchSummary,
  DispatchItem,
  HealthResponse,
  InspectionDetail,
  InspectionItem,
  NotificationItem,
  PowerBISummary,
  WorkspaceTab,
} from "@/types/fleet";
import {
  deleteBatch,
  getBatches,
  getDispatches,
  getHealth,
  getInspections,
  getNotifications,
  getPowerBISummary,
  seedSampleBatch,
} from "@/lib/api";
import { ShellLayout } from "@/components/ShellLayout";
import { OverviewView } from "@/components/views/OverviewView";
import { BatchUploadView } from "@/components/views/BatchUploadView";
import { InspectionsView } from "@/components/views/InspectionsView";
import { DispatchView } from "@/components/views/DispatchView";
import { PowerBIConnectView } from "@/components/views/PowerBIConnectView";
import { InspectionDetailModal } from "@/components/InspectionDetailModal";
import { WorkOrderPrintModal } from "@/components/WorkOrderPrintModal";

async function fetchAllDashboardData() {
  const [
    healthRes,
    summaryRes,
    batchesRes,
    inspectionsRes,
    dispatchesRes,
    notifRes,
  ] = await Promise.all([
    getHealth(),
    getPowerBISummary(),
    getBatches(),
    getInspections(),
    getDispatches(),
    getNotifications(),
  ]);
  return {
    healthRes,
    summaryRes,
    batchesRes,
    inspectionsRes,
    dispatchesRes,
    notifRes,
  };
}

export function FleetDashboardApp() {
  const [activeTab, setActiveTab] = useState<WorkspaceTab>("overview");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [summary, setSummary] = useState<PowerBISummary | null>(null);
  const [batches, setBatches] = useState<BatchSummary[]>([]);
  const [inspections, setInspections] = useState<InspectionItem[]>([]);
  const [dispatches, setDispatches] = useState<DispatchItem[]>([]);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);

  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [seedingDemo, setSeedingDemo] = useState(false);
  const [deletingBatchId, setDeletingBatchId] = useState<number | null>(null);

  const [selectedBatchId, setSelectedBatchId] = useState<number | null>(null);
  const [activeInspection, setActiveInspection] =
    useState<InspectionItem | null>(null);
  const [printDispatch, setPrintDispatch] = useState<DispatchItem | null>(null);

  const [toast, setToast] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  const showToast = useCallback((type: "success" | "error", text: string) => {
    setToast({ type, text });
  }, []);

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), 5000);
    return () => clearTimeout(timer);
  }, [toast]);

  const applySnapshot = useCallback(
    (data: Awaited<ReturnType<typeof fetchAllDashboardData>>) => {
      setHealth(data.healthRes);
      setHealthError(null);
      setSummary(data.summaryRes);
      setBatches(data.batchesRes);
      setInspections(data.inspectionsRes);
      setDispatches(data.dispatchesRes);
      setNotifications(data.notifRes);
    },
    []
  );

  const loadAllData = useCallback(async () => {
    setRefreshing(true);
    try {
      const data = await fetchAllDashboardData();
      applySnapshot(data);
    } catch (err) {
      setHealth(null);
      setHealthError(
        err instanceof Error
          ? err.message
          : "Cannot reach FastAPI backend at http://localhost:8000"
      );
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [applySnapshot]);

  useEffect(() => {
    let active = true;
    fetchAllDashboardData()
      .then((data) => {
        if (!active) return;
        setHealth(data.healthRes);
        setHealthError(null);
        setSummary(data.summaryRes);
        setBatches(data.batchesRes);
        setInspections(data.inspectionsRes);
        setDispatches(data.dispatchesRes);
        setNotifications(data.notifRes);
      })
      .catch((err) => {
        if (!active) return;
        setHealth(null);
        setHealthError(
          err instanceof Error
            ? err.message
            : "Cannot reach FastAPI backend at http://localhost:8000"
        );
      })
      .finally(() => {
        if (active) {
          setLoading(false);
          setRefreshing(false);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const handleSeedSampleBatch = async (): Promise<AnalyzeBatchResponse | null> => {
    setSeedingDemo(true);
    try {
      const res = await seedSampleBatch();
      await loadAllData();
      showToast(
        "success",
        `Sample batch "${res.batch.batch_name}" analyzed (${res.inspections.length} vehicles, ${res.dispatches_created} dispatches created).`
      );
      return res;
    } catch (err) {
      showToast(
        "error",
        err instanceof Error ? err.message : "Failed to run sample test batch."
      );
      return null;
    } finally {
      setSeedingDemo(false);
    }
  };

  const handleDeleteBatch = async (batchId: number) => {
    setDeletingBatchId(batchId);
    try {
      const res = await deleteBatch(batchId);
      if (selectedBatchId === batchId) {
        setSelectedBatchId(null);
      }
      await loadAllData();
      showToast(
        "success",
        `Deleted batch "${res.batch_name || `#${batchId}`}" and cleaned stored images.`
      );
    } catch (err) {
      showToast(
        "error",
        err instanceof Error ? err.message : "Failed to delete batch."
      );
    } finally {
      setDeletingBatchId(null);
    }
  };

  const handleAnalysisComplete = async (res: AnalyzeBatchResponse) => {
    await loadAllData();
    showToast(
      "success",
      `Batch "${res.batch.batch_name}" complete: ${res.inspections.length} vehicles inspected, ${res.dispatches_created} dispatches created.`
    );
  };

  const handleInspectBatch = (batchId: number) => {
    setSelectedBatchId(batchId);
    setActiveTab("inspections");
  };

  const handleInspectionUpdated = (updated: InspectionDetail) => {
    setInspections((prev) =>
      prev.map((item) =>
        item.inspection_id === updated.inspection_id ? updated : item
      )
    );
    loadAllData();
  };

  const openDispatchCount = dispatches.filter(
    (d) => d.status !== "Resolved"
  ).length;

  return (
    <>
      <ShellLayout
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        health={health}
        healthError={healthError}
        notifications={notifications}
        openDispatchCount={openDispatchCount}
        refreshing={refreshing}
        onRefresh={() => loadAllData()}
      >
        {/* Backend Offline Banner */}
        {healthError && (
          <div
            role="alert"
            className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#F7C6C2] bg-[#FEECEB] px-4 py-3 text-xs text-[#B42318] dark:border-[#6D2B38] dark:bg-[#381922] dark:text-[#FCA5A5]"
          >
            <div className="flex items-center gap-2.5">
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span>
                <strong>Backend Connection Issue:</strong> {healthError}. Ensure
                FastAPI is running on port 8000.
              </span>
            </div>
            <button
              type="button"
              onClick={() => loadAllData()}
              className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-[#F7C6C2] bg-[#FFFFFF] px-3 text-xs font-semibold text-[#B42318] hover:bg-[#FEECEB] cursor-pointer dark:border-[#6D2B38] dark:bg-[#152338] dark:text-[#FCA5A5]"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              <span>Retry</span>
            </button>
          </div>
        )}

        {/* Transient Feedback Banner */}
        {toast && (
          <div
            role="status"
            className={`mb-5 flex items-center justify-between gap-3 rounded-2xl border px-4 py-3 text-xs font-semibold ${
              toast.type === "success"
                ? "border-[#BBE4CE] bg-[#E9F7F0] text-[#146C43] dark:border-[#235347] dark:bg-[#132E27] dark:text-[#6EE7B7]"
                : "border-[#F7C6C2] bg-[#FEECEB] text-[#B42318] dark:border-[#6D2B38] dark:bg-[#381922] dark:text-[#FCA5A5]"
            }`}
          >
            <div className="flex items-center gap-2">
              {toast.type === "success" ? (
                <CheckCircle2 className="h-4 w-4 shrink-0" />
              ) : (
                <AlertCircle className="h-4 w-4 shrink-0" />
              )}
              <span>{toast.text}</span>
            </div>
            <button
              type="button"
              onClick={() => setToast(null)}
              className="rounded p-1 hover:opacity-75 cursor-pointer"
              aria-label="Dismiss notification"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        )}

        {activeTab === "overview" && (
          <OverviewView
            health={health}
            summary={summary}
            batches={batches}
            loading={loading}
            seedingDemo={seedingDemo}
            deletingBatchId={deletingBatchId}
            onGoToUpload={() => setActiveTab("upload")}
            onGoToDispatch={() => setActiveTab("dispatch")}
            onGoToPowerBI={() => setActiveTab("powerbi")}
            onInspectBatch={handleInspectBatch}
            onSeedSampleBatch={handleSeedSampleBatch}
            onDeleteBatch={handleDeleteBatch}
          />
        )}

        {activeTab === "upload" && (
          <BatchUploadView
            seedingDemo={seedingDemo}
            onSeedSampleBatch={handleSeedSampleBatch}
            onAnalysisComplete={handleAnalysisComplete}
            onViewBatchInspections={handleInspectBatch}
          />
        )}

        {activeTab === "inspections" && (
          <InspectionsView
            batches={batches}
            inspections={inspections}
            loading={loading}
            selectedBatchId={selectedBatchId}
            onSelectBatchId={setSelectedBatchId}
            onInspectVehicle={(item) => setActiveInspection(item)}
            onGoToUpload={() => setActiveTab("upload")}
          />
        )}

        {activeTab === "dispatch" && (
          <DispatchView
            dispatches={dispatches}
            notifications={notifications}
            loading={loading}
            onDispatchUpdated={() => loadAllData()}
            onPrintWorkOrder={(d) => setPrintDispatch(d)}
          />
        )}

        {activeTab === "powerbi" && (
          <PowerBIConnectView
            health={health}
            summary={summary}
            refreshing={refreshing}
            onRefresh={() => loadAllData()}
          />
        )}
      </ShellLayout>

      <InspectionDetailModal
        inspection={activeInspection}
        onClose={() => setActiveInspection(null)}
        onUpdated={handleInspectionUpdated}
        onOpenDispatchView={() => setActiveTab("dispatch")}
      />

      <WorkOrderPrintModal
        dispatch={printDispatch}
        onClose={() => setPrintDispatch(null)}
      />
    </>
  );
}

import type {
  AnalyzeBatchResponse,
  BatchSummary,
  DispatchItem,
  DispatchStatus,
  HealthResponse,
  InspectionDetail,
  InspectionItem,
  NotificationItem,
  PowerBISummary,
  UploadQueueMetadataItem,
} from "@/types/fleet";

export const API_BASE = (
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"
).replace(/\/+$/, "");

export function resolveAssetUrl(path: string | null | undefined): string {
  if (!path) return "";
  if (/^https?:\/\//i.test(path)) return path;
  const normalized = path.startsWith("/") ? path : `/${path}`;
  return `${API_BASE}${normalized}`;
}

async function parseErrorMessage(res: Response): Promise<string> {
  const fallback = `Request failed (${res.status} ${res.statusText})`;
  try {
    const contentType = res.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      const data = await res.json();
      if (typeof data?.detail === "string") return data.detail;
      if (typeof data?.message === "string") return data.message;
      if (Array.isArray(data?.detail) && data.detail.length > 0) {
        return data.detail
          .map((item: { msg?: string }) => item.msg || JSON.stringify(item))
          .join("; ");
      }
    } else {
      const text = await res.text();
      if (text.trim()) return text.slice(0, 220);
    }
  } catch {
    // Ignore parse error and fall back to status text
  }
  return fallback;
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${API_BASE}${path}`;
  const res = await fetch(url, {
    ...init,
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json() as Promise<T>;
}

export function getHealth(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>("/api/health");
}

export function getPowerBISummary(): Promise<PowerBISummary> {
  return apiFetch<PowerBISummary>("/api/powerbi/summary");
}

export function getBatches(): Promise<BatchSummary[]> {
  return apiFetch<BatchSummary[]>("/api/batches");
}

export function deleteBatch(
  batchId: number
): Promise<{ deleted: boolean; batch_id: number; batch_name?: string; deleted_files?: number }> {
  return apiFetch(`/api/batches/${batchId}`, {
    method: "DELETE",
  });
}

export function seedSampleBatch(): Promise<AnalyzeBatchResponse> {
  return apiFetch<AnalyzeBatchResponse>("/api/demo/seed-sample-batch", {
    method: "POST",
  });
}

export async function analyzeBatch(params: {
  batch_name: string;
  depot: string;
  inspector: string;
  metadata: UploadQueueMetadataItem[];
  files: File[];
}): Promise<AnalyzeBatchResponse> {
  const formData = new FormData();
  formData.append("batch_name", params.batch_name.trim() || "Fleet Inspection Batch");
  formData.append("depot", params.depot.trim() || "Main Depot");
  formData.append("inspector", params.inspector.trim() || "Fleet Coordinator");
  formData.append("metadata_json", JSON.stringify(params.metadata));
  for (const file of params.files) {
    formData.append("files", file, file.name);
  }

  const res = await fetch(`${API_BASE}/api/batches/analyze`, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json() as Promise<AnalyzeBatchResponse>;
}

export interface InspectionFilters {
  batch_id?: number | null;
  priority?: string;
  damaged_only?: boolean;
  damage_class?: string;
  search?: string;
}

export function getInspections(
  filters: InspectionFilters = {}
): Promise<InspectionItem[]> {
  const qs = new URLSearchParams();
  if (filters.batch_id) qs.set("batch_id", String(filters.batch_id));
  if (filters.priority && filters.priority !== "All") {
    qs.set("priority", filters.priority);
  }
  if (filters.damaged_only) qs.set("damaged_only", "true");
  if (filters.damage_class && filters.damage_class !== "All") {
    qs.set("damage_class", filters.damage_class);
  }
  if (filters.search?.trim()) qs.set("search", filters.search.trim());

  const query = qs.toString();
  return apiFetch<InspectionItem[]>(
    `/api/inspections${query ? `?${query}` : ""}`
  );
}

export function getInspectionDetail(
  inspectionId: number
): Promise<InspectionDetail> {
  return apiFetch<InspectionDetail>(`/api/inspections/${inspectionId}`);
}

export function updateInspection(
  inspectionId: number,
  payload: {
    vehicle_plate?: string;
    fleet_group?: string;
    mileage_km?: number;
    notes?: string;
  }
): Promise<InspectionDetail> {
  return apiFetch<InspectionDetail>(`/api/inspections/${inspectionId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function getDispatches(filters?: {
  status?: string;
  priority?: string;
}): Promise<DispatchItem[]> {
  const qs = new URLSearchParams();
  if (filters?.status && filters.status !== "All") {
    qs.set("status", filters.status);
  }
  if (filters?.priority && filters.priority !== "All") {
    qs.set("priority", filters.priority);
  }
  const query = qs.toString();
  return apiFetch<DispatchItem[]>(`/api/dispatches${query ? `?${query}` : ""}`);
}

export function createDispatch(payload: {
  inspection_id: number;
  assigned_to?: string;
  notes?: string;
}): Promise<DispatchItem> {
  return apiFetch<DispatchItem>("/api/dispatches", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function updateDispatch(
  dispatchId: number,
  payload: {
    status?: DispatchStatus;
    assigned_to?: string;
    notes?: string;
  }
): Promise<DispatchItem> {
  return apiFetch<DispatchItem>(`/api/dispatches/${dispatchId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function getNotifications(): Promise<NotificationItem[]> {
  return apiFetch<NotificationItem[]>("/api/notifications");
}

export function fetchPowerBITablePreview(
  table: "batches" | "inspections" | "detections" | "dispatches"
): Promise<Record<string, unknown>[]> {
  return apiFetch<Record<string, unknown>[]>(`/api/powerbi/${table}`);
}

export async function downloadReportExport(
  format: "csv" | "xlsx",
  batchId?: number | null
): Promise<void> {
  const qs = new URLSearchParams({ format });
  if (batchId) qs.set("batch_id", String(batchId));
  const url = `${API_BASE}/api/reports/export?${qs.toString()}`;
  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  const blob = await res.blob();
  const disposition = res.headers.get("content-disposition") || "";
  const filenameMatch = disposition.match(/filename="?([^"]+)"?/i);
  const defaultName = `fleet_damage_report_${batchId ? `batch_${batchId}` : "all"}.${format}`;
  const filename = filenameMatch?.[1] || defaultName;

  const objectUrl = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(objectUrl);
}

export type DamageClass =
  | "crack"
  | "dent"
  | "glass_shatter"
  | "lamp_broken"
  | "scratch"
  | "tire_flat";

export type PriorityTier = "Critical" | "High" | "Medium" | "Low" | "No Damage";

export type DispatchStatus = "Open" | "Assigned" | "In Repair" | "Resolved";

export type RepairStatus =
  | "Not Required"
  | "Not Dispatched"
  | DispatchStatus;

export type WorkspaceTab =
  | "overview"
  | "upload"
  | "inspections"
  | "dispatch"
  | "powerbi";

export interface HealthResponse {
  status: string;
  model_loaded: boolean;
  model_name: string;
  keras_version?: string;
  classes: DamageClass[];
  thresholds: Record<DamageClass, number>;
  image_size: number | [number, number];
  db_counts: {
    batches: number;
    inspections: number;
    detections: number;
    dispatches: number;
  };
}

export interface BatchSummary {
  id: number;
  batch_id: number;
  batch_name: string;
  depot: string;
  inspector: string;
  created_at: string;
  total_vehicles: number;
  damaged_count: number;
  critical_count: number;
  high_count: number;
  avg_severity: number;
}

export interface DetectionItem {
  id: number;
  detection_id: number;
  damage_class: DamageClass;
  probability: number;
  threshold: number;
  detected: boolean;
  bbox_x: number;
  bbox_y: number;
  bbox_w: number;
  bbox_h: number;
  area_pct: number;
}

export interface DispatchSummary {
  id: number;
  dispatch_id: number;
  inspection_id: number;
  assigned_to: string;
  status: DispatchStatus;
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface InspectionItem {
  id: number;
  inspection_id: number;
  batch_id: number;
  batch_name: string;
  depot: string;
  inspector: string;
  filename: string;
  vehicle_plate: string;
  fleet_group: string;
  mileage_km: number;
  original_url: string;
  heatmap_url: string;
  is_damaged: boolean;
  damage_count: number;
  severity_score: number;
  priority_tier: PriorityTier;
  primary_damage: string;
  detected_damages: DamageClass[];
  detected_damages_csv: string;
  is_flagged: boolean;
  repair_status: RepairStatus;
  dispatch_id: number | null;
  notes: string;
  inspected_at: string;
  detections: DetectionItem[];
}

export interface InspectionDetail extends InspectionItem {
  dispatch: DispatchSummary | null;
}

export interface DispatchItem {
  id: number;
  dispatch_id: number;
  inspection_id: number;
  batch_id: number;
  batch_name: string;
  vehicle_plate: string;
  fleet_group: string;
  mileage_km: number;
  depot: string;
  priority_tier: PriorityTier;
  severity_score: number;
  primary_damage: string;
  detected_damages: DamageClass[];
  detected_damages_csv: string;
  heatmap_url: string;
  original_url: string;
  assigned_to: string;
  status: DispatchStatus;
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface NotificationItem {
  id: number;
  dispatch_id: number | null;
  inspection_id: number;
  vehicle_plate: string;
  priority_tier: PriorityTier;
  event_type: string;
  message: string;
  created_at: string;
}

export interface DamageDistributionRow {
  damage_class: DamageClass;
  count: number;
  avg_probability: number;
}

export interface PowerBISummary {
  total_batches: number;
  total_vehicles: number;
  damaged_vehicles: number;
  healthy_vehicles: number;
  damage_rate_pct: number;
  critical_count: number;
  high_count: number;
  medium_count: number;
  low_count: number;
  open_dispatches: number;
  avg_severity: number;
  damage_distribution: DamageDistributionRow[];
}

export interface AnalyzeBatchResponse {
  batch: BatchSummary;
  inspections: InspectionItem[];
  dispatches_created: number;
}

export interface UploadQueueMetadataItem {
  filename: string;
  vehicle_plate: string;
  fleet_group: string;
  mileage_km: number;
}

export interface QueuedUploadFile {
  id: string;
  file: File;
  isZip: boolean;
  previewUrl: string | null;
  filename: string;
  sizeBytes: number;
  vehicle_plate: string;
  fleet_group: string;
  mileage_km: number;
}

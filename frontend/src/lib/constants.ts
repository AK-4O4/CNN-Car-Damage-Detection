import type { DamageClass, DispatchStatus, PriorityTier } from "@/types/fleet";

export const DAMAGE_CLASSES: DamageClass[] = [
  "crack",
  "dent",
  "glass_shatter",
  "lamp_broken",
  "scratch",
  "tire_flat",
];

export const DAMAGE_CLASS_LABELS: Record<DamageClass, string> = {
  crack: "Crack",
  dent: "Dent",
  glass_shatter: "Glass Shatter",
  lamp_broken: "Lamp Broken",
  scratch: "Scratch",
  tire_flat: "Tire Flat",
};

export const DAMAGE_CLASS_WEIGHTS: Record<DamageClass, number> = {
  tire_flat: 45,
  glass_shatter: 42,
  lamp_broken: 32,
  crack: 24,
  dent: 20,
  scratch: 10,
};

export const DEFAULT_CLASS_THRESHOLDS: Record<DamageClass, number> = {
  crack: 0.65,
  dent: 0.35,
  glass_shatter: 0.85,
  lamp_broken: 0.6,
  scratch: 0.3,
  tire_flat: 0.9,
};

export const FLEET_GROUPS = [
  "Sedan",
  "SUV",
  "Delivery Van",
  "Heavy Truck",
  "Truck",
  "Pickup",
  "Hatchback",
  "General",
] as const;

export const PRIORITY_ORDER: PriorityTier[] = [
  "Critical",
  "High",
  "Medium",
  "Low",
  "No Damage",
];

export const DISPATCH_STATUS_ORDER: DispatchStatus[] = [
  "Open",
  "Assigned",
  "In Repair",
  "Resolved",
];

export const PRIORITY_CHART_COLORS: Record<PriorityTier, string> = {
  Critical: "#DC2626",
  High: "#EA580C",
  Medium: "#D97706",
  Low: "#3F72AF",
  "No Damage": "#16A34A",
};

export function formatDamageClass(cls: string): string {
  return (
    DAMAGE_CLASS_LABELS[cls as DamageClass] ??
    cls.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase())
  );
}

export function formatTimestamp(iso: string): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function suggestVehiclePlate(filename: string, index: number): string {
  const base = filename.replace(/\.[^.]+$/, "").trim();
  const match = base.toUpperCase().match(/[A-Z]{2,4}[-_ ]?\d{2,4}/);
  if (match) {
    return match[0].replace(/[_ ]/g, "-");
  }
  return `VEH-${String(index + 1).padStart(3, "0")}`;
}

export function buildPowerQuerySnippet(apiBase: string): string {
  return `let
    Source = Json.Document(
        Web.Contents(
            "${apiBase}/api/powerbi/inspections",
            [Headers = [Accept = "application/json"]]
        )
    ),
    TypedEmpty = #table(
        type table [
            inspection_id = Int64.Type,
            batch_id = Int64.Type,
            batch_name = type text,
            depot = type text,
            vehicle_plate = type text,
            fleet_group = type text,
            mileage_km = Int64.Type,
            filename = type text,
            is_damaged = type logical,
            damage_count = Int64.Type,
            severity_score = type number,
            priority_tier = type text,
            primary_damage = type text,
            detected_damages_csv = type text,
            is_flagged = type logical,
            repair_status = type text,
            inspected_at = type text
        ],
        {}
    ),
    Result = if not (Source is list) or List.IsEmpty(Source) then
        TypedEmpty
    else
        Table.TransformColumnTypes(
            Table.FromRecords(
                Source,
                {
                    "inspection_id", "batch_id", "batch_name", "depot",
                    "vehicle_plate", "fleet_group", "mileage_km", "filename",
                    "is_damaged", "damage_count", "severity_score", "priority_tier",
                    "primary_damage", "detected_damages_csv", "is_flagged",
                    "repair_status", "inspected_at"
                },
                MissingField.UseNull
            ),
            {
                {"inspection_id", Int64.Type},
                {"batch_id", Int64.Type},
                {"batch_name", type text},
                {"depot", type text},
                {"vehicle_plate", type text},
                {"fleet_group", type text},
                {"mileage_km", Int64.Type},
                {"filename", type text},
                {"is_damaged", type logical},
                {"damage_count", Int64.Type},
                {"severity_score", type number},
                {"priority_tier", type text},
                {"primary_damage", type text},
                {"detected_damages_csv", type text},
                {"is_flagged", type logical},
                {"repair_status", type text},
                {"inspected_at", type text}
            }
        )
in
    Result`;
}

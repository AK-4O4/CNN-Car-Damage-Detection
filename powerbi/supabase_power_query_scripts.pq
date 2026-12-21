// ============================================================================
// Fleet Vehicle Damage Analytics — Supabase Cloud Power Query M Scripts
// ============================================================================
// Copy each section separately into Power BI Desktop:
//   Home -> Get Data -> Blank Query -> View / Home -> Advanced Editor
// Choose Authentication: Anonymous for https://mcqqmvjzadmrtwyibisj.supabase.co
//
// Works over HTTPS (:443) from anywhere using Supabase PostgREST read-only
// Power BI views (pbi_batches, pbi_inspections, pbi_detections, pbi_dispatches).
// All 4 queries safely handle an empty JSON array ([]) returned when Supabase
// has 0 rows by returning a typed empty #table(...) before calling
// Table.FromRecords / Table.TransformColumnTypes.
// ============================================================================


// ----------------------------------------------------------------------------
// 1. Batches  (Supabase View: /rest/v1/pbi_batches)
// ----------------------------------------------------------------------------
let
    Source = Json.Document(
        Web.Contents(
            "https://mcqqmvjzadmrtwyibisj.supabase.co/rest/v1/pbi_batches",
            [Query = [select = "*"], Headers = [apikey = "sb_publishable_8sezHTwWsgS7o_adMSXtsg_akUJdbH9", Accept = "application/json"]]
        )
    ),
    TypedEmpty = #table(
        type table [
            batch_id = Int64.Type,
            batch_name = type text,
            depot = type text,
            inspector = type text,
            created_at = type text,
            vehicle_count = Int64.Type,
            damaged_count = Int64.Type,
            avg_severity = type number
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
                    "batch_id",
                    "batch_name",
                    "depot",
                    "inspector",
                    "created_at",
                    "vehicle_count",
                    "damaged_count",
                    "avg_severity"
                },
                MissingField.UseNull
            ),
            {
                {"batch_id", Int64.Type},
                {"batch_name", type text},
                {"depot", type text},
                {"inspector", type text},
                {"created_at", type text},
                {"vehicle_count", Int64.Type},
                {"damaged_count", Int64.Type},
                {"avg_severity", type number}
            }
        )
in
    Result


// ----------------------------------------------------------------------------
// 2. Inspections  (Supabase View: /rest/v1/pbi_inspections)
// ----------------------------------------------------------------------------
let
    Source = Json.Document(
        Web.Contents(
            "https://mcqqmvjzadmrtwyibisj.supabase.co/rest/v1/pbi_inspections",
            [Query = [select = "*"], Headers = [apikey = "sb_publishable_8sezHTwWsgS7o_adMSXtsg_akUJdbH9", Accept = "application/json"]]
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
                    "inspection_id",
                    "batch_id",
                    "batch_name",
                    "depot",
                    "vehicle_plate",
                    "fleet_group",
                    "mileage_km",
                    "filename",
                    "is_damaged",
                    "damage_count",
                    "severity_score",
                    "priority_tier",
                    "primary_damage",
                    "detected_damages_csv",
                    "is_flagged",
                    "repair_status",
                    "inspected_at"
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
    Result


// ----------------------------------------------------------------------------
// 3. DamageDetections  (Supabase View: /rest/v1/pbi_detections)
// ----------------------------------------------------------------------------
let
    Source = Json.Document(
        Web.Contents(
            "https://mcqqmvjzadmrtwyibisj.supabase.co/rest/v1/pbi_detections",
            [Query = [select = "*"], Headers = [apikey = "sb_publishable_8sezHTwWsgS7o_adMSXtsg_akUJdbH9", Accept = "application/json"]]
        )
    ),
    TypedEmpty = #table(
        type table [
            detection_id = Int64.Type,
            inspection_id = Int64.Type,
            batch_id = Int64.Type,
            vehicle_plate = type text,
            damage_class = type text,
            probability = type number,
            threshold = type number,
            detected = type logical,
            bbox_x = type number,
            bbox_y = type number,
            bbox_w = type number,
            bbox_h = type number,
            area_pct = type number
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
                    "detection_id",
                    "inspection_id",
                    "batch_id",
                    "vehicle_plate",
                    "damage_class",
                    "probability",
                    "threshold",
                    "detected",
                    "bbox_x",
                    "bbox_y",
                    "bbox_w",
                    "bbox_h",
                    "area_pct"
                },
                MissingField.UseNull
            ),
            {
                {"detection_id", Int64.Type},
                {"inspection_id", Int64.Type},
                {"batch_id", Int64.Type},
                {"vehicle_plate", type text},
                {"damage_class", type text},
                {"probability", type number},
                {"threshold", type number},
                {"detected", type logical},
                {"bbox_x", type number},
                {"bbox_y", type number},
                {"bbox_w", type number},
                {"bbox_h", type number},
                {"area_pct", type number}
            }
        )
in
    Result


// ----------------------------------------------------------------------------
// 4. RepairDispatches  (Supabase View: /rest/v1/pbi_dispatches)
// ----------------------------------------------------------------------------
let
    Source = Json.Document(
        Web.Contents(
            "https://mcqqmvjzadmrtwyibisj.supabase.co/rest/v1/pbi_dispatches",
            [Query = [select = "*"], Headers = [apikey = "sb_publishable_8sezHTwWsgS7o_adMSXtsg_akUJdbH9", Accept = "application/json"]]
        )
    ),
    TypedEmpty = #table(
        type table [
            dispatch_id = Int64.Type,
            inspection_id = Int64.Type,
            batch_id = Int64.Type,
            vehicle_plate = type text,
            fleet_group = type text,
            depot = type text,
            priority_tier = type text,
            severity_score = type number,
            primary_damage = type text,
            assigned_to = type text,
            dispatch_status = type text,
            created_at = type text,
            updated_at = type text,
            notes = type text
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
                    "dispatch_id",
                    "inspection_id",
                    "batch_id",
                    "vehicle_plate",
                    "fleet_group",
                    "depot",
                    "priority_tier",
                    "severity_score",
                    "primary_damage",
                    "assigned_to",
                    "dispatch_status",
                    "created_at",
                    "updated_at",
                    "notes"
                },
                MissingField.UseNull
            ),
            {
                {"dispatch_id", Int64.Type},
                {"inspection_id", Int64.Type},
                {"batch_id", Int64.Type},
                {"vehicle_plate", type text},
                {"fleet_group", type text},
                {"depot", type text},
                {"priority_tier", type text},
                {"severity_score", type number},
                {"primary_damage", type text},
                {"assigned_to", type text},
                {"dispatch_status", type text},
                {"created_at", type text},
                {"updated_at", type text},
                {"notes", type text}
            }
        )
in
    Result

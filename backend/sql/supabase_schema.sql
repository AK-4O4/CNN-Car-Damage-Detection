-- ============================================================================
-- FleetVision AI — Supabase PostgreSQL Schema, Indexes, Views & RLS Policies
-- Target Project: mcqqmvjzadmrtwyibisj (CNN-CarDD, eu-west-1)
-- ============================================================================

-- 1. Core Tables -------------------------------------------------------------

CREATE TABLE IF NOT EXISTS public.batches (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch_name TEXT NOT NULL,
    depot TEXT NOT NULL DEFAULT 'Main Depot',
    inspector TEXT NOT NULL DEFAULT 'Fleet Coordinator',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS public.inspections (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch_id BIGINT NOT NULL REFERENCES public.batches(id) ON DELETE CASCADE,
    filename TEXT NOT NULL,
    vehicle_plate TEXT NOT NULL,
    fleet_group TEXT NOT NULL DEFAULT 'General',
    mileage_km INTEGER NOT NULL DEFAULT 0,
    original_url TEXT NOT NULL,
    heatmap_url TEXT NOT NULL,
    is_damaged BOOLEAN NOT NULL DEFAULT FALSE,
    damage_count INTEGER NOT NULL DEFAULT 0,
    severity_score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    priority_tier TEXT NOT NULL,
    primary_damage TEXT NOT NULL DEFAULT 'None',
    detected_damages_csv TEXT NOT NULL DEFAULT '',
    is_flagged BOOLEAN NOT NULL DEFAULT FALSE,
    notes TEXT NOT NULL DEFAULT '',
    inspected_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS public.detections (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    inspection_id BIGINT NOT NULL REFERENCES public.inspections(id) ON DELETE CASCADE,
    damage_class TEXT NOT NULL,
    probability DOUBLE PRECISION NOT NULL,
    threshold DOUBLE PRECISION NOT NULL,
    detected BOOLEAN NOT NULL DEFAULT FALSE,
    bbox_x DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    bbox_y DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    bbox_w DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    bbox_h DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    area_pct DOUBLE PRECISION NOT NULL DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS public.dispatches (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    inspection_id BIGINT NOT NULL UNIQUE REFERENCES public.inspections(id) ON DELETE CASCADE,
    assigned_to TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'Open',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS public.dispatch_logs (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dispatch_id BIGINT REFERENCES public.dispatches(id) ON DELETE CASCADE,
    inspection_id BIGINT NOT NULL REFERENCES public.inspections(id) ON DELETE CASCADE,
    vehicle_plate TEXT NOT NULL,
    priority_tier TEXT NOT NULL,
    event_type TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL
);

-- 2. Foreign-Key & Filter Indexes --------------------------------------------

CREATE INDEX IF NOT EXISTS idx_inspections_batch ON public.inspections(batch_id);
CREATE INDEX IF NOT EXISTS idx_inspections_priority ON public.inspections(priority_tier);
CREATE INDEX IF NOT EXISTS idx_detections_inspection ON public.detections(inspection_id);
CREATE INDEX IF NOT EXISTS idx_dispatches_status ON public.dispatches(status);
CREATE INDEX IF NOT EXISTS idx_dispatch_logs_dispatch ON public.dispatch_logs(dispatch_id);
CREATE INDEX IF NOT EXISTS idx_dispatch_logs_inspection ON public.dispatch_logs(inspection_id);
CREATE INDEX IF NOT EXISTS idx_dispatch_logs_created ON public.dispatch_logs(created_at DESC, id DESC);

-- 3. Power BI Star-Schema Views (security_invoker = true) --------------------

CREATE OR REPLACE VIEW public.pbi_batches
WITH (security_invoker = true) AS
SELECT
    b.id AS batch_id,
    b.batch_name,
    b.depot,
    b.inspector,
    b.created_at,
    COUNT(i.id)::INTEGER AS vehicle_count,
    COALESCE(SUM(CASE WHEN i.is_damaged THEN 1 ELSE 0 END), 0)::INTEGER AS damaged_count,
    COALESCE(ROUND(AVG(i.severity_score)::numeric, 1), 0.0)::DOUBLE PRECISION AS avg_severity
FROM public.batches b
LEFT JOIN public.inspections i ON i.batch_id = b.id
GROUP BY b.id, b.batch_name, b.depot, b.inspector, b.created_at
ORDER BY b.id DESC;

CREATE OR REPLACE VIEW public.pbi_inspections
WITH (security_invoker = true) AS
SELECT
    i.id AS inspection_id,
    i.batch_id,
    b.batch_name,
    b.depot,
    i.vehicle_plate,
    i.fleet_group,
    i.mileage_km,
    i.filename,
    i.is_damaged,
    i.damage_count,
    i.severity_score,
    i.priority_tier,
    i.primary_damage,
    i.detected_damages_csv,
    i.is_flagged,
    CASE
        WHEN disp.status IS NOT NULL AND disp.status <> '' THEN disp.status
        WHEN i.priority_tier = 'No Damage' THEN 'Not Required'
        ELSE 'Not Dispatched'
    END AS repair_status,
    i.inspected_at
FROM public.inspections i
JOIN public.batches b ON b.id = i.batch_id
LEFT JOIN public.dispatches disp ON disp.inspection_id = i.id
ORDER BY i.id DESC;

CREATE OR REPLACE VIEW public.pbi_detections
WITH (security_invoker = true) AS
SELECT
    d.id AS detection_id,
    d.inspection_id,
    i.batch_id,
    i.vehicle_plate,
    d.damage_class,
    ROUND(d.probability::numeric, 4)::DOUBLE PRECISION AS probability,
    ROUND(d.threshold::numeric, 4)::DOUBLE PRECISION AS threshold,
    d.detected,
    ROUND(d.bbox_x::numeric, 4)::DOUBLE PRECISION AS bbox_x,
    ROUND(d.bbox_y::numeric, 4)::DOUBLE PRECISION AS bbox_y,
    ROUND(d.bbox_w::numeric, 4)::DOUBLE PRECISION AS bbox_w,
    ROUND(d.bbox_h::numeric, 4)::DOUBLE PRECISION AS bbox_h,
    ROUND(d.area_pct::numeric, 2)::DOUBLE PRECISION AS area_pct
FROM public.detections d
JOIN public.inspections i ON i.id = d.inspection_id
ORDER BY d.id ASC;

CREATE OR REPLACE VIEW public.pbi_dispatches
WITH (security_invoker = true) AS
SELECT
    d.id AS dispatch_id,
    d.inspection_id,
    i.batch_id,
    i.vehicle_plate,
    i.fleet_group,
    b.depot,
    i.priority_tier,
    i.severity_score,
    i.primary_damage,
    d.assigned_to,
    d.status AS dispatch_status,
    d.created_at,
    d.updated_at,
    d.notes
FROM public.dispatches d
JOIN public.inspections i ON i.id = d.inspection_id
JOIN public.batches b ON b.id = i.batch_id
ORDER BY d.id DESC;

-- 4. Row-Level Security & Least-Privilege Grants -----------------------------

ALTER TABLE public.batches ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.inspections ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.detections ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.dispatches ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.dispatch_logs ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.batches, public.inspections, public.detections, public.dispatches, public.dispatch_logs FROM anon, authenticated;

GRANT USAGE ON SCHEMA public TO anon, authenticated;
GRANT SELECT ON public.batches, public.inspections, public.detections, public.dispatches TO anon, authenticated;
GRANT SELECT ON public.pbi_batches, public.pbi_inspections, public.pbi_detections, public.pbi_dispatches TO anon, authenticated;

DROP POLICY IF EXISTS "Allow public read access on batches" ON public.batches;
CREATE POLICY "Allow public read access on batches"
    ON public.batches FOR SELECT TO anon, authenticated USING (true);

DROP POLICY IF EXISTS "Allow public read access on inspections" ON public.inspections;
CREATE POLICY "Allow public read access on inspections"
    ON public.inspections FOR SELECT TO anon, authenticated USING (true);

DROP POLICY IF EXISTS "Allow public read access on detections" ON public.detections;
CREATE POLICY "Allow public read access on detections"
    ON public.detections FOR SELECT TO anon, authenticated USING (true);

DROP POLICY IF EXISTS "Allow public read access on dispatches" ON public.dispatches;
CREATE POLICY "Allow public read access on dispatches"
    ON public.dispatches FOR SELECT TO anon, authenticated USING (true);

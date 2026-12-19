"use client";

import React, { useState, useSyncExternalStore } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Car,
  CheckCircle2,
  Database,
  Flame,
  Gauge,
  Loader2,
  Percent,
  Sparkles,
  Trash2,
  UploadCloud,
  Wrench,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type {
  BatchSummary,
  HealthResponse,
  PowerBISummary,
  PriorityTier,
} from "@/types/fleet";
import {
  DAMAGE_CLASSES,
  PRIORITY_CHART_COLORS,
  PRIORITY_ORDER,
  formatDamageClass,
  formatTimestamp,
} from "@/lib/constants";
import { PriorityBadge } from "@/components/PriorityBadge";
import { useTheme } from "@/components/ThemeProvider";

interface OverviewViewProps {
  health: HealthResponse | null;
  summary: PowerBISummary | null;
  batches: BatchSummary[];
  loading: boolean;
  seedingDemo: boolean;
  deletingBatchId: number | null;
  onGoToUpload: () => void;
  onGoToDispatch: () => void;
  onGoToPowerBI: () => void;
  onInspectBatch: (batchId: number) => void;
  onSeedSampleBatch: () => void;
  onDeleteBatch: (batchId: number) => void;
}

const subscribeNoop = () => () => {};

export function OverviewView({
  health,
  summary,
  batches,
  loading,
  seedingDemo,
  deletingBatchId,
  onGoToUpload,
  onGoToDispatch,
  onGoToPowerBI,
  onInspectBatch,
  onSeedSampleBatch,
  onDeleteBatch,
}: OverviewViewProps) {
  const { theme } = useTheme();
  const chartsMounted = useSyncExternalStore(
    subscribeNoop,
    () => true,
    () => false
  );
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);

  const isDark = theme === "dark";
  const axisTickColor = isDark ? "#CBD6E4" : "#3D5068";
  const gridStroke = isDark ? "#283A52" : "#DCE3EC";
  const tooltipBg = isDark ? "#152338" : "#FFFFFF";
  const tooltipBorder = isDark ? "#3A506D" : "#DCE3EC";
  const tooltipText = isDark ? "#F9F7F7" : "#0D1B2E";

  const totalVehicles = summary?.total_vehicles ?? 0;
  const damagedVehicles = summary?.damaged_vehicles ?? 0;
  const damageRatePct = summary?.damage_rate_pct ?? 0;
  const criticalHighCount =
    (summary?.critical_count ?? 0) + (summary?.high_count ?? 0);
  const openDispatches = summary?.open_dispatches ?? 0;
  const avgSeverity = summary?.avg_severity ?? 0;

  const classChartData = DAMAGE_CLASSES.map((cls) => {
    const row = summary?.damage_distribution?.find(
      (d) => d.damage_class === cls
    );
    return {
      damage_class: cls,
      label: formatDamageClass(cls),
      count: row?.count ?? 0,
      avgProbPct: Math.round((row?.avg_probability ?? 0) * 1000) / 10,
    };
  });

  const priorityBreakdown: Array<{
    tier: PriorityTier;
    count: number;
    pct: number;
    color: string;
  }> = [
    {
      tier: "Critical",
      count: summary?.critical_count ?? 0,
      pct:
        totalVehicles > 0
          ? Math.round(((summary?.critical_count ?? 0) / totalVehicles) * 1000) /
            10
          : 0,
      color: PRIORITY_CHART_COLORS.Critical,
    },
    {
      tier: "High",
      count: summary?.high_count ?? 0,
      pct:
        totalVehicles > 0
          ? Math.round(((summary?.high_count ?? 0) / totalVehicles) * 1000) / 10
          : 0,
      color: PRIORITY_CHART_COLORS.High,
    },
    {
      tier: "Medium",
      count: summary?.medium_count ?? 0,
      pct:
        totalVehicles > 0
          ? Math.round(((summary?.medium_count ?? 0) / totalVehicles) * 1000) /
            10
          : 0,
      color: PRIORITY_CHART_COLORS.Medium,
    },
    {
      tier: "Low",
      count: summary?.low_count ?? 0,
      pct:
        totalVehicles > 0
          ? Math.round(((summary?.low_count ?? 0) / totalVehicles) * 1000) / 10
          : 0,
      color: PRIORITY_CHART_COLORS.Low,
    },
    {
      tier: "No Damage",
      count: summary?.healthy_vehicles ?? 0,
      pct:
        totalVehicles > 0
          ? Math.round(
              ((summary?.healthy_vehicles ?? 0) / totalVehicles) * 1000
            ) / 10
          : 0,
      color: PRIORITY_CHART_COLORS["No Damage"],
    },
  ];

  const pieData = priorityBreakdown.filter((item) => item.count > 0);

  if (!loading && totalVehicles === 0 && batches.length === 0) {
    return (
      <div className="space-y-6">
        {/* Top Status Strip */}
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#DCE3EC] bg-[#FFFFFF] px-5 py-3.5 dark:border-[#283A52] dark:bg-[#152338]">
          <div className="flex items-center gap-2.5">
            <Activity
              className={`h-4 w-4 ${
                health?.model_loaded
                  ? "text-[#146C43] dark:text-[#6EE7B7]"
                  : "text-[#B42318] dark:text-[#FCA5A5]"
              }`}
              aria-hidden="true"
            />
            <span className="text-xs font-semibold text-[#0D1B2E] dark:text-[#F9F7F7]">
              {health?.model_loaded
                ? "Deterministic CarDD CNN & Grad-CAM Pipeline Ready"
                : "Waiting for FastAPI Inference Backend"}
            </span>
          </div>
          <button
            type="button"
            onClick={onGoToPowerBI}
            className="inline-flex items-center gap-2 rounded-lg border border-[#DCE3EC] bg-[#F9F7F7] px-3 py-1.5 text-xs font-semibold text-[#0D1B2E] transition-colors hover:bg-[#E9EEF5] cursor-pointer dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#F9F7F7] dark:hover:bg-[#2E415B]"
          >
            <Database className="h-3.5 w-3.5 text-[#3F72AF] dark:text-[#79AEE8]" />
            <span>
              Power BI Sync: {health?.status === "ok" ? "Live Ready" : "Standby"}
            </span>
          </button>
        </div>

        {/* Helpful Empty State */}
        <section className="rounded-2xl border border-[#DCE3EC] bg-[#FFFFFF] p-8 sm:p-12 dark:border-[#283A52] dark:bg-[#152338]">
          <div className="mx-auto max-w-2xl text-center">
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl border border-[#C3D7F2] bg-[#EAF2FC] text-[#3F72AF] dark:border-[#31517E] dark:bg-[#27374D] dark:text-[#79AEE8]">
              <Car className="h-7 w-7" aria-hidden="true" />
            </div>
            <h2 className="mt-5 text-2xl font-bold tracking-tight text-[#0D1B2E] dark:text-[#F9F7F7]">
              No vehicle inspections recorded yet
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-[#3D5068] dark:text-[#CBD6E4]">
              Upload a batch of fleet vehicle images or a ZIP archive to run
              6-class CarDD CNN damage detection, Grad-CAM localization overlays,
              and automated repair dispatch triage — or seed a 6-vehicle synthetic
              test batch immediately.
            </p>
            <div className="mt-7 flex flex-col items-center justify-center gap-3 sm:flex-row">
              <button
                type="button"
                onClick={onGoToUpload}
                className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-xl bg-[#3F72AF] px-5 text-sm font-semibold text-white transition-colors hover:bg-[#315E94] cursor-pointer sm:w-auto"
              >
                <UploadCloud className="h-4 w-4" aria-hidden="true" />
                <span>Upload Vehicle Batch</span>
              </button>
              <button
                type="button"
                onClick={onSeedSampleBatch}
                disabled={seedingDemo}
                className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-xl border border-[#DCE3EC] bg-[#F9F7F7] px-5 text-sm font-semibold text-[#0D1B2E] transition-colors hover:bg-[#E9EEF5] disabled:opacity-60 cursor-pointer sm:w-auto dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#F9F7F7] dark:hover:bg-[#2E415B]"
              >
                {seedingDemo ? (
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                ) : (
                  <Sparkles
                    className="h-4 w-4 text-[#3F72AF] dark:text-[#79AEE8]"
                    aria-hidden="true"
                  />
                )}
                <span>
                  {seedingDemo
                    ? "Running CNN Sample Batch..."
                    : "Run Sample Test Batch"}
                </span>
              </button>
            </div>
          </div>
        </section>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Operational Action Bar + Power BI Sync Pill */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={onGoToPowerBI}
            className="inline-flex items-center gap-2 rounded-xl border border-[#DCE3EC] bg-[#FFFFFF] px-3.5 py-2 text-xs font-semibold text-[#0D1B2E] transition-colors hover:bg-[#F1F4F8] cursor-pointer dark:border-[#283A52] dark:bg-[#152338] dark:text-[#F9F7F7] dark:hover:bg-[#27374D]"
          >
            <span
              className={`h-2 w-2 rounded-full ${
                health?.status === "ok" ? "bg-[#16A34A]" : "bg-[#DC2626]"
              }`}
              aria-hidden="true"
            />
            <span>
              Power BI Live Sync:{" "}
              {health?.status === "ok" ? "Connected" : "Unavailable"}
            </span>
            <ArrowRight className="h-3.5 w-3.5 text-[#5C6F87] dark:text-[#94A7BE]" />
          </button>
          <span className="text-xs font-medium text-[#5C6F87] tabular-nums dark:text-[#94A7BE]">
            {summary?.total_batches ?? batches.length} batch
            {(summary?.total_batches ?? batches.length) === 1 ? "" : "es"} stored
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onSeedSampleBatch}
            disabled={seedingDemo}
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-[#DCE3EC] bg-[#FFFFFF] px-3.5 text-xs font-semibold text-[#0D1B2E] transition-colors hover:bg-[#F1F4F8] disabled:opacity-60 cursor-pointer dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#F9F7F7] dark:hover:bg-[#2E415B]"
          >
            {seedingDemo ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            ) : (
              <Sparkles
                className="h-3.5 w-3.5 text-[#3F72AF] dark:text-[#79AEE8]"
                aria-hidden="true"
              />
            )}
            <span>{seedingDemo ? "Seeding..." : "Run Sample Test Batch"}</span>
          </button>
          <button
            type="button"
            onClick={onGoToUpload}
            className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-[#3F72AF] px-3.5 text-xs font-semibold text-white transition-colors hover:bg-[#315E94] cursor-pointer"
          >
            <UploadCloud className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Upload Batch</span>
          </button>
        </div>
      </div>

      {/* 6 KPI Cards */}
      <section
        aria-label="Fleet damage metrics"
        className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6"
      >
        <KpiCard
          title="Total Vehicles"
          value={String(totalVehicles)}
          subtitle={`${summary?.healthy_vehicles ?? 0} undamaged`}
          icon={Car}
          tone="neutral"
        />
        <KpiCard
          title="Damaged Vehicles"
          value={String(damagedVehicles)}
          subtitle="1+ class detected"
          icon={AlertTriangle}
          tone="amber"
        />
        <KpiCard
          title="Damage Rate"
          value={`${damageRatePct.toFixed(1)}%`}
          subtitle="Fleet defect ratio"
          icon={Percent}
          tone="cobalt"
        />
        <KpiCard
          title="Critical / High"
          value={String(criticalHighCount)}
          subtitle={`${summary?.critical_count ?? 0} Critical · ${summary?.high_count ?? 0} High`}
          icon={Flame}
          tone="red"
        />
        <KpiCard
          title="Open Dispatches"
          value={String(openDispatches)}
          subtitle="Active repair orders"
          icon={Wrench}
          tone="cobalt"
          onClick={onGoToDispatch}
        />
        <KpiCard
          title="Avg Severity"
          value={avgSeverity.toFixed(1)}
          subtitle="Weighted 0–100 index"
          icon={Gauge}
          tone="neutral"
        />
      </section>

      {/* Charts Row */}
      <section className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        {/* Damage Class Distribution Bar Chart */}
        <div className="rounded-2xl border border-[#DCE3EC] bg-[#FFFFFF] p-5 xl:col-span-7 dark:border-[#283A52] dark:bg-[#152338]">
          <div className="flex items-start justify-between gap-3">
            <div>
              <h2 className="text-base font-bold text-[#0D1B2E] dark:text-[#F9F7F7]">
                Damage Class Distribution
              </h2>
              <p className="mt-0.5 text-xs text-[#5C6F87] dark:text-[#94A7BE]">
                Detected incidents across the 6 CarDD multi-label CNN classes
              </p>
            </div>
            <span className="rounded-md border border-[#DCE3EC] bg-[#F9F7F7] px-2.5 py-1 text-[11px] font-semibold text-[#3D5068] tabular-nums dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#CBD6E4]">
              6 Classes
            </span>
          </div>

          <div className="mt-4 h-72 w-full min-w-0">
            {chartsMounted ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={classChartData}
                  margin={{ top: 10, right: 12, left: -12, bottom: 8 }}
                >
                  <CartesianGrid
                    strokeDasharray="3 3"
                    vertical={false}
                    stroke={gridStroke}
                  />
                  <XAxis
                    dataKey="label"
                    tick={{ fill: axisTickColor, fontSize: 12 }}
                    axisLine={{ stroke: gridStroke }}
                    tickLine={false}
                    interval={0}
                  />
                  <YAxis
                    allowDecimals={false}
                    tick={{ fill: axisTickColor, fontSize: 12 }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    cursor={{
                      fill: isDark
                        ? "rgba(63, 114, 175, 0.14)"
                        : "rgba(63, 114, 175, 0.08)",
                    }}
                    contentStyle={{
                      backgroundColor: tooltipBg,
                      borderColor: tooltipBorder,
                      borderRadius: "10px",
                      color: tooltipText,
                      fontSize: "12px",
                    }}
                    formatter={(value, _name, item) => [
                      `${value} vehicles (avg prob ${item?.payload?.avgProbPct ?? 0}%)`,
                      "Detected",
                    ]}
                  />
                  <Bar
                    dataKey="count"
                    fill="#3F72AF"
                    radius={[6, 6, 0, 0]}
                    maxBarSize={44}
                  />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full w-full animate-pulse rounded-xl bg-[#F1F4F8] dark:bg-[#27374D]" />
            )}
          </div>
        </div>

        {/* Priority Tier Breakdown */}
        <div className="rounded-2xl border border-[#DCE3EC] bg-[#FFFFFF] p-5 xl:col-span-5 dark:border-[#283A52] dark:bg-[#152338]">
          <div className="flex items-start justify-between gap-3">
            <div>
              <h2 className="text-base font-bold text-[#0D1B2E] dark:text-[#F9F7F7]">
                Priority Tier Breakdown
              </h2>
              <p className="mt-0.5 text-xs text-[#5C6F87] dark:text-[#94A7BE]">
                Safety triage tiers driving automated repair dispatch
              </p>
            </div>
            <span className="rounded-md border border-[#DCE3EC] bg-[#F9F7F7] px-2.5 py-1 text-[11px] font-semibold text-[#3D5068] tabular-nums dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#CBD6E4]">
              {totalVehicles} Total
            </span>
          </div>

          <div className="mt-4 grid grid-cols-1 items-center gap-4 sm:grid-cols-12">
            <div className="h-52 w-full min-w-0 sm:col-span-6">
              {chartsMounted && pieData.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={pieData}
                      dataKey="count"
                      nameKey="tier"
                      innerRadius={48}
                      outerRadius={78}
                      paddingAngle={2}
                      stroke="none"
                    >
                      {pieData.map((entry) => (
                        <Cell key={entry.tier} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={{
                        backgroundColor: tooltipBg,
                        borderColor: tooltipBorder,
                        borderRadius: "10px",
                        color: tooltipText,
                        fontSize: "12px",
                      }}
                      formatter={(value, name) => [`${value} vehicles`, String(name)]}
                    />
                  </PieChart>
                </ResponsiveContainer>
              ) : (
                <div className="flex h-full items-center justify-center rounded-xl border border-dashed border-[#DCE3EC] text-xs text-[#5C6F87] dark:border-[#3A506D] dark:text-[#94A7BE]">
                  No tier records
                </div>
              )}
            </div>

            <div className="space-y-2.5 sm:col-span-6">
              {PRIORITY_ORDER.map((tier) => {
                const row = priorityBreakdown.find((p) => p.tier === tier)!;
                return (
                  <div
                    key={tier}
                    className="flex items-center justify-between gap-2 rounded-lg border border-[#DCE3EC] bg-[#F9F7F7] px-3 py-2 dark:border-[#283A52] dark:bg-[#0D1B2E]"
                  >
                    <div className="flex items-center gap-2">
                      <span
                        className="h-2.5 w-2.5 shrink-0 rounded-full"
                        style={{ backgroundColor: row.color }}
                        aria-hidden="true"
                      />
                      <span className="text-xs font-semibold text-[#0D1B2E] dark:text-[#F9F7F7]">
                        {tier}
                      </span>
                    </div>
                    <div className="flex items-center gap-2 text-xs tabular-nums">
                      <span className="font-bold text-[#0D1B2E] dark:text-[#F9F7F7]">
                        {row.count}
                      </span>
                      <span className="text-[#5C6F87] dark:text-[#94A7BE]">
                        ({row.pct.toFixed(0)}%)
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </section>

      {/* Recent Batches Table */}
      <section className="rounded-2xl border border-[#DCE3EC] bg-[#FFFFFF] dark:border-[#283A52] dark:bg-[#152338]">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#DCE3EC] px-5 py-4 dark:border-[#283A52]">
          <div>
            <h2 className="text-base font-bold text-[#0D1B2E] dark:text-[#F9F7F7]">
              Recent Inspection Batches
            </h2>
            <p className="mt-0.5 text-xs text-[#5C6F87] dark:text-[#94A7BE]">
              Click a batch to open filtered vehicle inspections, or remove test
              batches cleanly
            </p>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[780px] border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-[#DCE3EC] bg-[#F1F4F8] text-xs font-semibold uppercase tracking-wide text-[#3D5068] dark:border-[#283A52] dark:bg-[#27374D] dark:text-[#CBD6E4]">
                <th className="px-5 py-3">Batch Name</th>
                <th className="px-4 py-3">Depot &amp; Inspector</th>
                <th className="px-4 py-3 text-right">Vehicles</th>
                <th className="px-4 py-3 text-right">Damaged</th>
                <th className="px-4 py-3">Flagged Priority</th>
                <th className="px-4 py-3 text-right">Avg Severity</th>
                <th className="px-4 py-3">Created</th>
                <th className="px-5 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DCE3EC] dark:divide-[#283A52]">
              {batches.map((b) => {
                const isDeleting = deletingBatchId === b.batch_id;
                const confirming = confirmDeleteId === b.batch_id;
                return (
                  <tr
                    key={b.batch_id}
                    className="transition-colors hover:bg-[#F9F7F7] dark:hover:bg-[#1D2E47]"
                  >
                    <td className="px-5 py-3.5">
                      <button
                        type="button"
                        onClick={() => onInspectBatch(b.batch_id)}
                        className="text-left font-semibold text-[#3F72AF] hover:underline cursor-pointer dark:text-[#79AEE8]"
                      >
                        {b.batch_name}
                      </button>
                      <p className="text-xs text-[#5C6F87] tabular-nums dark:text-[#94A7BE]">
                        Batch #{b.batch_id}
                      </p>
                    </td>
                    <td className="px-4 py-3.5">
                      <p className="font-medium text-[#0D1B2E] dark:text-[#F9F7F7]">
                        {b.depot}
                      </p>
                      <p className="text-xs text-[#5C6F87] dark:text-[#94A7BE]">
                        {b.inspector}
                      </p>
                    </td>
                    <td className="px-4 py-3.5 text-right font-semibold tabular-nums">
                      {b.total_vehicles}
                    </td>
                    <td className="px-4 py-3.5 text-right font-semibold tabular-nums">
                      {b.damaged_count}
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="flex flex-wrap items-center gap-1.5">
                        {b.critical_count > 0 && (
                          <span className="inline-flex items-center gap-1 rounded-md border border-[#F7C6C2] bg-[#FEECEB] px-2 py-0.5 text-xs font-semibold text-[#B42318] tabular-nums dark:border-[#6D2B38] dark:bg-[#381922] dark:text-[#FCA5A5]">
                            {b.critical_count} Critical
                          </span>
                        )}
                        {b.high_count > 0 && (
                          <span className="inline-flex items-center gap-1 rounded-md border border-[#F7D7B2] bg-[#FFF2E2] px-2 py-0.5 text-xs font-semibold text-[#B54708] tabular-nums dark:border-[#694426] dark:bg-[#362417] dark:text-[#FDBA74]">
                            {b.high_count} High
                          </span>
                        )}
                        {b.critical_count === 0 && b.high_count === 0 && (
                          <PriorityBadge
                            priority={b.damaged_count > 0 ? "Medium" : "No Damage"}
                            size="xs"
                          />
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3.5 text-right font-semibold tabular-nums">
                      {b.avg_severity.toFixed(1)}
                    </td>
                    <td className="px-4 py-3.5 text-xs text-[#5C6F87] tabular-nums dark:text-[#94A7BE]">
                      {formatTimestamp(b.created_at)}
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <div className="inline-flex items-center justify-end gap-2">
                        <button
                          type="button"
                          onClick={() => onInspectBatch(b.batch_id)}
                          className="rounded-lg border border-[#DCE3EC] bg-[#FFFFFF] px-2.5 py-1.5 text-xs font-semibold text-[#0D1B2E] hover:bg-[#F1F4F8] cursor-pointer dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#F9F7F7] dark:hover:bg-[#2E415B]"
                        >
                          View
                        </button>
                        {confirming ? (
                          <div className="inline-flex items-center gap-1">
                            <button
                              type="button"
                              disabled={isDeleting}
                              onClick={() => {
                                setConfirmDeleteId(null);
                                onDeleteBatch(b.batch_id);
                              }}
                              className="rounded-lg bg-[#DC2626] px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-[#B91C1C] disabled:opacity-60 cursor-pointer"
                            >
                              {isDeleting ? "Deleting..." : "Confirm"}
                            </button>
                            <button
                              type="button"
                              onClick={() => setConfirmDeleteId(null)}
                              className="rounded-lg border border-[#DCE3EC] px-2 py-1.5 text-xs font-medium text-[#3D5068] hover:bg-[#F1F4F8] cursor-pointer dark:border-[#3A506D] dark:text-[#CBD6E4] dark:hover:bg-[#27374D]"
                            >
                              Cancel
                            </button>
                          </div>
                        ) : (
                          <button
                            type="button"
                            disabled={isDeleting}
                            onClick={() => setConfirmDeleteId(b.batch_id)}
                            className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-[#DCE3EC] text-[#B42318] hover:bg-[#FEECEB] disabled:opacity-60 cursor-pointer dark:border-[#3A506D] dark:text-[#FCA5A5] dark:hover:bg-[#381922]"
                            aria-label={`Delete batch ${b.batch_name}`}
                            title="Delete batch and stored files"
                          >
                            {isDeleting ? (
                              <Loader2 className="h-3.5 w-3.5 animate-spin" />
                            ) : (
                              <Trash2 className="h-3.5 w-3.5" />
                            )}
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
              {batches.length === 0 && (
                <tr>
                  <td
                    colSpan={8}
                    className="px-5 py-8 text-center text-xs text-[#5C6F87] dark:text-[#94A7BE]"
                  >
                    <CheckCircle2 className="mx-auto mb-2 h-5 w-5 text-[#146C43] dark:text-[#6EE7B7]" />
                    No batches found.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

function KpiCard({
  title,
  value,
  subtitle,
  icon: Icon,
  tone,
  onClick,
}: {
  title: string;
  value: string;
  subtitle: string;
  icon: React.ComponentType<{ className?: string }>;
  tone: "neutral" | "cobalt" | "amber" | "red";
  onClick?: () => void;
}) {
  const iconTone =
    tone === "red"
      ? "bg-[#FEECEB] text-[#B42318] dark:bg-[#381922] dark:text-[#FCA5A5]"
      : tone === "amber"
        ? "bg-[#FFF2E2] text-[#B54708] dark:bg-[#362417] dark:text-[#FDBA74]"
        : tone === "cobalt"
          ? "bg-[#EAF2FC] text-[#3F72AF] dark:bg-[#1A2E4B] dark:text-[#79AEE8]"
          : "bg-[#F1F4F8] text-[#3D5068] dark:bg-[#27374D] dark:text-[#CBD6E4]";

  const content = (
    <div className="flex h-full flex-col justify-between rounded-2xl border border-[#DCE3EC] bg-[#FFFFFF] p-4 text-left transition-colors dark:border-[#283A52] dark:bg-[#152338]">
      <div className="flex items-start justify-between gap-2">
        <span className="text-xs font-semibold text-[#5C6F87] dark:text-[#94A7BE]">
          {title}
        </span>
        <span
          className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${iconTone}`}
        >
          <Icon className="h-4 w-4" aria-hidden="true" />
        </span>
      </div>
      <div className="mt-3">
        <p className="text-2xl font-bold tracking-tight text-[#0D1B2E] tabular-nums dark:text-[#F9F7F7]">
          {value}
        </p>
        <p className="mt-1 truncate text-xs text-[#5C6F87] dark:text-[#94A7BE]">
          {subtitle}
        </p>
      </div>
    </div>
  );

  if (onClick) {
    return (
      <button
        type="button"
        onClick={onClick}
        className="w-full cursor-pointer text-left hover:opacity-95"
      >
        {content}
      </button>
    );
  }
  return content;
}

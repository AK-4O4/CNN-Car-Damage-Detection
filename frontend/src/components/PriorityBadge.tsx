"use client";

import React from "react";
import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Info,
  ShieldAlert,
  Wrench,
} from "lucide-react";
import type { PriorityTier, RepairStatus } from "@/types/fleet";
import { formatDamageClass } from "@/lib/constants";

const PRIORITY_STYLES: Record<
  PriorityTier,
  {
    wrapper: string;
    icon: React.ComponentType<{ className?: string }>;
  }
> = {
  Critical: {
    wrapper:
      "bg-[#FEECEB] text-[#B42318] border-[#F7C6C2] dark:bg-[#381922] dark:text-[#FCA5A5] dark:border-[#6D2B38]",
    icon: AlertOctagon,
  },
  High: {
    wrapper:
      "bg-[#FFF2E2] text-[#B54708] border-[#F7D7B2] dark:bg-[#362417] dark:text-[#FDBA74] dark:border-[#694426]",
    icon: AlertTriangle,
  },
  Medium: {
    wrapper:
      "bg-[#FEF8E1] text-[#925B00] border-[#F3DF9B] dark:bg-[#302A15] dark:text-[#FDE047] dark:border-[#5B4F22]",
    icon: ShieldAlert,
  },
  Low: {
    wrapper:
      "bg-[#EAF2FC] text-[#26538D] border-[#C3D7F2] dark:bg-[#1A2E4B] dark:text-[#93C5FD] dark:border-[#31517E]",
    icon: Info,
  },
  "No Damage": {
    wrapper:
      "bg-[#E9F7F0] text-[#146C43] border-[#BBE4CE] dark:bg-[#132E27] dark:text-[#6EE7B7] dark:border-[#235347]",
    icon: CheckCircle2,
  },
};

export function PriorityBadge({
  priority,
  size = "sm",
}: {
  priority: PriorityTier;
  size?: "xs" | "sm";
}) {
  const cfg = PRIORITY_STYLES[priority] ?? PRIORITY_STYLES.Low;
  const Icon = cfg.icon;
  const sizeClasses =
    size === "xs" ? "px-2 py-0.5 text-[11px] gap-1" : "px-2.5 py-1 text-xs gap-1.5";

  return (
    <span
      className={`inline-flex items-center whitespace-nowrap rounded-md border font-semibold ${sizeClasses} ${cfg.wrapper}`}
    >
      <Icon className={size === "xs" ? "h-3 w-3 shrink-0" : "h-3.5 w-3.5 shrink-0"} aria-hidden="true" />
      <span>{priority}</span>
    </span>
  );
}

const REPAIR_STATUS_STYLES: Record<RepairStatus, string> = {
  Open: "bg-[#FEECEB] text-[#B42318] border-[#F7C6C2] dark:bg-[#381922] dark:text-[#FCA5A5] dark:border-[#6D2B38]",
  Assigned:
    "bg-[#EAF2FC] text-[#26538D] border-[#C3D7F2] dark:bg-[#1A2E4B] dark:text-[#93C5FD] dark:border-[#31517E]",
  "In Repair":
    "bg-[#FFF2E2] text-[#B54708] border-[#F7D7B2] dark:bg-[#362417] dark:text-[#FDBA74] dark:border-[#694426]",
  Resolved:
    "bg-[#E9F7F0] text-[#146C43] border-[#BBE4CE] dark:bg-[#132E27] dark:text-[#6EE7B7] dark:border-[#235347]",
  "Not Dispatched":
    "bg-[#F1F4F8] text-[#4A5E75] border-[#DCE3EC] dark:bg-[#27374D] dark:text-[#CBD6E4] dark:border-[#3A506D]",
  "Not Required":
    "bg-[#F1F4F8] text-[#5C6F87] border-[#DCE3EC] dark:bg-[#1C2C43] dark:text-[#94A7BE] dark:border-[#283A52]",
};

export function RepairStatusBadge({ status }: { status: RepairStatus }) {
  const style =
    REPAIR_STATUS_STYLES[status] ?? REPAIR_STATUS_STYLES["Not Dispatched"];
  const Icon =
    status === "In Repair"
      ? Wrench
      : status === "Resolved"
        ? CheckCircle2
        : Clock;

  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-md border px-2.5 py-1 text-xs font-medium ${style}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{status}</span>
    </span>
  );
}

export function DamageClassTag({ damageClass }: { damageClass: string }) {
  return (
    <span className="inline-flex items-center whitespace-nowrap rounded-md border border-[#DCE3EC] bg-[#F1F4F8] px-2 py-0.5 text-[11px] font-medium text-[#24374F] dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#E5ECF5]">
      {formatDamageClass(damageClass)}
    </span>
  );
}

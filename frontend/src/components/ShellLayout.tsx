"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  Activity,
  BarChart3,
  Bell,
  ClipboardCheck,
  Database,
  LayoutDashboard,
  Menu,
  Moon,
  RefreshCw,
  Sun,
  UploadCloud,
  Wrench,
  X,
} from "lucide-react";
import type {
  HealthResponse,
  NotificationItem,
  WorkspaceTab,
} from "@/types/fleet";
import { useTheme } from "@/components/ThemeProvider";
import { PriorityBadge } from "@/components/PriorityBadge";
import { formatTimestamp } from "@/lib/constants";

interface ShellLayoutProps {
  activeTab: WorkspaceTab;
  onSelectTab: (tab: WorkspaceTab) => void;
  health: HealthResponse | null;
  healthError: string | null;
  notifications: NotificationItem[];
  openDispatchCount: number;
  refreshing: boolean;
  onRefresh: () => void;
  children: React.ReactNode;
}

const NAV_ITEMS: Array<{
  id: WorkspaceTab;
  label: string;
  description: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  {
    id: "overview",
    label: "Overview",
    description: "Fleet KPIs, class trends & batch history",
    icon: LayoutDashboard,
  },
  {
    id: "upload",
    label: "Batch Upload",
    description: "Intake photos or ZIP archives for CNN analysis",
    icon: UploadCloud,
  },
  {
    id: "inspections",
    label: "Inspections & Reports",
    description: "Grad-CAM localization, probabilities & exports",
    icon: ClipboardCheck,
  },
  {
    id: "dispatch",
    label: "Repair Dispatch",
    description: "Priority work queue, mechanics & work orders",
    icon: Wrench,
  },
  {
    id: "powerbi",
    label: "Power BI Connect",
    description: "Live OData/JSON table feeds & M scripts",
    icon: Database,
  },
];

export function ShellLayout({
  activeTab,
  onSelectTab,
  health,
  healthError,
  notifications,
  openDispatchCount,
  refreshing,
  onRefresh,
  children,
}: ShellLayoutProps) {
  const { theme, toggleTheme, mounted } = useTheme();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [seenCount, setSeenCount] = useState(0);
  const notifRef = useRef<HTMLDivElement>(null);

  const unreadCount = Math.max(0, notifications.length - seenCount);
  const currentNav =
    NAV_ITEMS.find((item) => item.id === activeTab) ?? NAV_ITEMS[0];

  useEffect(() => {
    const handleOutside = (event: MouseEvent) => {
      if (
        notifRef.current &&
        !notifRef.current.contains(event.target as Node)
      ) {
        setNotifOpen(false);
      }
    };
    const handleEsc = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setNotifOpen(false);
        setMobileNavOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutside);
    document.addEventListener("keydown", handleEsc);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      document.removeEventListener("keydown", handleEsc);
    };
  }, []);

  const handleToggleNotifications = () => {
    setNotifOpen((prev) => {
      const next = !prev;
      if (next) {
        setSeenCount(notifications.length);
      }
      return next;
    });
  };

  const handleNavigate = (tab: WorkspaceTab) => {
    onSelectTab(tab);
    setMobileNavOpen(false);
  };

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-[#FFFFFF] dark:bg-[#152338]">
      <div>
        <div className="flex h-16 items-center justify-between border-b border-[#DCE3EC] px-5 dark:border-[#283A52]">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#3F72AF] text-white">
              <BarChart3 className="h-5 w-5" aria-hidden="true" />
            </div>
            <div className="min-w-0">
              <p className="truncate text-sm font-bold tracking-tight text-[#0D1B2E] dark:text-[#F9F7F7]">
                CarDD FleetVision
              </p>
              <p className="truncate text-[11px] font-medium text-[#5C6F87] dark:text-[#94A7BE]">
                Damage &amp; Dispatch Console
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setMobileNavOpen(false)}
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-[#DCE3EC] text-[#3D5068] hover:bg-[#F1F4F8] lg:hidden dark:border-[#3A506D] dark:text-[#CBD6E4] dark:hover:bg-[#27374D]"
            aria-label="Close navigation menu"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav className="space-y-1 p-3" aria-label="Primary workspace navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = item.id === activeTab;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => handleNavigate(item.id)}
                className={`flex w-full items-center justify-between rounded-xl px-3.5 py-2.5 text-left text-sm font-medium transition-colors cursor-pointer ${
                  isActive
                    ? "bg-[#3F72AF] text-white"
                    : "text-[#3D5068] hover:bg-[#F1F4F8] hover:text-[#0D1B2E] dark:text-[#CBD6E4] dark:hover:bg-[#27374D] dark:hover:text-[#F9F7F7]"
                }`}
                aria-current={isActive ? "page" : undefined}
              >
                <span className="flex min-w-0 items-center gap-3">
                  <Icon
                    className={`h-4 w-4 shrink-0 ${
                      isActive
                        ? "text-white"
                        : "text-[#5C6F87] dark:text-[#94A7BE]"
                    }`}
                    aria-hidden="true"
                  />
                  <span className="truncate">{item.label}</span>
                </span>
                {item.id === "dispatch" && openDispatchCount > 0 && (
                  <span
                    className={`ml-2 inline-flex min-w-[22px] items-center justify-center rounded-md px-1.5 py-0.5 text-[11px] font-semibold tabular-nums ${
                      isActive
                        ? "bg-white text-[#3F72AF]"
                        : "bg-[#FEECEB] text-[#B42318] dark:bg-[#381922] dark:text-[#FCA5A5]"
                    }`}
                  >
                    {openDispatchCount}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </div>

      <div className="border-t border-[#DCE3EC] p-4 dark:border-[#283A52]">
        <div className="rounded-xl border border-[#DCE3EC] bg-[#F9F7F7] p-3.5 dark:border-[#283A52] dark:bg-[#0D1B2E]">
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-2 text-xs font-semibold text-[#0D1B2E] dark:text-[#F9F7F7]">
              <Activity
                className={`h-3.5 w-3.5 ${
                  health?.model_loaded
                    ? "text-[#146C43] dark:text-[#6EE7B7]"
                    : "text-[#B42318] dark:text-[#FCA5A5]"
                }`}
                aria-hidden="true"
              />
              Inference Engine
            </span>
            <span
              className={`rounded px-1.5 py-0.5 text-[11px] font-semibold ${
                health?.model_loaded
                  ? "bg-[#E9F7F0] text-[#146C43] dark:bg-[#132E27] dark:text-[#6EE7B7]"
                  : "bg-[#FEECEB] text-[#B42318] dark:bg-[#381922] dark:text-[#FCA5A5]"
              }`}
            >
              {health?.model_loaded ? "Online" : "Offline"}
            </span>
          </div>
          <p className="mt-1.5 text-[11px] leading-relaxed text-[#5C6F87] dark:text-[#94A7BE]">
            {health?.model_loaded
              ? `${health.classes.length} CarDD classes · ${health.db_counts.inspections} inspections`
              : healthError || "Connecting to FastAPI on port 8000..."}
          </p>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-dvh w-full bg-[#F9F7F7] text-[#0D1B2E] dark:bg-[#0D1B2E] dark:text-[#F9F7F7]">
      {/* Desktop Sidebar */}
      <aside className="no-print hidden w-64 shrink-0 border-r border-[#DCE3EC] lg:block dark:border-[#283A52]">
        <div className="sticky top-0 h-dvh">{sidebarContent}</div>
      </aside>

      {/* Mobile Drawer */}
      {mobileNavOpen && (
        <div className="no-print fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-[#0D1B2E]/75"
            onClick={() => setMobileNavOpen(false)}
            aria-hidden="true"
          />
          <div className="relative z-10 h-full w-72 max-w-[85vw] border-r border-[#DCE3EC] dark:border-[#283A52]">
            {sidebarContent}
          </div>
        </div>
      )}

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Header Bar (solid matte surface, zero blur) */}
        <header className="no-print sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-[#DCE3EC] bg-[#FFFFFF] px-4 sm:px-6 dark:border-[#283A52] dark:bg-[#152338]">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileNavOpen(true)}
              className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-[#DCE3EC] bg-[#F9F7F7] text-[#0D1B2E] hover:bg-[#E9EEF5] lg:hidden dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#F9F7F7] dark:hover:bg-[#2E415B]"
              aria-label="Open navigation menu"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="min-w-0">
              <h1 className="truncate text-base font-bold tracking-tight text-[#0D1B2E] sm:text-lg dark:text-[#F9F7F7]">
                {currentNav.label}
              </h1>
              <p className="hidden truncate text-xs text-[#5C6F87] sm:block dark:text-[#94A7BE]">
                {currentNav.description}
              </p>
            </div>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            <button
              type="button"
              onClick={onRefresh}
              disabled={refreshing}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-[#DCE3EC] bg-[#FFFFFF] px-3 text-xs font-semibold text-[#0D1B2E] transition-colors hover:bg-[#F1F4F8] disabled:opacity-60 cursor-pointer dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#F9F7F7] dark:hover:bg-[#2E415B]"
              title="Refresh live data from FastAPI"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`}
                aria-hidden="true"
              />
              <span className="hidden sm:inline">Refresh</span>
            </button>

            {/* Notification Bell + Dropdown */}
            <div className="relative" ref={notifRef}>
              <button
                type="button"
                onClick={handleToggleNotifications}
                className="relative inline-flex h-9 w-9 items-center justify-center rounded-lg border border-[#DCE3EC] bg-[#FFFFFF] text-[#0D1B2E] transition-colors hover:bg-[#F1F4F8] cursor-pointer dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#F9F7F7] dark:hover:bg-[#2E415B]"
                aria-label={`Notifications (${notifications.length} alerts)`}
                aria-expanded={notifOpen}
              >
                <Bell className="h-4 w-4" />
                {unreadCount > 0 && (
                  <span className="absolute -right-1 -top-1 inline-flex h-4 min-w-[16px] items-center justify-center rounded-full bg-[#DC2626] px-1 text-[10px] font-bold text-white tabular-nums">
                    {unreadCount > 9 ? "9+" : unreadCount}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 max-w-[calc(100vw-2rem)] rounded-xl border border-[#DCE3EC] bg-[#FFFFFF] shadow-lg sm:w-96 dark:border-[#3A506D] dark:bg-[#152338]">
                  <div className="flex items-center justify-between border-b border-[#DCE3EC] px-4 py-3 dark:border-[#283A52]">
                    <span className="text-xs font-bold uppercase tracking-wide text-[#3D5068] dark:text-[#CBD6E4]">
                      Dispatch &amp; Flag Alerts
                    </span>
                    <button
                      type="button"
                      onClick={() => {
                        setNotifOpen(false);
                        onSelectTab("dispatch");
                      }}
                      className="text-xs font-semibold text-[#3F72AF] hover:underline cursor-pointer dark:text-[#79AEE8]"
                    >
                      Open Dispatch Queue
                    </button>
                  </div>
                  <div className="max-h-80 divide-y divide-[#DCE3EC] overflow-y-auto dark:divide-[#283A52]">
                    {notifications.length === 0 ? (
                      <div className="px-4 py-6 text-center text-xs text-[#5C6F87] dark:text-[#94A7BE]">
                        No flagged vehicle alerts or status updates yet.
                      </div>
                    ) : (
                      notifications.slice(0, 12).map((n) => (
                        <div key={n.id} className="px-4 py-3">
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-xs font-bold text-[#0D1B2E] dark:text-[#F9F7F7]">
                              {n.vehicle_plate}
                            </span>
                            <PriorityBadge priority={n.priority_tier} size="xs" />
                          </div>
                          <p className="mt-1 text-xs leading-relaxed text-[#3D5068] dark:text-[#CBD6E4]">
                            {n.message}
                          </p>
                          <p className="mt-1 text-[11px] text-[#5C6F87] tabular-nums dark:text-[#94A7BE]">
                            {n.event_type} · {formatTimestamp(n.created_at)}
                          </p>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* Light / Dark Toggle */}
            <button
              type="button"
              onClick={toggleTheme}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-[#DCE3EC] bg-[#FFFFFF] px-3 text-xs font-semibold text-[#0D1B2E] transition-colors hover:bg-[#F1F4F8] cursor-pointer dark:border-[#3A506D] dark:bg-[#27374D] dark:text-[#F9F7F7] dark:hover:bg-[#2E415B]"
              aria-label={
                mounted && theme === "dark"
                  ? "Switch to Light Mode"
                  : "Switch to Dark Mode"
              }
            >
              {mounted && theme === "dark" ? (
                <>
                  <Sun className="h-3.5 w-3.5 text-[#FDE047]" aria-hidden="true" />
                  <span className="hidden sm:inline">Light</span>
                </>
              ) : (
                <>
                  <Moon className="h-3.5 w-3.5 text-[#3F72AF]" aria-hidden="true" />
                  <span className="hidden sm:inline">Dark</span>
                </>
              )}
            </button>
          </div>
        </header>

        {/* Main Workspace Content */}
        <main className="mx-auto w-full max-w-[1440px] flex-1 p-4 sm:p-6">
          {children}
        </main>
      </div>
    </div>
  );
}

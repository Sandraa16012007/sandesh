"use client";

import React from "react";
import { useHealthStatus } from "@/hooks/useHealthStatus";

export interface SystemServiceItem {
  name: string;
  status: string;
  color?: string; // hex color for dot
  dotClass?: string;
  pulse?: boolean;
}

export interface SystemStatusProps {
  className?: string;
  title?: string;
}

export const SystemStatus: React.FC<SystemStatusProps> = ({
  className = "",
  title = "SYSTEM STATUS",
}) => {
  const { app, database, redis, isLoading, refetch } = useHealthStatus();

  // Map dynamic health states to display text & dot color
  const getAppMeta = () => {
    switch (app) {
      case "online":
        return { status: "Online", color: "#10B981", dotClass: "bg-[#10B981]" };
      case "loading":
        return { status: "Checking...", color: "#94A3B8", dotClass: "bg-[#94A3B8] animate-pulse" };
      case "error":
      default:
        return { status: "Offline", color: "#EF4444", dotClass: "bg-[#EF4444]" };
    }
  };

  const getDbMeta = () => {
    switch (database) {
      case "connected":
        return { status: "Connected", color: "#14B8A6", dotClass: "bg-[#14B8A6]" };
      case "loading":
        return { status: "Checking...", color: "#94A3B8", dotClass: "bg-[#94A3B8] animate-pulse" };
      case "error":
      default:
        return { status: "Disconnected", color: "#EF4444", dotClass: "bg-[#EF4444]" };
    }
  };

  const getRedisMeta = () => {
    switch (redis) {
      case "healthy":
        return { status: "Healthy", color: "#14B8A6", dotClass: "bg-[#14B8A6]" };
      case "loading":
        return { status: "Checking...", color: "#94A3B8", dotClass: "bg-[#94A3B8] animate-pulse" };
      case "error":
      default:
        return { status: "Degraded", color: "#EF4444", dotClass: "bg-[#EF4444]" };
    }
  };

  const appMeta = getAppMeta();
  const dbMeta = getDbMeta();
  const redisMeta = getRedisMeta();

  const services = [
    { name: "Application", ...appMeta },
    { name: "Database", ...dbMeta },
    { name: "Redis", ...redisMeta },
  ];

  const isAllHealthy = app === "online" && database === "connected" && redis === "healthy";

  return (
    <div
      className={`rounded-xl border border-[#E3E1F1] bg-[#FAF9FD]/80 p-3 shadow-xs transition-all duration-200 hover:border-[#6D4FD3]/30 ${className}`}
    >
      <div className="mb-2.5 flex items-center justify-between">
        <div className="flex items-center gap-1.5">
          <span className="text-[10px] font-semibold tracking-wider text-[#5B607A] uppercase">
            {title}
          </span>
          <span
            className={`h-1.5 w-1.5 rounded-full ${
              isLoading
                ? "bg-slate-400 animate-pulse"
                : isAllHealthy
                ? "bg-[#10B981] animate-pulse"
                : "bg-rose-500 animate-pulse"
            }`}
          />
        </div>

        {/* Retry / refresh action button */}
        <button
          type="button"
          onClick={() => refetch()}
          title="Refresh health status"
          aria-label="Refresh health status"
          className="text-[#5B607A] hover:text-[#6D4FD3] hover:rotate-180 p-0.5 rounded transition-transform duration-300 active:scale-90"
        >
          <svg
            className={`w-3 h-3 ${isLoading ? "animate-spin text-[#6D4FD3]" : ""}`}
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2.5}
              d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"
            />
          </svg>
        </button>
      </div>

      <div className="space-y-1.5">
        {services.map((service) => (
          <div
            key={service.name}
            className="flex items-center justify-between text-xs"
          >
            <span className="text-[#5B607A] font-medium">{service.name}</span>
            <span className="flex items-center gap-1.5 font-medium text-[#0F1222]">
              <span
                className={`h-2 w-2 rounded-full shrink-0 ${service.dotClass || ""}`}
                style={{ backgroundColor: service.color }}
              />
              <span className="text-[11px] font-medium">{service.status}</span>
            </span>
          </div>
        ))}
      </div>
    </div>
  );
};

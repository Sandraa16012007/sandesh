"use client";

import React from "react";
import { Button } from "@/components/ui/button";

export function TableSkeletonRows({
  rows = 5,
  columns = 6,
}: {
  rows?: number;
  columns?: number;
}) {
  return (
    <>
      {Array.from({ length: rows }).map((_, rowIndex) => (
        <tr key={rowIndex} className="border-b border-[#E3E1F1]/50">
          {Array.from({ length: columns }).map((__, colIndex) => (
            <td key={colIndex} className="px-4 sm:px-6 py-4">
              <div
                className={`h-3.5 rounded-md bg-[#F0EEF8] animate-pulse ${
                  colIndex === 0 ? "w-32" : colIndex === columns - 1 ? "w-8" : "w-24"
                }`}
              />
            </td>
          ))}
        </tr>
      ))}
    </>
  );
}

export function ListSkeletonRows({ rows = 4 }: { rows?: number }) {
  return (
    <div className="divide-y divide-[#E3E1F1]/60">
      {Array.from({ length: rows }).map((_, index) => (
        <div
          key={index}
          className="flex items-center justify-between gap-4 px-4 sm:px-6 py-4"
        >
          <div className="flex items-center gap-3 min-w-0 flex-1">
            <div className="h-10 w-10 rounded-full bg-[#F0EEF8] animate-pulse shrink-0" />
            <div className="space-y-2 flex-1">
              <div className="h-3.5 w-40 max-w-full rounded-md bg-[#F0EEF8] animate-pulse" />
              <div className="h-3 w-56 max-w-full rounded-md bg-[#F0EEF8] animate-pulse" />
            </div>
          </div>
          <div className="h-8 w-24 rounded-lg bg-[#F0EEF8] animate-pulse shrink-0" />
        </div>
      ))}
    </div>
  );
}

export interface EmptyStateProps {
  icon: React.FC<{ size?: number | string; className?: string }>;
  title: string;
  description: string;
  action?: React.ReactNode;
}

export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
}: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-14 px-6 text-center">
      <div className="h-14 w-14 rounded-2xl bg-[#F4F0FD] flex items-center justify-center">
        <Icon size={26} className="text-[#6D4FD3]" />
      </div>
      <div className="max-w-sm">
        <p className="text-sm font-semibold text-[#0F1222]">{title}</p>
        <p className="text-xs text-[#5B607A] mt-1">{description}</p>
      </div>
      {action && <div className="pt-1">{action}</div>}
    </div>
  );
}

export function ErrorState({
  title = "Could not load data",
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry: () => void;
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-14 px-6 text-center">
      <div className="h-14 w-14 rounded-2xl bg-rose-50 flex items-center justify-center">
        <svg
          className="h-6 w-6 text-rose-600"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
          aria-hidden="true"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M12 9v4m0 4h.01M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"
          />
        </svg>
      </div>
      <div className="max-w-sm">
        <p className="text-sm font-semibold text-[#0F1222]">{title}</p>
        <p className="text-xs text-[#5B607A] mt-1">{message}</p>
      </div>
      <Button variant="outline" size="sm" onClick={onRetry} className="mt-1">
        Try again
      </Button>
    </div>
  );
}

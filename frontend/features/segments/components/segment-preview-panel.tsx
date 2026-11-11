"use client";

import React from "react";

import type { SegmentPreview } from "@/types/segments";
import { ELIGIBILITY_NOTE } from "../constants";

interface SegmentPreviewPanelProps {
  preview: SegmentPreview | null;
  isLoading: boolean;
}

function statCard(
  title: string,
  value: React.ReactNode,
  subtext: string
) {
  return (
    <div className="rounded-md border border-[#E3E1F1] bg-white p-3">
      <p className="text-[9px] font-semibold uppercase tracking-wider text-[#5B607A]">
        {title}
      </p>
      <div className="mt-1">
        <p className="text-lg font-bold text-[#0F1222]">{value}</p>
      </div>
    </div>
  );
}

export function SegmentPreviewPanel({
  preview,
  isLoading,
}: SegmentPreviewPanelProps) {
  const count = isLoading ? "–" : preview?.count ?? 0;

  return (
    <div className="overflow-hidden rounded-lg border border-[#E3E1F1] bg-white shadow-xs sticky top-6">
      <div className="border-b border-[#E3E1F1]/70 p-5">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-[#5B607A]">
          Live preview
        </h2>
        <p className="mt-1 text-[11px] text-[#5B607A]">
          Recalculates as you adjust filters (400 ms debounce).
        </p>
      </div>
      <div className="p-4">
        {isLoading ? (
          <div className="space-y-3">
            <div className="h-3 w-32 rounded-md bg-[#F0EEF8] animate-pulse" />
            <div className="h-3 w-24 rounded-md bg-[#F0EEF8] animate-pulse" />
            <div className="h-3 w-24 rounded-md bg-[#F0EEF8] animate-pulse" />
          </div>
        ) : (
          <>
            <div className="mb-5">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-[#5B607A]">
                Matching recipients
              </p>
              <p className="mt-1 text-2xl font-bold text-[#0F1222]">{count}</p>
            </div>

            <div className="grid gap-2 sm:grid-cols-3">
              {statCard(
                "Email",
                preview?.reach_by_channel.email ?? 0,
                "consent to email"
              )}
              {statCard(
                "SMS",
                preview?.reach_by_channel.sms ?? 0,
                "consent to SMS"
              )}
              {statCard(
                "WhatsApp",
                preview?.reach_by_channel.whatsapp ?? 0,
                "consent to WhatsApp"
              )}
            </div>

            {preview?.by_language.length && (
              <section className="mt-6">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[#5B607A] mb-2">
                  By language
                </h3>
                <div className="space-y-1.5">
                  {preview.by_language.map((item) => (
                    <div
                      key={item.code}
                      className="flex justify-between items-center px-3 py-2 rounded-lg border border-[#E3E1F1] bg-[#FAF9FD] text-sm"
                    >
                      <span className="text-[#0F1222]">{item.name}</span>
                      <span className="font-semibold text-[#6D4FD3]">{item.count}</span>
                    </div>
                  ))}
                </div>
              </section>
            )}

            {preview?.by_state.length && (
              <section className="mt-6">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[#5B607A] mb-2">
                  By state
                </h3>
                <div className="space-y-1.5">
                  {preview.by_state.map((item) => (
                    <div
                      key={item.id}
                      className="flex justify-between items-center px-3 py-2 rounded-lg border border-[#E3E1F1] bg-[#FAF9FD] text-sm"
                    >
                      <span className="text-[#0F1222]">{item.name}</span>
                      <span className="font-semibold text-[#6D4FD3]">{item.count}</span>
                    </div>
                  ))}
                </div>
              </section>
            )}
          </>
        )}
      </div>
      <div className="border-t border-[#E3E1F1]/70 bg-[#FAF9FD]/50 p-3">
        <p className="text-[10px] text-[#5B607A]">{ELIGIBILITY_NOTE}</p>
      </div>
    </div>
  );
}

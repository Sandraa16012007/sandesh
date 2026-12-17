"use client";

import type { AudienceGrowthData } from "@/types/dashboard";

const monthLabel = new Intl.DateTimeFormat("en", { month: "short", timeZone: "UTC" });
const bounds = { left: 30, right: 530, top: 20, bottom: 130 };

export function AudienceGrowthChart({ growth }: { growth: AudienceGrowthData[] }) {
  const maximum = Math.max(1, ...growth.map(({ count }) => count));
  const points = growth.map(({ month, count }, index) => ({
    month,
    count,
    x: bounds.left + index * (bounds.right - bounds.left) / Math.max(growth.length - 1, 1),
    y: bounds.bottom - count * (bounds.bottom - bounds.top) / maximum,
  }));
  const line = points.map(({ x, y }) => `${x},${y}`).join(" ");

  return (
    <section aria-labelledby="audience-growth-title" className="rounded-2xl border border-[#E3E1F1] bg-white p-6 shadow-xs">
      <h3 id="audience-growth-title" className="text-base font-semibold text-[#0F1222]">Audience Growth</h3>
      <p className="mt-1 text-xs text-[#5B607A]">Current audience records by creation month, cumulative over six months</p>
      <svg aria-hidden="true" viewBox="0 0 560 150" className="mt-4 w-full">
        <line x1={bounds.left} x2={bounds.right} y1={bounds.bottom} y2={bounds.bottom} stroke="#E3E1F1" />
        <polyline points={line} fill="none" stroke="#8F72E8" strokeWidth="3" strokeLinejoin="round" />
        {points.map(({ month, x, y }) => <circle key={month} cx={x} cy={y} r="4" fill="#6D4FD3" />)}
      </svg>
      <dl className="grid grid-cols-3 gap-2 text-center text-xs sm:grid-cols-6">
        {points.map(({ month, count }) => <div key={month}>
          <dt className="text-[#5B607A]">{monthLabel.format(new Date(`${month}-01T00:00:00Z`))}</dt>
          <dd className="font-semibold text-[#0F1222]">{count.toLocaleString()}</dd>
        </div>)}
      </dl>
    </section>
  );
}

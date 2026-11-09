"use client";

import React from "react";
import { mockAudienceStates } from "@/lib/mock-data";

export interface AudienceStateChartProps {
  className?: string;
}

const stateBarColors = [
  "#6D4FD3", // deep purple
  "#8F72E8", // medium purple
  "#A78BFA", // lavender/soft purple
  "#70D8FB", // sky blue
  "#2DD4BF", // teal/cyan
];

export const AudienceStateChart: React.FC<AudienceStateChartProps> = ({
  className = "",
}) => {
  return (
    <div
      className={`bg-white border border-[#E3E1F1] rounded-2xl p-6 shadow-xs flex flex-col justify-between ${className}`}
    >
      {/* Header */}
      <div className="pb-4">
        <div className="flex items-center justify-between">
          <h3 className="text-base font-semibold text-[#0F1222] tracking-tight">
            Audience Distribution by State
          </h3>
          <span className="inline-flex items-center font-medium text-teal-700 bg-teal-50 border border-teal-200/80 px-2.5 py-0.5 rounded-full text-xs">
            Top 5 Regions
          </span>
        </div>
        <p className="text-xs text-[#5B607A] mt-1">
          Regional demographic volume across active mission states
        </p>
      </div>

      {/* Progress Bars List */}
      <div className="space-y-4 my-auto pt-2">
        {mockAudienceStates.map((item, idx) => {
          const color = stateBarColors[idx % stateBarColors.length];
          return (
            <div key={item.state} className="group">
              <div className="flex items-center justify-between text-xs mb-1.5">
                <span className="font-medium text-[#0F1222] group-hover:text-[#6D4FD3] transition-colors">
                  {item.state}
                </span>
                <div className="flex items-center gap-1.5">
                  <span className="font-semibold text-[#0F1222]">
                    {item.displayCount}
                  </span>
                  <span className="text-[#5B607A] text-[11px]">
                    ({item.percentage}%)
                  </span>
                </div>
              </div>

              {/* Progress Bar Track */}
              <div className="h-2 w-full bg-[#F4F3FB] rounded-full overflow-hidden">
                <div
                  className="h-full rounded-full transition-all duration-300 ease-out group-hover:brightness-110"
                  style={{
                    width: `${item.percentage}%`,
                    backgroundColor: color,
                  }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

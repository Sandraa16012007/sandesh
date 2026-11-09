"use client";

import React, { useState } from "react";
import { mockAudienceLanguages } from "@/lib/mock-data";
import { MoreVerticalIcon } from "@/components/icons";

export interface AudienceLanguageChartProps {
  className?: string;
}

export const AudienceLanguageChart: React.FC<AudienceLanguageChartProps> = ({
  className = "",
}) => {
  const [hoveredLang, setHoveredLang] = useState<string | null>(null);

  const radius = 60;
  const circumference = 2 * Math.PI * radius; // ~376.99

  const slices = mockAudienceLanguages.reduce<
    Array<
      (typeof mockAudienceLanguages)[0] & {
        strokeDasharray: string;
        strokeDashoffset: number;
      }
    >
  >((acc, item) => {
    const accumulated = acc.reduce((sum, s) => sum + s.percentage, 0);
    const strokeDasharray = `${(item.percentage / 100) * circumference} ${circumference}`;
    const strokeDashoffset = -((accumulated / 100) * circumference);
    return [...acc, { ...item, strokeDasharray, strokeDashoffset }];
  }, []);

  return (
    <div
      className={`bg-white border border-[#E3E1F1] rounded-2xl p-6 shadow-xs flex flex-col justify-between ${className}`}
    >
      {/* Header */}
      <div className="flex items-center justify-between pb-4">
        <div>
          <h3 className="text-base font-semibold text-[#0F1222] tracking-tight">
            Audience by Language
          </h3>
          <p className="text-xs text-[#5B607A] mt-1">
            Linguistic segmentation for pan-India localized delivery
          </p>
        </div>
        <button
          type="button"
          aria-label="Options"
          className="text-[#5B607A] hover:text-[#0F1222] p-1.5 rounded-lg hover:bg-[#F4F3FB] transition-colors"
        >
          <MoreVerticalIcon size={18} />
        </button>
      </div>

      {/* Main Content: Donut + Legend */}
      <div className="flex flex-col sm:flex-row items-center justify-between gap-6 my-auto pt-2">
        {/* SVG Donut */}
        <div className="relative flex items-center justify-center shrink-0">
          <svg
            width="170"
            height="170"
            viewBox="0 0 160 160"
            className="transform -rotate-90 select-none overflow-visible"
          >
            {/* Background track circle */}
            <circle
              cx="80"
              cy="80"
              r={radius}
              fill="transparent"
              stroke="#F4F3FB"
              strokeWidth="20"
            />

            {/* Slices */}
            {slices.map((slice) => {
              const isHovered = hoveredLang === slice.language;
              return (
                <circle
                  key={slice.language}
                  cx="80"
                  cy="80"
                  r={radius}
                  fill="transparent"
                  stroke={slice.color}
                  strokeWidth={isHovered ? 24 : 20}
                  strokeDasharray={slice.strokeDasharray}
                  strokeDashoffset={slice.strokeDashoffset}
                  className="transition-all duration-200 cursor-pointer"
                  onMouseEnter={() => setHoveredLang(slice.language)}
                  onMouseLeave={() => setHoveredLang(null)}
                />
              );
            })}
          </svg>

          {/* Center text in donut */}
          <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none text-center">
            <span className="text-3xl font-extrabold tracking-tight text-[#0F1222]">
              {mockAudienceLanguages.length}
            </span>
            <span className="text-[10px] font-bold tracking-widest text-[#5B607A] uppercase mt-0.5">
              Languages
            </span>
          </div>
        </div>

        {/* Legend */}
        <div className="w-full sm:w-auto flex-1 max-w-xs space-y-2.5">
          {mockAudienceLanguages.map((lang) => {
            const isHovered = hoveredLang === lang.language;
            return (
              <div
                key={lang.language}
                onMouseEnter={() => setHoveredLang(lang.language)}
                onMouseLeave={() => setHoveredLang(null)}
                className={`flex items-center justify-between text-xs px-2.5 py-1 rounded-lg transition-colors cursor-pointer ${
                  isHovered ? "bg-[#F5F3FF]" : "hover:bg-[#FAF9FD]"
                }`}
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  <span
                    className="h-2.5 w-2.5 rounded-full shrink-0"
                    style={{ backgroundColor: lang.color }}
                  />
                  <span className="text-[#0F1222] font-medium truncate">
                    {lang.language}
                    {lang.nativeName && (
                      <span className="text-[#5B607A] font-normal ml-1">
                        ({lang.nativeName})
                      </span>
                    )}
                  </span>
                </div>
                <span className="text-[#0F1222] font-semibold ml-2 shrink-0">
                  {lang.percentage}%
                </span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};

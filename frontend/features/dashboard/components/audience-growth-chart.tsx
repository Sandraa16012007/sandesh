"use client";

import React, { useState } from "react";
import { ChevronDownIcon } from "@/components/icons";

export interface AudienceGrowthChartProps {
  className?: string;
}

export const AudienceGrowthChart: React.FC<AudienceGrowthChartProps> = ({
  className = "",
}) => {
  const [selectedRange] = useState("Last 6 months");
  const [activePoint, setActivePoint] = useState<number | null>(5); // default pinned on Jun (index 5)

  const dataPoints = [
    { month: "Jan", count: 2000, label: "2,000", x: 48, y: 158 },
    { month: "Feb", count: 4800, label: "4,800", x: 144, y: 127 },
    { month: "Mar", count: 6200, label: "6,200", x: 241, y: 111 },
    { month: "Apr", count: 8500, label: "8,500", x: 337, y: 86 },
    { month: "May", count: 11000, label: "11,000", x: 434, y: 58 },
    { month: "Jun", count: 12450, label: "12,450", x: 525, y: 42 },
  ];

  const currentHovered = activePoint !== null ? dataPoints[activePoint] : dataPoints[5];

  return (
    <div
      className={`bg-white border border-[#E3E1F1] rounded-2xl p-6 shadow-xs flex flex-col justify-between ${className}`}
    >
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4">
        <div>
          <div className="flex items-center gap-2.5">
            <h3 className="text-base font-semibold text-[#0F1222] tracking-tight">
              Audience Growth
            </h3>
            <span className="inline-flex items-center font-semibold text-[#6D4FD3] bg-[#F5F3FF] border border-[#E9E2FB] px-2 py-0.5 rounded-full text-xs">
              +100.8% YTD
            </span>
          </div>
          <p className="text-xs text-[#5B607A] mt-1">
            Cumulative verified citizens across state public health registries
          </p>
        </div>

        {/* Filter select */}
        <div className="relative shrink-0">
          <button
            type="button"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#E3E1F1] bg-white text-xs font-medium text-[#0F1222] hover:bg-[#F4F3FB] transition-all duration-150 active:scale-95"
          >
            <span>{selectedRange}</span>
            <ChevronDownIcon size={14} className="text-[#5B607A]" />
          </button>
        </div>
      </div>

      {/* SVG Chart area */}
      <div className="w-full relative mt-2">
        <svg
          viewBox="0 0 560 220"
          className="w-full h-auto overflow-visible select-none"
        >
          <defs>
            <linearGradient id="growthGradient" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#8F72E8" stopOpacity="0.35" />
              <stop offset="70%" stopColor="#8F72E8" stopOpacity="0.08" />
              <stop offset="100%" stopColor="#8F72E8" stopOpacity="0.0" />
            </linearGradient>
            <filter id="shadowFilter" x="-20%" y="-20%" width="140%" height="140%">
              <feDropShadow dx="0" dy="2" stdDeviation="3" floodOpacity="0.15" />
            </filter>
          </defs>

          {/* Grid lines and Y-axis labels */}
          <g className="text-slate-300">
            {/* 14k */}
            <line
              x1="48"
              y1="25"
              x2="535"
              y2="25"
              stroke="#E3E1F1"
              strokeDasharray="4 4"
            />
            <text
              x="38"
              y="28"
              textAnchor="end"
              fill="#5B607A"
              fontSize="11"
              fontWeight="500"
            >
              14k
            </text>

            {/* 10k */}
            <line
              x1="48"
              y1="69"
              x2="535"
              y2="69"
              stroke="#E3E1F1"
              strokeDasharray="4 4"
            />
            <text
              x="38"
              y="72"
              textAnchor="end"
              fill="#5B607A"
              fontSize="11"
              fontWeight="500"
            >
              10k
            </text>

            {/* 5k */}
            <line
              x1="48"
              y1="125"
              x2="535"
              y2="125"
              stroke="#E3E1F1"
              strokeDasharray="4 4"
            />
            <text
              x="38"
              y="128"
              textAnchor="end"
              fill="#5B607A"
              fontSize="11"
              fontWeight="500"
            >
              5k
            </text>

            {/* 0k */}
            <line
              x1="48"
              y1="180"
              x2="535"
              y2="180"
              stroke="#E3E1F1"
              strokeDasharray="4 4"
            />
            <text
              x="38"
              y="183"
              textAnchor="end"
              fill="#5B607A"
              fontSize="11"
              fontWeight="500"
            >
              0k
            </text>
          </g>

          {/* Gradient area under curve */}
          <path
            d="M 48 180 L 48 158 C 90 148, 110 135, 144 127 C 180 120, 205 116, 241 111 C 280 106, 305 94, 337 86 C 375 76, 400 66, 434 58 C 470 50, 498 44, 525 42 L 525 180 Z"
            fill="url(#growthGradient)"
          />

          {/* Smooth bezier curve line */}
          <path
            d="M 48 158 C 90 148, 110 135, 144 127 C 180 120, 205 116, 241 111 C 280 106, 305 94, 337 86 C 375 76, 400 66, 434 58 C 470 50, 498 44, 525 42"
            fill="none"
            stroke="#8F72E8"
            strokeWidth="3.2"
            strokeLinecap="round"
          />

          {/* Interactive invisible hover triggers & markers */}
          {dataPoints.map((dp, i) => (
            <g
              key={dp.month}
              className="cursor-pointer"
              onMouseEnter={() => setActivePoint(i)}
            >
              {/* Invisible touch/hover target */}
              <circle cx={dp.x} cy={dp.y} r="18" fill="transparent" />

              {/* Dot if active or pinned Jun */}
              {(activePoint === i || (activePoint === null && i === 5)) && (
                <>
                  <circle
                    cx={dp.x}
                    cy={dp.y}
                    r="8"
                    fill="#8F72E8"
                    opacity="0.3"
                  />
                  <circle
                    cx={dp.x}
                    cy={dp.y}
                    r="4.5"
                    fill="#6D4FD3"
                    stroke="#ffffff"
                    strokeWidth="2.5"
                  />
                </>
              )}
            </g>
          ))}

          {/* Tooltip Pill */}
          {currentHovered && (
            <g
              transform={`translate(${
                currentHovered.x > 480
                  ? currentHovered.x - 64
                  : currentHovered.x - 30
              }, ${Math.max(10, currentHovered.y - 32)})`}
              className="pointer-events-none transition-all duration-150"
            >
              <rect
                width="60"
                height="24"
                rx="12"
                fill="#0F1222"
                filter="url(#shadowFilter)"
              />
              <text
                x="30"
                y="16"
                fill="#ffffff"
                fontSize="11"
                fontWeight="600"
                textAnchor="middle"
              >
                {currentHovered.label}
              </text>
            </g>
          )}

          {/* X-axis labels */}
          <g>
            {dataPoints.map((dp) => (
              <text
                key={dp.month}
                x={dp.x}
                y="204"
                textAnchor="middle"
                fill="#5B607A"
                fontSize="11"
                fontWeight="500"
              >
                {dp.month}
              </text>
            ))}
          </g>
        </svg>
      </div>
    </div>
  );
};

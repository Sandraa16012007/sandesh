import React from "react";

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
  services?: SystemServiceItem[];
}

const defaultServices: SystemServiceItem[] = [
  {
    name: "Application",
    status: "Online",
    color: "#10B981", // Emerald green
    dotClass: "bg-[#10B981]",
    pulse: true,
  },
  {
    name: "Database",
    status: "Connected",
    color: "#14B8A6", // Teal
    dotClass: "bg-[#14B8A6]",
  },
  {
    name: "Redis",
    status: "Healthy",
    color: "#14B8A6", // Teal
    dotClass: "bg-[#14B8A6]",
  },
];

export const SystemStatus: React.FC<SystemStatusProps> = ({
  className = "",
  title = "SYSTEM STATUS",
  services = defaultServices,
}) => {
  return (
    <div
      className={`rounded-xl border border-[#E3E1F1] bg-[#FAF9FD]/80 p-3 shadow-xs ${className}`}
    >
      <div className="mb-2.5 flex items-center justify-between">
        <span className="text-[10px] font-semibold tracking-wider text-[#5B607A] uppercase">
          {title}
        </span>
        <span className="h-1.5 w-1.5 rounded-full bg-[#10B981] animate-pulse" />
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
                className={`h-2 w-2 rounded-full shrink-0 ${
                  service.dotClass || ""
                }`}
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

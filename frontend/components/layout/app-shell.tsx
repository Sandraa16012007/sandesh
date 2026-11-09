"use client";

import React, { useState } from "react";
import { Sidebar } from "@/components/navigation/sidebar";
import { Topbar } from "@/components/navigation/topbar";

export interface AppShellProps {
  children: React.ReactNode;
  title?: string;
  breadcrumb?: string;
  className?: string;
  mainClassName?: string;
}

export const AppShell: React.FC<AppShellProps> = ({
  children,
  title,
  breadcrumb,
  className = "",
  mainClassName = "",
}) => {
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);

  return (
    <div className={`flex min-h-screen w-full bg-[#F4F3FB] text-[#0F1222] ${className}`}>
      {/* Sidebar for Desktop & Mobile drawer */}
      <Sidebar
        isOpen={isMobileSidebarOpen}
        onClose={() => setIsMobileSidebarOpen(false)}
      />

      {/* Main content wrapper */}
      <div className="flex-1 flex flex-col min-w-0 min-h-screen">
        {/* Topbar with mobile toggle */}
        <Topbar
          onToggleMobileSidebar={() => setIsMobileSidebarOpen(true)}
          title={title}
          breadcrumb={breadcrumb}
        />

        {/* Dynamic page content */}
        <main className={`flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto ${mainClassName}`}>
          {children}
        </main>
      </div>
    </div>
  );
};

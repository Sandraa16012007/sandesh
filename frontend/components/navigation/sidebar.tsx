"use client";

import React from "react";
import Link from "next/link";
import Image from "next/image";
import { usePathname, useRouter } from "next/navigation";
import {
  DashboardIcon,
  UsersIcon,
  AudienceIcon,
  SegmentsIcon,
  CampaignsIcon,
  TemplatesIcon,
  AuditLogsIcon,
  SettingsIcon,
  CloseIcon,
} from "@/components/icons";
import { SystemStatus } from "@/features/dashboard/components/system-status";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { clearAuth } from "@/features/auth/authSlice";
import { logoutApi } from "@/api/auth";

export interface NavItem {
  label: string;
  href: string;
  icon: React.FC<{ size?: number | string; className?: string }>;
  badge?: string;
}

export const NAV_ITEMS: NavItem[] = [
  { label: "Dashboard", href: "/dashboard", icon: DashboardIcon },
  { label: "Users", href: "/users", icon: UsersIcon },
  { label: "Audience", href: "/audience", icon: AudienceIcon },
  { label: "Segments", href: "/segments", icon: SegmentsIcon },
  { label: "Campaigns", href: "/campaigns", icon: CampaignsIcon },
  { label: "Templates", href: "/templates", icon: TemplatesIcon },
  { label: "Audit Logs", href: "/audit-logs", icon: AuditLogsIcon },
];

export interface SidebarProps {
  isOpen?: boolean;
  onClose?: () => void;
  className?: string;
}

export const Sidebar: React.FC<SidebarProps> = ({
  isOpen = false,
  onClose,
  className = "",
}) => {
  const pathname = usePathname();
  const router = useRouter();
  const dispatch = useAppDispatch();
  const user = useAppSelector((state) => state.auth.user);

  const handleLogout = async () => {
    try {
      await logoutApi();
    } catch {
      // Ignore network errors on logout
    } finally {
      dispatch(clearAuth());
      router.push("/login");
    }
  };

  const displayName = user?.full_name || "Dr. Rajesh Sharma";
  const displayEmail = user?.email || "rajesh.sharma@sandesh.gov.in";
  const initials = displayName
    .split(" ")
    .map((n) => n[0])
    .slice(0, 2)
    .join("")
    .toUpperCase() || "RS";

  const isItemActive = (href: string) => {
    if (href === "/dashboard") {
      return pathname === "/" || pathname === "/dashboard" || pathname.startsWith("/dashboard/");
    }
    return pathname === href || pathname.startsWith(`${href}/`);
  };

  const navContent = (
    <div className="flex flex-col h-full justify-between overflow-y-auto">
      <div>
        {/* Brand Header */}
        <div className="flex items-center justify-between px-6 py-5 border-b border-[#E3E1F1]/70">
          <Link href="/dashboard" className="flex items-center gap-3 group">
            <div className="relative h-8 w-8 rounded-lg overflow-hidden shrink-0 flex items-center justify-center bg-white shadow-xs">
              <Image
                src="/logo.png"
                alt="SANDESH Logo"
                width={32}
                height={32}
                priority
                className="object-contain"
              />
            </div>
            <div className="flex flex-col">
              <span className="font-extrabold text-lg tracking-tight text-[#2B366D] group-hover:text-[#6D4FD3] transition-colors leading-none">
                SANDESH
              </span>
            </div>
          </Link>

          {/* Close button for mobile drawer */}
          {onClose && (
            <button
              type="button"
              onClick={onClose}
              aria-label="Close menu"
              className="md:hidden p-1.5 rounded-lg text-[#5B607A] hover:text-[#0F1222] hover:bg-[#F4F3FB] transition-colors"
            >
              <CloseIcon size={20} />
            </button>
          )}
        </div>

        {/* Navigation Items */}
        <nav className="px-3 py-4 space-y-1">
          {NAV_ITEMS.map((item) => {
            const active = isItemActive(item.href);
            const Icon = item.icon;

            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={onClose}
                className={`group flex items-center justify-between px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 ${
                  active
                    ? "bg-[#F4F0FD] text-[#6D4FD3] font-semibold shadow-xs border-l-2 border-[#6D4FD3] pl-[calc(theme(spacing[3.5])-2px)]"
                    : "text-[#5B607A] hover:text-[#0F1222] hover:bg-[#F4F3FB] hover:translate-x-0.5"
                }`}
              >
                <div className="flex items-center gap-3">
                  <Icon
                    size={19}
                    className={`transition-colors shrink-0 ${
                      active
                        ? "text-[#6D4FD3]"
                        : "text-[#5B607A] group-hover:text-[#0F1222]"
                    }`}
                  />
                  <span>{item.label}</span>
                </div>
                {item.badge && (
                  <span className="px-1.5 py-0.5 text-[10px] font-semibold rounded-full bg-[#E9E2FB] text-[#6D4FD3]">
                    {item.badge}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>
      </div>

      {/* Bottom Section */}
      <div className="p-4 space-y-3.5 border-t border-[#E3E1F1]/70 bg-gradient-to-b from-transparent to-[#FAF9FD]/50">
        {/* System Status component */}
        <SystemStatus />

        {/* Settings Link */}
        <Link
          href="/settings"
          onClick={onClose}
          className={`flex items-center gap-3 px-3 py-2 rounded-xl text-sm font-medium transition-all duration-150 ${
            isItemActive("/settings")
              ? "bg-[#F4F0FD] text-[#6D4FD3] font-semibold"
              : "text-[#5B607A] hover:text-[#0F1222] hover:bg-[#F4F3FB]"
          }`}
        >
          <SettingsIcon
            size={18}
            className={
              isItemActive("/settings") ? "text-[#6D4FD3]" : "text-[#5B607A]"
            }
          />
          <span>Settings</span>
        </Link>

        {/* Current User Card with Logout */}
        <div className="flex items-center justify-between gap-2 pt-2.5 border-t border-[#E3E1F1]">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="h-9 w-9 rounded-full bg-[#F4F0FD] text-[#6D4FD3] border border-[#E9E2FB] font-bold text-xs flex items-center justify-center shrink-0 shadow-xs">
              {initials}
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-xs font-semibold text-[#0F1222] truncate">
                {displayName}
              </p>
              <p className="text-[11px] text-[#5B607A] truncate">
                {displayEmail}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            title="Sign out of SANDESH"
            className="p-1.5 rounded-lg text-[#5B607A] hover:text-rose-600 hover:bg-rose-50 transition-colors shrink-0 cursor-pointer"
            aria-label="Sign out"
          >
            <svg
              className="w-4 h-4"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1"
              />
            </svg>
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop Sidebar (Fixed / Sticky) */}
      <aside
        className={`hidden md:flex flex-col w-64 h-screen sticky top-0 shrink-0 bg-white border-r border-[#E3E1F1] z-20 ${className}`}
      >
        {navContent}
      </aside>

      {/* Mobile Drawer (Responsive backdrop + sliding sidebar) */}
      {isOpen && (
        <div className="fixed inset-0 z-50 md:hidden flex">
          {/* Backdrop */}
          <div
            className="fixed inset-0 bg-black/40 backdrop-blur-xs transition-opacity"
            onClick={onClose}
            aria-hidden="true"
          />

          {/* Drawer content */}
          <div className="relative flex flex-col w-72 max-w-[85vw] h-full bg-white shadow-2xl z-10 animate-in slide-in-from-left duration-200">
            {navContent}
          </div>
        </div>
      )}
    </>
  );
};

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
  SparklesIcon,
  TemplatesIcon,
  AuditLogsIcon,
  SettingsIcon,
  CloseIcon,
  AnalyticsIcon,
  IntegrationsIcon,
  ProfileIcon,
} from "@/components/icons";
import { SystemStatus } from "@/features/dashboard/components/system-status";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { clearAuth } from "@/features/auth/authSlice";
import { logoutApi } from "@/api/auth";
import { usePermission, useIsReadOnly } from "@/hooks";
import { studioText } from "@/il8n/en/ai-studio";

// ---------------------------------------------------------------------------
// Sub-components (declared at module scope to satisfy react-hooks/static-components)
// ---------------------------------------------------------------------------

interface NavLinkItemProps {
  href: string;
  icon: React.FC<{ size?: number | string; className?: string }>;
  label: string;
  active: boolean;
  readOnly?: boolean;
  onClick?: () => void;
}

function NavLinkItem({
  href,
  icon: Icon,
  label,
  active,
  readOnly = false,
  onClick,
}: NavLinkItemProps) {
  return (
    <Link
      href={href}
      onClick={onClick}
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
        <span>{label}</span>
      </div>
      {readOnly && (
        <span className="px-1.5 py-0.5 text-[10px] font-semibold rounded-full bg-amber-50 text-amber-600 border border-amber-200 shrink-0">
          Read-only
        </span>
      )}
    </Link>
  );
}

interface DisabledNavItemProps {
  icon: React.FC<{ size?: number | string; className?: string }>;
  label: string;
}

function DisabledNavItem({ icon: Icon, label }: DisabledNavItemProps) {
  return (
    <div className="group flex items-center justify-between px-3.5 py-2.5 rounded-xl text-sm font-medium text-[#9EA2B8] cursor-not-allowed opacity-60 select-none">
      <div className="flex items-center gap-3">
        <Icon size={19} className="text-[#9EA2B8] shrink-0" />
        <span>{label}</span>
      </div>
      <span className="px-1.5 py-0.5 text-[10px] font-semibold rounded-full bg-[#EBE8F7] text-[#9EA2B8] shrink-0">
        Soon
      </span>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Role label map
// ---------------------------------------------------------------------------

const ROLE_LABELS: Record<string, string> = {
  ADMIN: "Admin",
  CAMPAIGN_MANAGER: "Campaign Mgr",
  COMMUNICATION_TEAM: "Comm. Team",
};

// ---------------------------------------------------------------------------
// Sidebar
// ---------------------------------------------------------------------------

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

  // Per-route permissions (PRD 6.5)
  const canDashboard = usePermission("dashboard.view");
  const canAudience = usePermission("audience.view");
  const canSegments = usePermission("segments.view");
  const canCampaigns = usePermission("campaigns.view");
  const canTemplates = usePermission("templates.view");
  const canUsers = usePermission("users.manage");
  const canSettings = usePermission("org.manage");
  const canAudit = usePermission("audit.view");

  // Read-only badges for Communication Team
  const audienceReadOnly = useIsReadOnly("audience");
  const segmentsReadOnly = useIsReadOnly("segments");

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

  const displayName = user?.full_name || "User";
  const displayEmail = user?.email || "";
  const initials =
    displayName
      .split(" ")
      .map((n) => n[0])
      .slice(0, 2)
      .join("")
      .toUpperCase() || "?";

  const isActive = (href: string) => {
    if (href === "/dashboard") {
      return (
        pathname === "/" ||
        pathname === "/dashboard" ||
        pathname.startsWith("/dashboard/")
      );
    }
    return pathname === href || pathname.startsWith(`${href}/`);
  };

  const hasAdminSection = canUsers || canSettings || canAudit;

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
          {/* Main nav — shown per permissions */}
          {canDashboard && (
            <NavLinkItem
              href="/dashboard"
              icon={DashboardIcon}
              label="Dashboard"
              active={isActive("/dashboard")}
              onClick={onClose}
            />
          )}
          {canAudience && (
            <NavLinkItem
              href="/audience"
              icon={AudienceIcon}
              label="Audience"
              active={isActive("/audience")}
              readOnly={audienceReadOnly}
              onClick={onClose}
            />
          )}
          {canSegments && (
            <NavLinkItem
              href="/segments"
              icon={SegmentsIcon}
              label="Segments"
              active={isActive("/segments")}
              readOnly={segmentsReadOnly}
              onClick={onClose}
            />
          )}
          {canCampaigns && (
            <>
              <NavLinkItem
                href="/campaigns"
                icon={CampaignsIcon}
                label="Campaigns"
                active={isActive("/campaigns")}
                onClick={onClose}
              />
              <NavLinkItem
                href="/ai-studio"
                icon={SparklesIcon}
                label={studioText.title}
                active={isActive("/ai-studio")}
                onClick={onClose}
              />
            </>
          )}
          {canTemplates && (
            <NavLinkItem
              href="/templates"
              icon={TemplatesIcon}
              label="Templates"
              active={isActive("/templates")}
              onClick={onClose}
            />
          )}

          {canCampaigns && <NavLinkItem href="/integrations" icon={IntegrationsIcon} label="Integrations"
            active={isActive("/integrations")} onClick={onClose} />}
          <DisabledNavItem icon={AnalyticsIcon} label="Analytics" />

          {/* Administration section — only if user has at least one admin permission */}
          {hasAdminSection && (
            <div className="pt-2 pb-1">
              <div className="px-3.5 pb-1">
                <span className="text-[10px] font-semibold uppercase tracking-widest text-[#9EA2B8]">
                  Administration
                </span>
              </div>
            </div>
          )}

          {canUsers && (
            <NavLinkItem
              href="/users"
              icon={UsersIcon}
              label="Users"
              active={isActive("/users")}
              onClick={onClose}
            />
          )}
          {canSettings && (
            <NavLinkItem
              href="/settings"
              icon={SettingsIcon}
              label="Settings"
              active={isActive("/settings")}
              onClick={onClose}
            />
          )}
          {canAudit && (
            <NavLinkItem
              href="/audit-logs"
              icon={AuditLogsIcon}
              label="Audit Log"
              active={isActive("/audit-logs")}
              onClick={onClose}
            />
          )}
        </nav>
      </div>

      {/* Bottom Section */}
      <div className="p-4 space-y-3.5 border-t border-[#E3E1F1]/70 bg-gradient-to-b from-transparent to-[#FAF9FD]/50">
        {/* System Status component */}
        <SystemStatus />

        {/* Profile Link — always visible for authenticated users */}
        <Link
          href="/profile"
          onClick={onClose}
          className={`flex items-center gap-3 px-3 py-2 rounded-xl text-sm font-medium transition-all duration-150 ${
            isActive("/profile")
              ? "bg-[#F4F0FD] text-[#6D4FD3] font-semibold"
              : "text-[#5B607A] hover:text-[#0F1222] hover:bg-[#F4F3FB]"
          }`}
        >
          <ProfileIcon
            size={18}
            className={
              isActive("/profile") ? "text-[#6D4FD3]" : "text-[#5B607A]"
            }
          />
          <span>Profile</span>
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
              <div className="flex items-center gap-1.5 mt-0.5">
                {user?.role && (
                  <span className="inline-flex items-center px-1.5 py-0.5 text-[9px] font-semibold rounded-full bg-[#EBE8F7] text-[#6D4FD3] shrink-0">
                    {ROLE_LABELS[user.role] ?? user.role}
                  </span>
                )}
                <p className="text-[11px] text-[#5B607A] truncate">
                  {displayEmail}
                </p>
              </div>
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

"use client";

import React, { useState, useRef, useEffect } from "react";
import {
  SearchIcon,
  BellIcon,
  ChevronDownIcon,
  MenuIcon,
  CheckIcon,
} from "@/components/icons";
import { useAppSelector } from "@/lib/store";

export interface TopbarProps {
  onToggleMobileSidebar?: () => void;
  title?: string;
  breadcrumb?: string;
  className?: string;
}

interface LanguageOption {
  code: string;
  name: string;
  native: string;
}

const LANGUAGES: LanguageOption[] = [
  { code: "EN", name: "English", native: "English" },
  { code: "HI", name: "Hindi", native: "हिन्दी" },
  { code: "BN", name: "Bengali", native: "বাংলা" },
  { code: "TE", name: "Telugu", native: "తెలుగు" },
  { code: "MR", name: "Marathi", native: "मराठी" },
  { code: "TA", name: "Tamil", native: "தமிழ்" },
  { code: "UR", name: "Urdu", native: "اردو" },
  { code: "GU", name: "Gujarati", native: "ગુજરાતી" },
  { code: "KN", name: "Kannada", native: "ಕನ್ನಡ" },
  { code: "ML", name: "Malayalam", native: "മലയാളം" },
  { code: "OR", name: "Odia", native: "ଓଡ଼ିଆ" },
  { code: "PA", name: "Punjabi", native: "ਪੰਜਾਬੀ" },
  { code: "AS", name: "Assamese", native: "অসমীয়া" },
];

export const Topbar: React.FC<TopbarProps> = ({
  onToggleMobileSidebar,
  title = "Dashboard",
  breadcrumb = "Workspace / Overview",
  className = "",
}) => {
  const user = useAppSelector((state) => state.auth.user);
  const [selectedLang, setSelectedLang] = useState<string>("EN");
  const [isLangOpen, setIsLangOpen] = useState(false);
  const [isNotificationsOpen, setIsNotificationsOpen] = useState(false);
  const [unreadNotifications, setUnreadNotifications] = useState(2);
  const [searchQuery, setSearchQuery] = useState("");

  const userInitials =
    user?.full_name
      ?.split(" ")
      .map((n) => n[0])
      .slice(0, 2)
      .join("")
      .toUpperCase() || "?";
  const userName = user?.full_name || "User";

  const searchInputRef = useRef<HTMLInputElement>(null);
  const langDropdownRef = useRef<HTMLDivElement>(null);
  const notifDropdownRef = useRef<HTMLDivElement>(null);

  // Keyboard shortcut listener for Command+K / Ctrl+K
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        searchInputRef.current?.focus();
      }
      if (e.key === "Escape") {
        setIsLangOpen(false);
        setIsNotificationsOpen(false);
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  // Close dropdowns when clicking outside
  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (
        langDropdownRef.current &&
        !langDropdownRef.current.contains(e.target as Node)
      ) {
        setIsLangOpen(false);
      }
      if (
        notifDropdownRef.current &&
        !notifDropdownRef.current.contains(e.target as Node)
      ) {
        setIsNotificationsOpen(false);
      }
    };

    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  return (
  <header
    className={`sticky top-0 z-30 flex h-16 w-full items-center justify-between border-b border-[#E3E1F1] bg-white/90 px-4 sm:px-6 backdrop-blur-md transition-all ${className}`}
  >
    {/* Left: Mobile hamburger & Breadcrumb / Search Bar */}
    <div className="flex items-center gap-3 min-w-0 flex-1 max-w-xl">
      {onToggleMobileSidebar && (
        <button
          type="button"
          onClick={onToggleMobileSidebar}
          aria-label="Open sidebar navigation"
          className="md:hidden flex items-center justify-center h-9 w-9 shrink-0 rounded-xl border border-[#E3E1F1] text-[#5B607A] hover:bg-[#F4F3FB] hover:text-[#0F1222] transition-colors"
        >
          <MenuIcon size={20} />
        </button>
      )}

      {/* Breadcrumb info (desktop visible when provided) */}
      {(breadcrumb || title) && (
        <div className="hidden lg:flex flex-col shrink-0 pr-3 border-r border-[#E3E1F1]/70">
          <span className="text-[10px] font-medium text-[#5B607A] leading-tight">
            {breadcrumb}
          </span>
          <span className="text-xs font-bold text-[#0F1222] leading-tight">
            {title}
          </span>
        </div>
      )}

      {/* Global Search Bar */}
      <div className="w-full">
        <div className="relative">
          <div className="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3 text-[#5B607A]">
            <SearchIcon size={16} />
          </div>
          <input
            ref={searchInputRef}
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search audience, campaigns, templates..."
            className="w-full rounded-xl border border-[#E3E1F1] bg-[#FAF9FD] py-2 pl-9 pr-14 text-xs sm:text-sm text-[#0F1222] placeholder:text-[#5B607A] transition-all focus:border-[#6D4FD3] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#6D4FD3]/15"
          />
        </div>
      </div>
    </div>

    {/* Right Controls: Language Selector, Notifications, User Avatar */}
    <div className="flex items-center gap-2 sm:gap-3 shrink-0 ml-4">
      {/* Language Switcher Pill Dropdown */}
      <div className="relative" ref={langDropdownRef}>
        <button
          type="button"
          onClick={() => setIsLangOpen(!isLangOpen)}
          aria-expanded={isLangOpen}
          aria-label="Select language"
          className="flex items-center gap-1.5 rounded-xl border border-[#E3E1F1] bg-[#FAF9FD] px-2.5 py-1.5 text-xs font-semibold text-[#0F1222] hover:bg-[#F4F3FB] hover:border-[#6D4FD3]/30 transition-all cursor-pointer"
        >
          <span>{selectedLang}</span>
          <ChevronDownIcon
            size={14}
            className={`text-[#5B607A] transition-transform duration-200 ${
              isLangOpen ? "rotate-180" : ""
            }`}
          />
        </button>

        {isLangOpen && (
          <div className="absolute right-0 mt-2 w-52 rounded-xl border border-[#E3E1F1] bg-white p-1.5 shadow-lg z-50 animate-in fade-in zoom-in-95 duration-150 max-h-72 overflow-y-auto">
            <div className="px-2 py-1.5 text-[10px] font-semibold uppercase tracking-wider text-[#5B607A]">
              Supported Languages
            </div>
            <div className="space-y-0.5">
              {LANGUAGES.map((lang) => {
                const isSelected = selectedLang === lang.code;
                return (
                  <button
                    key={lang.code}
                    type="button"
                    onClick={() => {
                      setSelectedLang(lang.code);
                      setIsLangOpen(false);
                    }}
                    className={`w-full flex items-center justify-between px-2.5 py-1.5 rounded-lg text-xs font-medium transition-colors cursor-pointer ${
                      isSelected
                        ? "bg-[#F4F0FD] text-[#6D4FD3] font-semibold"
                        : "text-[#0F1222] hover:bg-[#F4F3FB]"
                    }`}
                  >
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[11px] text-[#5B607A] w-6 text-left">
                        {lang.code}
                      </span>
                      <span>{lang.native}</span>
                      <span className="text-[11px] text-[#5B607A]">
                        ({lang.name})
                      </span>
                    </div>
                    {isSelected && (
                      <CheckIcon size={14} className="text-[#6D4FD3]" />
                    )}
                  </button>
                );
              })}
            </div>
          </div>
        )}
      </div>

      {/* Notifications Bell */}
      <div className="relative" ref={notifDropdownRef}>
        <button
          type="button"
          onClick={() => setIsNotificationsOpen(!isNotificationsOpen)}
          aria-label="View notifications"
          className="relative flex items-center justify-center h-9 w-9 rounded-xl border border-[#E3E1F1] bg-white text-[#5B607A] hover:bg-[#F4F3FB] hover:text-[#0F1222] transition-colors cursor-pointer shadow-2xs"
        >
          <BellIcon size={18} />
          {unreadNotifications > 0 && (
            <span className="absolute top-1.5 right-1.5 h-2 w-2 rounded-full bg-rose-500 ring-2 ring-white" />
          )}
        </button>

        {isNotificationsOpen && (
          <div className="absolute right-0 mt-2 w-80 rounded-2xl border border-[#E3E1F1] bg-white p-3 shadow-xl z-50 animate-in fade-in zoom-in-95 duration-150">
            <div className="flex items-center justify-between pb-2 mb-2 border-b border-[#E3E1F1]">
              <span className="text-xs font-bold text-[#0F1222]">
                Notifications
              </span>
              {unreadNotifications > 0 && (
                <button
                  type="button"
                  onClick={() => setUnreadNotifications(0)}
                  className="text-[11px] font-medium text-[#6D4FD3] hover:underline cursor-pointer"
                >
                  Mark all read
                </button>
              )}
            </div>
            <div className="space-y-2 text-xs">
              <div className="p-2.5 rounded-xl bg-[#FAF9FD] border border-[#E9E2FB]">
                <p className="font-semibold text-[#0F1222]">
                  High-Volume Campaign Approved
                </p>
                <p className="text-[11px] text-[#5B607A] mt-0.5">
                  Polio Vaccination Alert was approved and scheduled.
                </p>
                <span className="text-[10px] text-[#5B607A] mt-1 block">
                  10 minutes ago
                </span>
              </div>
              <div className="p-2.5 rounded-xl bg-white border border-[#E3E1F1]">
                <p className="font-semibold text-[#0F1222]">
                  Audience Sync Complete
                </p>
                <p className="text-[11px] text-[#5B607A] mt-0.5">
                  District ASHA worker segment updated (12,450 records).
                </p>
                <span className="text-[10px] text-[#5B607A] mt-1 block">
                  1 hour ago
                </span>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* User Thumbnail Avatar */}
      <div
        title={userName}
        className="h-9 w-9 rounded-full bg-[#F4F0FD] text-[#6D4FD3] border border-[#E9E2FB] font-bold text-xs flex items-center justify-center shrink-0 shadow-2xs select-none cursor-pointer hover:border-[#6D4FD3]/40 transition-colors"
      >
        {userInitials}
      </div>
    </div>
  </header>
);
};

"use client";

import React from "react";
import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { CampaignsIcon, GlobeIcon, UsersIcon } from "@/components/icons";

interface AuthLayoutProps {
  children: React.ReactNode;
  activeTab?: "login" | "register";
}

export function AuthLayout({ children, activeTab }: AuthLayoutProps) {
  const pathname = usePathname();
  const currentTab =
    activeTab || (pathname?.includes("/register") ? "register" : "login");

  return (
    <div className="min-h-screen w-full flex flex-col lg:h-screen lg:min-h-0 lg:flex-row lg:overflow-hidden bg-[#F4F3FB] text-[#0F1222]">
      {/* =========================================================================
          LEFT PANEL — SANDESH Introduction & Value Proposition
          ========================================================================= */}
      <section
        aria-label="SANDESH Introduction"
        className="lg:w-[48%] xl:w-[45%] bg-gradient-to-br from-[#1E2548] via-[#242C57] to-[#2B366D] text-white p-6 sm:p-10 lg:p-14 flex flex-col justify-between relative overflow-hidden shrink-0 lg:h-full lg:min-h-0 [@media(max-height:920px)]:lg:p-10"
      >
        {/* Subtle decorative background glow and pattern */}
        <div
          aria-hidden="true"
          className="absolute -top-24 -left-24 w-96 h-96 rounded-full bg-[#6D4FD3]/25 blur-3xl pointer-events-none"
        />
        <div
          aria-hidden="true"
          className="absolute -bottom-24 -right-24 w-96 h-96 rounded-full bg-[#70D8FB]/15 blur-3xl pointer-events-none"
        />

        {/* Top: Logo & Brand Wordmark */}
        <div className="relative z-10">
          <Link
            href="/login"
            className="inline-flex items-center gap-3 group focus:outline-none focus-visible:ring-2 focus-visible:ring-[#70D8FB] rounded-xl"
          >
            <div className="h-10 w-10 rounded-xl bg-white p-1.5 flex items-center justify-center shadow-md">
              <Image
                src="/logo.png"
                alt="SANDESH Logo"
                width={36}
                height={36}
                priority
                className="object-contain"
              />
            </div>
            <div className="flex flex-col">
              <span className="font-extrabold text-2xl tracking-tight text-white group-hover:text-[#70D8FB] transition-colors leading-none">
                SANDESH
              </span>
              <span className="text-[10px] tracking-widest text-[#E9E2FB]/80 uppercase font-semibold mt-0.5">
                Public Messaging Platform
              </span>
            </div>
          </Link>
        </div>

        {/* Center: Custom Outreach Illustration & Content */}
        <div className="relative z-10 my-8 lg:my-auto space-y-6 [@media(max-height:920px)]:lg:space-y-4">
          {/* Subtle Custom Outreach Vector Illustration */}
          <div
            aria-hidden="true"
            className="hidden [@media(min-height:801px)]:block max-lg:block w-full max-w-md mx-auto py-2 opacity-95"
          >
            <svg
              viewBox="0 0 420 180"
              fill="none"
              xmlns="http://www.w3.org/2000/svg"
              className="w-full h-auto drop-shadow-md"
            >
              {/* Broadcast waves */}
              <circle
                cx="210"
                cy="90"
                r="78"
                stroke="#6D4FD3"
                strokeWidth="1.5"
                strokeDasharray="4 4"
                opacity="0.4"
              />
              <circle
                cx="210"
                cy="90"
                r="56"
                stroke="#8F72E8"
                strokeWidth="1.5"
                opacity="0.5"
              />
              <circle
                cx="210"
                cy="90"
                r="34"
                stroke="#70D8FB"
                strokeWidth="1.5"
                opacity="0.6"
              />

              {/* Connecting lines */}
              <path
                d="M100 90 L176 90 M244 90 L320 90 M210 56 L210 24 M210 124 L210 156"
                stroke="#E9E2FB"
                strokeWidth="1"
                strokeDasharray="3 3"
                opacity="0.3"
              />

              {/* Center Hub: Sandesh Transmitter Node */}
              <circle cx="210" cy="90" r="18" fill="#6D4FD3" />
              <circle cx="210" cy="90" r="10" fill="#70D8FB" />
              <circle cx="210" cy="90" r="4" fill="#FFFFFF" />

              {/* Satellite Community Nodes */}
              {/* Left Community - Audience */}
              <g transform="translate(70, 72)">
                <rect
                  width="36"
                  height="36"
                  rx="10"
                  fill="#1E2548"
                  stroke="#8F72E8"
                  strokeWidth="1.5"
                />
                <circle cx="18" cy="14" r="5" fill="#E9E2FB" />
                <path
                  d="M10 26 C10 22 14 21 18 21 C22 21 26 22 26 26"
                  stroke="#E9E2FB"
                  strokeWidth="1.5"
                  strokeLinecap="round"
                />
              </g>

              {/* Right Community - Multilingual Outreach */}
              <g transform="translate(314, 72)">
                <rect
                  width="36"
                  height="36"
                  rx="10"
                  fill="#1E2548"
                  stroke="#70D8FB"
                  strokeWidth="1.5"
                />
                <text
                  x="18"
                  y="23"
                  fill="#70D8FB"
                  fontSize="13"
                  fontWeight="bold"
                  textAnchor="middle"
                  fontFamily="sans-serif"
                >
                  अ/A
                </text>
              </g>

              {/* Top Community - Campaigns */}
              <g transform="translate(192, 6)">
                <rect
                  width="36"
                  height="36"
                  rx="10"
                  fill="#1E2548"
                  stroke="#8F72E8"
                  strokeWidth="1.5"
                />
                <path
                  d="M13 14 L23 14 M13 18 L21 18 M13 22 L18 22"
                  stroke="#E9E2FB"
                  strokeWidth="1.5"
                  strokeLinecap="round"
                />
              </g>

              {/* Bottom Community - Connected channels */}
              <g transform="translate(192, 138)">
                <rect
                  width="36"
                  height="36"
                  rx="10"
                  fill="#1E2548"
                  stroke="#70D8FB"
                  strokeWidth="1.5"
                />
                <path
                  d="M13 16 L18 21 L24 14"
                  stroke="#70D8FB"
                  strokeWidth="1.5"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </g>
            </svg>
          </div>

          <div className="space-y-3">
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white leading-tight">
              Communication that reaches everyone.
            </h1>
            <p className="text-sm sm:text-base text-[#D4CFF0] leading-relaxed">
              SANDESH helps organizations plan public awareness campaigns,
              organize audiences and prepare meaningful communication across
              communities.
            </p>
          </div>

          {/* Three Highlighted Features */}
          <div className="space-y-3.5 pt-2">
            <div className="flex items-start gap-3.5 p-3 rounded-xl bg-white/5 border border-white/10 backdrop-blur-xs">
              <div className="h-8 w-8 rounded-lg bg-[#6D4FD3]/40 border border-[#8F72E8]/40 flex items-center justify-center shrink-0 text-[#70D8FB] font-bold text-sm">
                <UsersIcon size={16} strokeWidth={2.2} />
              </div>
              <div>
                <h2 className="text-sm font-semibold text-white">
                  Organize your audience
                </h2>
                <p className="text-xs text-[#C5BEEB] mt-0.5">
                  Manage and understand your communication audience.
                </p>
              </div>
            </div>

            <div className="flex items-start gap-3.5 p-3 rounded-xl bg-white/5 border border-white/10 backdrop-blur-xs">
              <div className="h-8 w-8 rounded-lg bg-[#6D4FD3]/40 border border-[#8F72E8]/40 flex items-center justify-center shrink-0 text-[#70D8FB] font-bold text-sm">
                <CampaignsIcon size={16} strokeWidth={2.2} />
              </div>
              <div>
                <h2 className="text-sm font-semibold text-white">
                  Plan smarter campaigns
                </h2>
                <p className="text-xs text-[#C5BEEB] mt-0.5">
                  Create and coordinate awareness campaigns.
                </p>
              </div>
            </div>

            <div className="flex items-start gap-3.5 p-3 rounded-xl bg-white/5 border border-white/10 backdrop-blur-xs">
              <div className="h-8 w-8 rounded-lg bg-[#6D4FD3]/40 border border-[#8F72E8]/40 flex items-center justify-center shrink-0 text-[#70D8FB] font-bold text-sm">
                <GlobeIcon size={16} strokeWidth={2.2} />
              </div>
              <div>
                <h2 className="text-sm font-semibold text-white">
                  Communicate across languages
                </h2>
                <p className="text-xs text-[#C5BEEB] mt-0.5">
                  Build a foundation for inclusive multilingual outreach.
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Bottom Supporting Text */}
        <div className="relative z-10 pt-6 [@media(max-height:920px)]:lg:pt-4 border-t border-white/10 text-xs text-[#A89FD3]">
          One workspace for more connected communities.
        </div>
      </section>

      {/* =========================================================================
          RIGHT PANEL — Authentication Screen Container
          ========================================================================= */}
      <main className="flex-1 flex flex-col justify-center lg:justify-start items-center p-4 sm:p-8 lg:px-12 lg:py-6 xl:px-16 lg:min-h-0 lg:overflow-y-auto [@media(max-height:920px)]:lg:py-3 [@media(max-height:920px)]:lg:p-5">
        <div className="w-full max-w-md my-auto">
          {/* Top Toggle: Login / Create Account (shown on login & register) */}
          {(pathname === "/login" || pathname === "/register") && (
            <div className="mb-6 [@media(max-height:920px)]:lg:mb-2 p-1 rounded-xl bg-[#EBE8F7] border border-[#E3E1F1] flex items-center">
              <Link
                href="/login"
                className={`flex-1 py-2 text-center text-xs sm:text-sm font-semibold rounded-lg transition-all duration-150 ${
                  currentTab === "login"
                    ? "bg-white text-[#2B366D] shadow-xs"
                    : "text-[#5B607A] hover:text-[#0F1222]"
                }`}
              >
                Sign In
              </Link>
              <Link
                href="/register"
                className={`flex-1 py-2 text-center text-xs sm:text-sm font-semibold rounded-lg transition-all duration-150 ${
                  currentTab === "register"
                    ? "bg-white text-[#2B366D] shadow-xs"
                    : "text-[#5B607A] hover:text-[#0F1222]"
                }`}
              >
                Create Account
              </Link>
            </div>
          )}

          {/* Form Card */}
          <div className="card-crisp rounded-2xl p-6 sm:p-8 [@media(max-height:920px)]:lg:p-4 shadow-xs border border-[#E3E1F1]">
            {children}
          </div>

          {/* Footer note */}
          <div className="mt-6 [@media(max-height:920px)]:lg:mt-2 text-center text-xs text-[#5B607A]">
            SANDESH Communication Workspace &bull; Secure Authentication
          </div>
        </div>
      </main>
    </div>
  );
}


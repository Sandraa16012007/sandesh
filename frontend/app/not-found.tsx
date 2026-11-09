import React from "react";
import Link from "next/link";
import Image from "next/image";

export default function NotFound() {
  return (
    <div className="min-h-screen w-full flex items-center justify-center bg-[#F4F3FB] p-4 sm:p-6">
      <div className="w-full max-w-md rounded-2xl border border-[#E3E1F1] bg-white p-8 text-center shadow-sm">
        {/* Logo */}
        <div className="mx-auto mb-6 flex h-16 w-16 items-center justify-center rounded-2xl bg-[#F4F0FD] border border-[#E9E2FB] shadow-xs">
          <Image
            src="/logo.png"
            alt="SANDESH Logo"
            width={40}
            height={40}
            priority
            className="object-contain"
          />
        </div>

        {/* Status Badge */}
        <span className="inline-flex items-center px-3 py-1 rounded-full text-xs font-semibold bg-[#F5F3FF] text-[#6D4FD3] border border-[#E9E2FB] mb-3">
          Error 404
        </span>

        {/* Title */}
        <h1 className="text-2xl font-extrabold text-[#0F1222] tracking-tight mb-2">
          Page Not Found
        </h1>

        {/* Subtitle */}
        <p className="text-sm text-[#5B607A] leading-relaxed mb-6">
          The requested page could not be found or may have been moved. Please
          check the URL or return to the main SANDESH dashboard.
        </p>

        {/* Actions */}
        <div className="flex flex-col sm:flex-row gap-3 justify-center">
          <Link
            href="/dashboard"
            className="inline-flex items-center justify-center px-5 py-2.5 rounded-xl font-medium text-sm text-white bg-[#6D4FD3] hover:bg-[#5B3FBD] active:bg-[#4E33A8] shadow-xs transition-all duration-150"
          >
            Back to Dashboard
          </Link>
        </div>
      </div>
    </div>
  );
}

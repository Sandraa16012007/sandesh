"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { MoreVerticalIcon } from "@/components/icons";
import type { UserListItem } from "@/types/users";

export interface UserRowActionsProps {
  user: UserListItem;
  currentUserId?: number;
  onApprove: (user: UserListItem) => void;
  onReject: (user: UserListItem) => void;
  onDeactivate: (user: UserListItem) => void;
  onReactivate: (user: UserListItem) => void;
  onResendInvite: (user: UserListItem) => void;
  onResetPassword: (user: UserListItem) => void;
}

type MenuItem = {
  label: string;
  onSelect?: () => void;
  href?: string;
  tone?: "default" | "danger";
};

export function UserRowActions({
  user,
  currentUserId,
  onApprove,
  onReject,
  onDeactivate,
  onReactivate,
  onResendInvite,
  onResetPassword,
}: UserRowActionsProps) {
  const [position, setPosition] = useState<{
    top: number;
    left: number;
  } | null>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const isSelf = currentUserId === user.id;
  const isOpen = position !== null;

  useEffect(() => {
    if (!isOpen) return;

    const close = () => setPosition(null);
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") close();
    };

    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", handleKeyDown);
    window.addEventListener("scroll", close, true);
    window.addEventListener("resize", close);

    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", handleKeyDown);
      window.removeEventListener("scroll", close, true);
      window.removeEventListener("resize", close);
    };
  }, [isOpen]);

  const toggleMenu = () => {
    if (isOpen) {
      setPosition(null);
      return;
    }
    const rect = triggerRef.current?.getBoundingClientRect();
    if (!rect) return;

    const menuWidth = 200;
    const menuHeight = 220;
    const left = Math.max(8, Math.min(rect.right - menuWidth, window.innerWidth - menuWidth - 8));
    const top =
      rect.bottom + menuHeight + 8 > window.innerHeight
        ? Math.max(8, rect.top - menuHeight - 6)
        : rect.bottom + 6;

    setPosition({ top, left });
  };

  const items: MenuItem[] = [{ label: "View details", href: `/users/${user.id}` }];

  if (user.status === "PENDING") {
    items.push(
      { label: "Approve…", onSelect: () => onApprove(user) },
      { label: "Reject…", onSelect: () => onReject(user), tone: "danger" }
    );
  }

  if (user.status === "INVITED") {
    items.push({ label: "Resend invitation…", onSelect: () => onResendInvite(user) });
  }

  if (user.status === "ACTIVE") {
    items.push({ label: "Send password reset…", onSelect: () => onResetPassword(user) });
  }

  if ((user.status === "ACTIVE" || user.status === "INVITED") && !isSelf) {
    items.push({
      label: "Deactivate account…",
      onSelect: () => onDeactivate(user),
      tone: "danger",
    });
  }

  if (user.status === "DEACTIVATED") {
    items.push({ label: "Reactivate account…", onSelect: () => onReactivate(user) });
  }

  return (
    <div className="flex justify-end">
      <button
        ref={triggerRef}
        type="button"
        onClick={(event) => {
          event.stopPropagation();
          toggleMenu();
        }}
        onMouseDown={(event) => event.stopPropagation()}
        aria-label={`Actions for ${user.full_name}`}
        aria-haspopup="menu"
        aria-expanded={isOpen}
        className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-transparent text-[#5B607A] hover:text-[#0F1222] hover:bg-[#F4F3FB] hover:border-[#E3E1F1] transition-colors cursor-pointer"
      >
        <MoreVerticalIcon size={17} />
      </button>

      {position && (
        <div
          role="menu"
          aria-label={`Actions for ${user.full_name}`}
          style={{ top: position.top, left: position.left }}
          onMouseDown={(event) => event.stopPropagation()}
          className="fixed z-[55] w-[200px] rounded-xl border border-[#E3E1F1] bg-white p-1.5 shadow-lg"
        >
          {items.map((item) =>
            item.href ? (
              <Link
                key={item.label}
                href={item.href}
                role="menuitem"
                className="block rounded-lg px-2.5 py-2 text-xs font-medium text-[#0F1222] hover:bg-[#F4F3FB] transition-colors"
                onClick={() => setPosition(null)}
              >
                {item.label}
              </Link>
            ) : (
              <button
                key={item.label}
                type="button"
                role="menuitem"
                onClick={() => {
                  setPosition(null);
                  item.onSelect?.();
                }}
                className={`block w-full rounded-lg px-2.5 py-2 text-left text-xs font-medium transition-colors cursor-pointer ${
                  item.tone === "danger"
                    ? "text-rose-600 hover:bg-rose-50"
                    : "text-[#0F1222] hover:bg-[#F4F3FB]"
                }`}
              >
                {item.label}
              </button>
            )
          )}

          {isSelf && (
            <p className="px-2.5 pb-1 pt-2 text-[10px] leading-snug text-[#9EA2B8]">
              You cannot deactivate your own account.
            </p>
          )}
        </div>
      )}
    </div>
  );
}

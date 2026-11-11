"use client";

import React, { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { MoreVerticalIcon } from "@/components/icons";
import type { UserListItem } from "@/types/users";

export interface UserRowActionsProps {
  user: UserListItem;
  currentUserId?: number;
  onViewDetails: (user: UserListItem) => void;
  onApprove: (user: UserListItem) => void;
  onReject: (user: UserListItem) => void;
  onChangeRole: (user: UserListItem) => void;
  onDeactivate: (user: UserListItem) => void;
  onReactivate: (user: UserListItem) => void;
  onResendInvite: (user: UserListItem) => void;
  onResetPassword: (user: UserListItem) => void;
}

type MenuItem = {
  label: string;
  onSelect: () => void;
  tone?: "default" | "danger";
};

const MENU_WIDTH = 208;
const ITEM_HEIGHT = 34;
const MENU_VERTICAL_PADDING = 14;
const VIEWPORT_GUTTER = 8;

/**
 * Three-dot row action menu.
 *
 * The menu is rendered in a portal on `document.body` with fixed positioning so
 * it can never be clipped by the table's `overflow-x-auto`/`overflow-hidden`
 * wrappers, and it is dismissed with a containment check instead of
 * `stopPropagation` — React delegates synthetic events at the app root, so
 * relying on propagation there can unmount the menu before a click lands.
 */
export function UserRowActions({
  user,
  currentUserId,
  onViewDetails,
  onApprove,
  onReject,
  onChangeRole,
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
  const menuRef = useRef<HTMLDivElement>(null);
  const isSelf = currentUserId === user.id;
  const isOpen = position !== null;

  const items: MenuItem[] = [
    { label: "View details", onSelect: () => onViewDetails(user) },
  ];

  if (user.status === "PENDING") {
    items.push(
      { label: "Approve…", onSelect: () => onApprove(user) },
      { label: "Reject…", onSelect: () => onReject(user), tone: "danger" }
    );
  }

  if (user.status === "INVITED") {
    items.push({ label: "Resend invitation…", onSelect: () => onResendInvite(user) });
  }

  // Role changes are meaningful for accounts that already exist or were invited;
  // pending registrations receive their role at approval instead.
  if (
    (user.status === "ACTIVE" || user.status === "INVITED" || user.status === "DEACTIVATED") &&
    !isSelf
  ) {
    items.push({
      label: "Change role…",
      onSelect: () => onChangeRole(user),
    });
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

  useEffect(() => {
    if (!isOpen) return;

    const close = (restoreFocus = false) => {
      setPosition(null);
      if (restoreFocus) triggerRef.current?.focus();
    };

    const handlePointerDown = (event: Event) => {
      const target = event.target as Node | null;
      if (!target) return;
      if (menuRef.current?.contains(target)) return;
      if (triggerRef.current?.contains(target)) return;
      close();
    };

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") close(true);
    };

    const handleScroll = (event: Event) => {
      const target = event.target as Node | null;
      // Scrolling inside the menu itself must not dismiss it.
      if (target && menuRef.current?.contains(target)) return;
      close();
    };

    const handleResize = () => close();

    document.addEventListener("pointerdown", handlePointerDown, true);
    document.addEventListener("mousedown", handlePointerDown, true);
    document.addEventListener("keydown", handleKeyDown);
    window.addEventListener("scroll", handleScroll, true);
    window.addEventListener("resize", handleResize);

    return () => {
      document.removeEventListener("pointerdown", handlePointerDown, true);
      document.removeEventListener("mousedown", handlePointerDown, true);
      document.removeEventListener("keydown", handleKeyDown);
      window.removeEventListener("scroll", handleScroll, true);
      window.removeEventListener("resize", handleResize);
    };
  }, [isOpen]);

  // Move focus into the menu so keyboard users land on the first action.
  useEffect(() => {
    if (!isOpen) return;
    menuRef.current
      ?.querySelector<HTMLElement>('[role="menuitem"]')
      ?.focus({ preventScroll: true });
  }, [isOpen]);

  const toggleMenu = () => {
    if (isOpen) {
      setPosition(null);
      return;
    }

    const trigger = triggerRef.current;
    if (!trigger) return;

    const rect = trigger.getBoundingClientRect();
    const menuHeight = items.length * ITEM_HEIGHT + MENU_VERTICAL_PADDING;
    const spaceBelow = window.innerHeight - rect.bottom;
    const top =
      spaceBelow >= menuHeight + VIEWPORT_GUTTER
        ? rect.bottom + 6
        : Math.max(VIEWPORT_GUTTER, rect.top - menuHeight - 6);
    const left = Math.max(
      VIEWPORT_GUTTER,
      Math.min(rect.right - MENU_WIDTH, window.innerWidth - MENU_WIDTH - VIEWPORT_GUTTER)
    );

    setPosition({ top, left });
  };

  const selectItem = (item: MenuItem) => {
    setPosition(null);
    // Return focus to the trigger so closing the follow-up dialog restores it.
    triggerRef.current?.focus({ preventScroll: true });
    item.onSelect();
  };

  const handleMenuKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    const navigationKeys = ["ArrowDown", "ArrowUp", "Home", "End"];
    if (!navigationKeys.includes(event.key)) return;

    const nodes = Array.from(
      menuRef.current?.querySelectorAll<HTMLElement>('[role="menuitem"]') ?? []
    );
    if (nodes.length === 0) return;

    event.preventDefault();
    const currentIndex = nodes.indexOf(document.activeElement as HTMLElement);
    let nextIndex = 0;

    if (event.key === "ArrowDown") nextIndex = (currentIndex + 1) % nodes.length;
    else if (event.key === "ArrowUp")
      nextIndex = currentIndex <= 0 ? nodes.length - 1 : currentIndex - 1;
    else if (event.key === "End") nextIndex = nodes.length - 1;

    nodes[nextIndex]?.focus();
  };

  return (
    <div className="flex justify-end">
      <button
        ref={triggerRef}
        type="button"
        onClick={toggleMenu}
        aria-label={`Actions for ${user.full_name}`}
        aria-haspopup="menu"
        aria-expanded={isOpen}
        className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-transparent text-[#5B607A] hover:text-[#0F1222] hover:bg-[#F4F3FB] hover:border-[#E3E1F1] transition-colors cursor-pointer"
      >
        <MoreVerticalIcon size={17} />
      </button>

      {isOpen &&
        typeof document !== "undefined" &&
        createPortal(
          <div
            ref={menuRef}
            role="menu"
            aria-label={`Actions for ${user.full_name}`}
            style={{ top: position.top, left: position.left, width: MENU_WIDTH }}
            onKeyDown={handleMenuKeyDown}
            className="fixed z-[70] rounded-xl border border-[#E3E1F1] bg-white p-1.5 shadow-lg"
          >
            {items.map((item) => (
              <button
                key={item.label}
                type="button"
                role="menuitem"
                onClick={() => selectItem(item)}
                className={`block w-full rounded-lg px-2.5 py-2 text-left text-xs font-medium transition-colors cursor-pointer focus:outline-none focus-visible:bg-[#F4F3FB] ${
                  item.tone === "danger"
                    ? "text-rose-600 hover:bg-rose-50"
                    : "text-[#0F1222] hover:bg-[#F4F3FB]"
                }`}
              >
                {item.label}
              </button>
            ))}

            {isSelf && (
              <p className="px-2.5 pb-1 pt-2 text-[10px] leading-snug text-[#9EA2B8]">
                You cannot deactivate your own account.
              </p>
            )}
          </div>,
          document.body
        )}
    </div>
  );
}

"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { ChevronDownIcon } from "@/components/icons";

interface MultiSelectProps {
  label: string;
  value: string[];
  options: Array<{ value: string; label: string }>;
  onChange: (values: string[]) => void;
  placeholder?: string;
  hint?: string;
  disabled?: boolean;
  required?: boolean;
  error?: string | null;
}

/**
 * Tag-based multi-select: selected values render as removable pills, and a
 * filterable dropdown lets users pick from the available options.
 *
 * Accessibility & interaction:
 * - Visible `<label>` always rendered above the control (never placeholder-only).
 * - Option rows are 44px tall (touch target minimum).
 * - Dropdown uses a document mousedown listener so clicking an option registers
 *   before the menu closes.
 * - Focus ring on input for keyboard navigation.
 */
export function MultiSelect({
  label,
  value,
  options,
  onChange,
  placeholder = "Select…",
  hint,
  disabled = false,
  required = false,
  error,
}: MultiSelectProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [filter, setFilter] = useState("");
  const [inputValue, setInputValue] = useState("");
  const menuRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const valueSet = useMemo(() => new Set(value), [value]);

  const filteredOptions = useMemo(
    () =>
      options.filter(
        (o) =>
          !valueSet.has(o.value) &&
          o.label.toLowerCase().includes(filter.toLowerCase())
      ),
    [options, valueSet, filter]
  );

  // Close the menu when clicking outside (but not when clicking an option).
  useEffect(() => {
    const handleMousedown = (event: MouseEvent) => {
      if (
        menuRef.current &&
        !menuRef.current.contains(event.target as Node) &&
        inputRef.current &&
        !inputRef.current.contains(event.target as Node)
      ) {
        setIsOpen(false);
      }
    };
    document.addEventListener("mousedown", handleMousedown);
    return () => document.removeEventListener("mousedown", handleMousedown);
  }, [menuRef, inputRef]);

  const toggleOption = useCallback(
    (optionValue: string) => {
      if (valueSet.has(optionValue)) {
        onChange(value.filter((v) => v !== optionValue));
      } else {
        onChange([...value, optionValue] as string[]);
      }
    },
    [value, valueSet, onChange]
  );

  const removeOption = useCallback(
    (optionValue: string) => {
      onChange(value.filter((v) => v !== optionValue));
    },
    [value, onChange]
  );

  return (
    <div className="space-y-2">
      {/* Visible label (never placeholder-only). */}
      <label
        className="block text-xs sm:text-sm font-semibold text-[#0F1222]"
      >
        {label}
        {required && (
          <span className="text-rose-600 ml-0.5" aria-hidden="true">
            *
          </span>
        )}
      </label>
      {error ? (
        <p className="text-xs text-rose-600 font-medium" role="alert">
          {error}
        </p>
      ) : hint ? (
        <p className="text-[10px] text-[#5B607A]">{hint}</p>
      ) : null}

      <div className="relative">
        {/* Selected pills */}
        <div className="flex flex-wrap ">
          {value.map((v) => {
            const option = options.find((o) => o.value === v);
            return (
              <span
                key={v}
                className="inline-flex items-center gap-1.5 rounded-md border border-[#E3E1F1] bg-[#F4F3FB] px-2.5 py-1.5 text-[10px] font-medium text-[#0F1222]"
              >
                {option?.label ?? v}
                <button
                  type="button"
                  onClick={(e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    removeOption(v);
                  }}
                  disabled={disabled}
                  aria-label={`Remove ${option?.label ?? v}`}
                  className="inline-flex items-center justify-center p-0 text-[#5B607A] hover:text-rose-600 transition-colors"
                >
                  <span className="sr-only">Remove</span>
                  <span aria-hidden="true">×</span>
                </button>
              </span>
            );
          })}
        </div>

        {/* Input + dropdown */}
        <div className="relative">
          <input
            ref={inputRef}
            type="text"
            value={inputValue}
            onChange={(event) => {
              setInputValue(event.target.value);
              setFilter(event.target.value);
              setIsOpen(true);
            }}
            onFocus={() => setIsOpen(true)}
            disabled={disabled}
            placeholder={placeholder}
            aria-label={label}
            className={`w-full px-3.5 py-3 rounded-md border bg-white text-sm text-[#0F1222] transition-colors focus:outline-none focus:ring-2 focus:ring-[#6D4FD3]/20 focus:border-[#6D4FD3] ${
              error ? "border-rose-400 bg-rose-50/20" : "border-[#E3E1F1]"
            } ${disabled ? "cursor-not-allowed opacity-50" : ""}`}
          />
          <button
            type="button"
            onClick={(e) => {
              e.preventDefault();
              e.stopPropagation();
              setIsOpen((open) => !open);
            }}
            disabled={disabled}
            className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[#5B607A] hover:text-[#0F1222] transition-colors disabled:opacity-40"
            aria-label={isOpen ? "Close options" : "Open options"}
            aria-expanded={isOpen}
          >
            <ChevronDownIcon
              size={14}
              className={`transition-transform ${isOpen ? "rotate-180" : ""}`}
            />
          </button>

          {isOpen && !disabled && (
            <div
              ref={menuRef}
              className="absolute z-50 w-full mt-1.5 rounded-lg border border-[#E3E1F1] bg-white shadow-xl max-h-72 overflow-y-auto"
            >
              {filteredOptions.length === 0 ? (
                <div className="px-3 py-2 text-[10px] text-[#5B607A]">
                  No matching options
                </div>
              ) : (
                <ul className="divide-y divide-[#E3E1F1]/60">
                  {filteredOptions.map((option) => (
                    <li key={option.value}>
                      <button
                        type="button"
                        onMouseDown={(e) => {
                          // Keep focus on the input so selecting an option does
                          // not close the dropdown before onClick fires.
                          e.preventDefault();
                        }}
                        onClick={(e) => {
                          e.preventDefault();
                          e.stopPropagation();
                          toggleOption(option.value);
                          setInputValue("");
                          setFilter("");
                          inputRef.current?.focus();
                        }}
                        className={`flex items-center gap-2.5 w-full px-3 py-3 text-sm text-[#0F1222] transition-colors ${
                          valueSet.has(option.value)
                            ? "bg-[#F4F0FD] text-[#6D4FD3]"
                            : "hover:bg-[#F4F3FB]"
                        }`}
                      >
                        <span className="w-5 h-5 rounded-md border border-[#C3C0D6] flex items-center justify-center shrink-0">
                          {valueSet.has(option.value) ? (
                            <svg
                              width="12"
                              height="12"
                              viewBox="0 0 24 24"
                              fill="none"
                              stroke="currentColor"
                              strokeWidth="3"
                              strokeLinecap="round"
                              strokeLinejoin="round"
                            >
                              <polyline points="20 6 9 17 4 12" />
                            </svg>
                          ) : null}
                        </span>
                        {option.label}
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

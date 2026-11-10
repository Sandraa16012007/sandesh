"use client";

import React from "react";
import { ChevronDownIcon } from "@/components/icons";

export function inputClasses(hasError?: boolean): string {
  return `w-full px-3.5 py-2.5 rounded-xl border bg-white text-sm text-[#0F1222] placeholder:text-[#9EA2B8] transition-colors focus:outline-none focus:ring-2 focus:ring-[#6D4FD3]/20 focus:border-[#6D4FD3] ${
    hasError ? "border-rose-400 bg-rose-50/20" : "border-[#E3E1F1]"
  }`;
}

export interface FormFieldProps {
  label: string;
  htmlFor: string;
  error?: string | null;
  hint?: string;
  required?: boolean;
  children: React.ReactNode;
  className?: string;
}

export function FormField({
  label,
  htmlFor,
  error,
  hint,
  required = false,
  children,
  className = "",
}: FormFieldProps) {
  return (
    <div className={`space-y-1.5 ${className}`}>
      <label
        htmlFor={htmlFor}
        className="block text-xs sm:text-sm font-semibold text-[#0F1222]"
      >
        {label}
        {required && (
          <span className="text-rose-600 ml-0.5" aria-hidden="true">
            *
          </span>
        )}
      </label>
      {children}
      {error ? (
        <p className="text-xs text-rose-600 font-medium" role="alert">
          {error}
        </p>
      ) : hint ? (
        <p className="text-[11px] text-[#5B607A]">{hint}</p>
      ) : null}
    </div>
  );
}

export interface SelectFieldProps
  extends React.SelectHTMLAttributes<HTMLSelectElement> {
  hasError?: boolean;
  placeholder?: string;
  options: Array<{ value: string; label: string }>;
}

export const SelectField = React.forwardRef<
  HTMLSelectElement,
  SelectFieldProps
>(function SelectField(
  { hasError, placeholder, options, className = "", ...props },
  ref
) {
  return (
    <div className="relative">
      <select
        ref={ref}
        {...props}
        className={`${inputClasses(hasError)} appearance-none pr-10 cursor-pointer ${className}`}
      >
        {placeholder && <option value="">{placeholder}</option>}
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
      <ChevronDownIcon
        size={16}
        className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-[#5B607A]"
      />
    </div>
  );
});

export interface TextareaFieldProps
  extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  hasError?: boolean;
}

export function TextareaField({
  hasError,
  className = "",
  ...props
}: TextareaFieldProps) {
  return (
    <textarea
      {...props}
      className={`${inputClasses(hasError)} resize-y min-h-[92px] ${className}`}
    />
  );
}

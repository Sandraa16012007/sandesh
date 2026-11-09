import React from "react";

export type ButtonVariant =
  | "primary"
  | "secondary"
  | "outline"
  | "ghost"
  | "danger";

export type ButtonSize = "sm" | "md" | "lg" | "icon" | "icon-sm";

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  isLoading?: boolean;
}

export const Button: React.FC<ButtonProps> = ({
  variant = "primary",
  size = "md",
  isLoading = false,
  className = "",
  disabled,
  children,
  ...props
}) => {
  const getVariantClass = (v: ButtonVariant) => {
    switch (v) {
      case "primary":
        return "bg-[#6D4FD3] text-white hover:bg-[#5B3FBD] active:bg-[#4E33A8] shadow-xs border border-transparent";
      case "secondary":
        return "bg-[#F5F3FF] text-[#6D4FD3] hover:bg-[#E9E2FB] border border-[#E9E2FB]";
      case "outline":
        return "bg-white text-[#0F1222] border border-[#E3E1F1] hover:bg-[#F4F3FB] hover:border-[#6D4FD3]/40";
      case "ghost":
        return "bg-transparent text-[#5B607A] hover:bg-[#F4F3FB] hover:text-[#0F1222]";
      case "danger":
        return "bg-rose-600 text-white hover:bg-rose-700 shadow-xs border border-transparent";
      default:
        return "";
    }
  };

  const getSizeClass = (s: ButtonSize) => {
    switch (s) {
      case "sm":
        return "px-3 py-1.5 text-xs font-medium rounded-lg gap-1.5";
      case "lg":
        return "px-5 py-2.5 text-base font-medium rounded-xl gap-2.5";
      case "icon":
        return "h-9 w-9 rounded-xl flex items-center justify-center p-0";
      case "icon-sm":
        return "h-7 w-7 rounded-lg flex items-center justify-center p-0";
      case "md":
      default:
        return "px-4 py-2 text-sm font-medium rounded-xl gap-2";
    }
  };

  return (
    <button
      disabled={disabled || isLoading}
      className={`inline-flex items-center justify-center transition-all duration-150 cursor-pointer select-none disabled:opacity-50 disabled:cursor-not-allowed ${getVariantClass(
        variant
      )} ${getSizeClass(size)} ${className}`}
      {...props}
    >
      {isLoading ? (
        <svg
          className="animate-spin -ml-0.5 mr-2 h-4 w-4 text-current"
          xmlns="http://www.w3.org/2000/svg"
          fill="none"
          viewBox="0 0 24 24"
        >
          <circle
            className="opacity-25"
            cx="12"
            cy="12"
            r="10"
            stroke="currentColor"
            strokeWidth="4"
          />
          <path
            className="opacity-75"
            fill="currentColor"
            d="M4 12a8 8 0 018-8v8H4z"
          />
        </svg>
      ) : null}
      {children}
    </button>
  );
};

"use client";

import React, { useState, Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { AxiosError } from "axios";

import { AuthLayout } from "@/components/auth/AuthLayout";
import { Button } from "@/components/ui/button";
import { setPasswordSchema, SetPasswordFormData } from "@/features/auth/schemas";
import { setPasswordApi } from "@/api/auth";
import { ApiErrorResponse } from "@/types/auth";

function SetPasswordForm() {
  const searchParams = useSearchParams();
  const uid = searchParams?.get("uid") || "";
  const token = searchParams?.get("token") || "";

  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [isSuccess, setIsSuccess] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const isLinkMissingParams = !uid || !token;

  const {
    register,
    handleSubmit,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<SetPasswordFormData>({
    resolver: zodResolver(setPasswordSchema),
    defaultValues: {
      password: "",
      password_confirm: "",
    },
  });

  const enteredPassword = watch("password") || "";
  const hasMinLength = enteredPassword.length >= 10;
  const isNotNumeric = !/^\d+$/.test(enteredPassword) && enteredPassword.length > 0;

  const onSubmit = async (data: SetPasswordFormData) => {
    setErrorMessage(null);
    try {
      await setPasswordApi({
        uid,
        token,
        password: data.password,
        password_confirm: data.password_confirm,
      });
      setIsSuccess(true);
    } catch (err: unknown) {
      const axiosError = err as AxiosError<ApiErrorResponse>;
      if (axiosError.response?.data?.error?.message) {
        setErrorMessage(axiosError.response.data.error.message);
      } else {
        setErrorMessage(
          "The password reset link is invalid or has expired. Please request a new one."
        );
      }
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h2 className="text-xl sm:text-2xl font-bold tracking-tight text-[#0F1222]">
          Set your password
        </h2>
        <p className="text-xs sm:text-sm text-[#5B607A] mt-1">
          Choose a strong, secure password for your SANDESH account.
        </p>
      </div>

      {/* Invalid or Missing Link Alert */}
      {isLinkMissingParams && (
        <div
          role="alert"
          className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-xs sm:text-sm space-y-3"
        >
          <div className="flex items-start gap-2.5">
            <span className="shrink-0 text-lg">⚠️</span>
            <div>
              <p className="font-bold">Invalid or incomplete link</p>
              <p className="mt-0.5">
                This password link is missing required authorization parameters.
                Please request a new reset link.
              </p>
            </div>
          </div>
          <Link href="/forgot-password" className="block">
            <Button variant="outline" size="sm" className="w-full text-xs">
              Request new link
            </Button>
          </Link>
        </div>
      )}

      {/* Success Alert */}
      {isSuccess ? (
        <div className="space-y-5 py-2">
          <div
            role="status"
            className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-900 text-xs sm:text-sm animate-in fade-in duration-200"
          >
            <div className="flex items-start gap-2.5">
              <span className="shrink-0 text-lg">✅</span>
              <div>
                <p className="font-bold">Password set successfully</p>
                <p className="mt-0.5">
                  Your password has been updated. You can now sign in with your
                  new credentials.
                </p>
              </div>
            </div>
          </div>

          <Link href="/login" className="block w-full">
            <Button
              type="button"
              variant="primary"
              size="lg"
              className="w-full text-sm font-semibold py-2.5 rounded-xl shadow-xs"
            >
              Proceed to sign in
            </Button>
          </Link>
        </div>
      ) : (
        !isLinkMissingParams && (
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
            {errorMessage && (
              <div
                role="alert"
                className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-900 text-xs sm:text-sm"
              >
                <p className="font-semibold">Unable to set password</p>
                <p className="mt-0.5">{errorMessage}</p>
              </div>
            )}

            {/* Password */}
            <div className="space-y-1.5">
              <label
                htmlFor="password"
                className="block text-xs sm:text-sm font-semibold text-[#0F1222]"
              >
                New password
              </label>
              <div className="relative">
                <input
                  id="password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="new-password"
                  placeholder="Minimum 10 characters"
                  className={`w-full px-3.5 py-2.5 pr-12 rounded-xl border bg-white text-sm text-[#0F1222] placeholder:text-[#9EA2B8] transition-colors focus:outline-none focus:ring-2 focus:ring-[#6D4FD3]/20 focus:border-[#6D4FD3] ${
                    errors.password
                      ? "border-rose-400 bg-rose-50/20"
                      : "border-[#E3E1F1]"
                  }`}
                  {...register("password")}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-xs font-semibold text-[#5B607A] hover:text-[#0F1222] focus:outline-none cursor-pointer"
                >
                  {showPassword ? "Hide" : "Show"}
                </button>
              </div>

              {/* Password validation requirements */}
              <div className="p-2.5 rounded-xl bg-[#FAF9FD] border border-[#E9E2FB] space-y-1 mt-1 text-[11px]">
                <p className="font-semibold text-[#2B366D]">
                  Validation requirements:
                </p>
                <div className="flex items-center gap-1.5">
                  <span
                    className={
                      hasMinLength ? "text-emerald-600 font-bold" : "text-[#5B607A]"
                    }
                  >
                    {hasMinLength ? "✓" : "•"}
                  </span>
                  <span className={hasMinLength ? "text-emerald-700" : "text-[#5B607A]"}>
                    At least 10 characters long
                  </span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span
                    className={
                      isNotNumeric ? "text-emerald-600 font-bold" : "text-[#5B607A]"
                    }
                  >
                    {isNotNumeric ? "✓" : "•"}
                  </span>
                  <span className={isNotNumeric ? "text-emerald-700" : "text-[#5B607A]"}>
                    Cannot be entirely numeric
                  </span>
                </div>
              </div>

              {errors.password && (
                <p className="text-xs text-rose-600 font-medium">
                  {errors.password.message}
                </p>
              )}
            </div>

            {/* Confirm Password */}
            <div className="space-y-1.5">
              <label
                htmlFor="password_confirm"
                className="block text-xs sm:text-sm font-semibold text-[#0F1222]"
              >
                Confirm new password
              </label>
              <div className="relative">
                <input
                  id="password_confirm"
                  type={showConfirmPassword ? "text" : "password"}
                  autoComplete="new-password"
                  placeholder="Re-enter your new password"
                  className={`w-full px-3.5 py-2.5 pr-12 rounded-xl border bg-white text-sm text-[#0F1222] placeholder:text-[#9EA2B8] transition-colors focus:outline-none focus:ring-2 focus:ring-[#6D4FD3]/20 focus:border-[#6D4FD3] ${
                    errors.password_confirm
                      ? "border-rose-400 bg-rose-50/20"
                      : "border-[#E3E1F1]"
                  }`}
                  {...register("password_confirm")}
                />
                <button
                  type="button"
                  onClick={() =>
                    setShowConfirmPassword(!showConfirmPassword)
                  }
                  aria-label={
                    showConfirmPassword
                      ? "Hide confirm password"
                      : "Show confirm password"
                  }
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-xs font-semibold text-[#5B607A] hover:text-[#0F1222] focus:outline-none cursor-pointer"
                >
                  {showConfirmPassword ? "Hide" : "Show"}
                </button>
              </div>
              {errors.password_confirm && (
                <p className="text-xs text-rose-600 font-medium">
                  {errors.password_confirm.message}
                </p>
              )}
            </div>

            <div className="pt-2">
              <Button
                type="submit"
                variant="primary"
                size="lg"
                isLoading={isSubmitting}
                className="w-full text-sm font-semibold py-2.5 rounded-xl shadow-xs"
              >
                Set password
              </Button>
            </div>

            <div className="pt-2 text-center text-xs text-[#5B607A]">
              Remembered your password?{" "}
              <Link
                href="/login"
                className="font-semibold text-[#6D4FD3] hover:text-[#5B3FBD] transition-colors"
              >
                Sign in.
              </Link>
            </div>
          </form>
        )
      )}
    </div>
  );
}

export default function SetPasswordPage() {
  return (
    <AuthLayout>
      <Suspense
        fallback={
          <div className="space-y-4 py-8 text-center text-sm text-[#5B607A]">
            Loading...
          </div>
        }
      >
        <SetPasswordForm />
      </Suspense>
    </AuthLayout>
  );
}

"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { AxiosError } from "axios";

import { AuthLayout } from "@/components/auth/AuthLayout";
import { Button } from "@/components/ui/button";
import { registerSchema, RegisterFormData } from "@/features/auth/schemas";
import { registerApi } from "@/api/auth";
import { ApiErrorResponse } from "@/types/auth";

export default function RegisterPage() {
  const router = useRouter();
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);
  const [registrationSuccess, setRegistrationSuccess] = useState(false);

  const {
    register,
    handleSubmit,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<RegisterFormData>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      full_name: "",
      email: "",
      phone: "",
      password: "",
      password_confirm: "",
    },
  });

  const enteredPassword = watch("password") || "";

  // Password validation visual indicators
  const hasMinLength = enteredPassword.length >= 10;
  const isNotNumeric = !/^\d+$/.test(enteredPassword) && enteredPassword.length > 0;

  const onSubmit = async (data: RegisterFormData) => {
    setServerError(null);
    try {
      await registerApi({
        email: data.email,
        full_name: data.full_name,
        phone: data.phone || undefined,
        password: data.password,
        password_confirm: data.password_confirm,
      });
      setRegistrationSuccess(true);
      setTimeout(() => {
        router.push("/pending-approval");
      }, 2500);
    } catch (err: unknown) {
      const axiosError = err as AxiosError<ApiErrorResponse>;
      if (axiosError.response?.data?.error?.details?.email) {
        setServerError(axiosError.response.data.error.details.email[0]);
      } else if (axiosError.response?.data?.error?.message) {
        setServerError(axiosError.response.data.error.message);
      } else {
        setServerError("Unable to complete registration. Please try again.");
      }
    }
  };

  return (
    <AuthLayout activeTab="register">
      <div className="space-y-6 [@media(max-height:920px)]:lg:space-y-3">
        {/* Header */}
        <div>
          <h2 className="text-xl sm:text-2xl [@media(max-height:920px)]:lg:text-lg font-bold tracking-tight text-[#0F1222]">
            Create your account
          </h2>
          <p className="text-xs sm:text-sm [@media(max-height:920px)]:lg:text-[11px] text-[#5B607A] mt-1">
            Request access to the SANDESH communication workspace.
          </p>
        </div>

        {/* Success Alert */}
        {registrationSuccess && (
          <div
            role="status"
            className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-900 text-xs sm:text-sm animate-in fade-in duration-200"
          >
            <div className="flex items-start gap-2.5">
              <span className="shrink-0 text-lg">✅</span>
              <div>
                <p className="font-bold">Request received</p>
                <p className="mt-0.5">
                  Your request has been received. Your account is awaiting
                  administrator approval. Redirecting you to status details...
                </p>
              </div>
            </div>
          </div>
        )}

        {/* Server Error Alert */}
        {serverError && (
          <div
            role="alert"
            className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-900 text-xs sm:text-sm"
          >
            <div className="flex items-start gap-2.5">
              <span className="shrink-0 text-base">⚠️</span>
              <div>
                <p className="font-semibold">Registration notice</p>
                <p className="mt-0.5">{serverError}</p>
              </div>
            </div>
          </div>
        )}

        {/* Form */}
        {!registrationSuccess && (
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4 [@media(max-height:920px)]:lg:space-y-2.5" noValidate>
            {/* Full name */}
            <div className="space-y-1.5 [@media(max-height:920px)]:lg:space-y-1">
              <label
                htmlFor="full_name"
                className="block text-xs sm:text-sm font-semibold text-[#0F1222]"
              >
                Full name
              </label>
              <input
                id="full_name"
                type="text"
                autoComplete="name"
                placeholder="e.g. Dr. Rajesh Sharma"
                className={`w-full px-3.5 py-2.5 [@media(max-height:920px)]:lg:py-1 rounded-xl border bg-white text-sm text-[#0F1222] placeholder:text-[#9EA2B8] transition-colors focus:outline-none focus:ring-2 focus:ring-[#6D4FD3]/20 focus:border-[#6D4FD3] ${
                  errors.full_name
                    ? "border-rose-400 bg-rose-50/20"
                    : "border-[#E3E1F1]"
                }`}
                {...register("full_name")}
              />
              {errors.full_name && (
                <p className="text-xs text-rose-600 font-medium">
                  {errors.full_name.message}
                </p>
              )}
            </div>

            {/* Email */}
            <div className="space-y-1.5 [@media(max-height:920px)]:lg:space-y-1">
              <label
                htmlFor="email"
                className="block text-xs sm:text-sm font-semibold text-[#0F1222]"
              >
                Email address
              </label>
              <input
                id="email"
                type="email"
                autoComplete="email"
                placeholder="e.g. name@organization.gov.in"
                className={`w-full px-3.5 py-2.5 [@media(max-height:920px)]:lg:py-1 rounded-xl border bg-white text-sm text-[#0F1222] placeholder:text-[#9EA2B8] transition-colors focus:outline-none focus:ring-2 focus:ring-[#6D4FD3]/20 focus:border-[#6D4FD3] ${
                  errors.email
                    ? "border-rose-400 bg-rose-50/20"
                    : "border-[#E3E1F1]"
                }`}
                {...register("email")}
              />
              {errors.email && (
                <p className="text-xs text-rose-600 font-medium">
                  {errors.email.message}
                </p>
              )}
            </div>

            {/* Phone (optional) */}
            <div className="space-y-1.5 [@media(max-height:920px)]:lg:space-y-1">
              <div className="flex items-center justify-between">
                <label
                  htmlFor="phone"
                  className="block text-xs sm:text-sm font-semibold text-[#0F1222]"
                >
                  Phone number
                </label>
                <span className="text-[11px] text-[#5B607A]">Optional</span>
              </div>
              <input
                id="phone"
                type="tel"
                autoComplete="tel"
                placeholder="+91 98765 43210"
                className={`w-full px-3.5 py-2.5 [@media(max-height:920px)]:lg:py-1 rounded-xl border bg-white text-sm text-[#0F1222] placeholder:text-[#9EA2B8] transition-colors focus:outline-none focus:ring-2 focus:ring-[#6D4FD3]/20 focus:border-[#6D4FD3] ${
                  errors.phone
                    ? "border-rose-400 bg-rose-50/20"
                    : "border-[#E3E1F1]"
                }`}
                {...register("phone")}
              />
              {errors.phone && (
                <p className="text-xs text-rose-600 font-medium">
                  {errors.phone.message}
                </p>
              )}
            </div>

            {/* Password */}
            <div className="space-y-1.5 [@media(max-height:920px)]:lg:space-y-1">
              <label
                htmlFor="password"
                className="block text-xs sm:text-sm font-semibold text-[#0F1222]"
              >
                Password
              </label>
              <div className="relative">
                <input
                  id="password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="new-password"
                  placeholder="Minimum 10 characters"
                  className={`w-full px-3.5 py-2.5 [@media(max-height:920px)]:lg:py-1 pr-12 rounded-xl border bg-white text-sm text-[#0F1222] placeholder:text-[#9EA2B8] transition-colors focus:outline-none focus:ring-2 focus:ring-[#6D4FD3]/20 focus:border-[#6D4FD3] ${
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

              {/* Password Requirements hints */}
              <div className="p-2.5 [@media(max-height:920px)]:lg:p-1.5 rounded-xl bg-[#FAF9FD] border border-[#E9E2FB] space-y-1 mt-1 text-[11px] [@media(max-height:920px)]:lg:text-[10px]">
                <p className="font-semibold text-[#2B366D]">
                  Password requirements:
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
                    Cannot be entirely numeric or match your email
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
            <div className="space-y-1.5 [@media(max-height:920px)]:lg:space-y-1">
              <label
                htmlFor="password_confirm"
                className="block text-xs sm:text-sm font-semibold text-[#0F1222]"
              >
                Confirm password
              </label>
              <div className="relative">
                <input
                  id="password_confirm"
                  type={showConfirmPassword ? "text" : "password"}
                  autoComplete="new-password"
                  placeholder="Re-enter your password"
                  className={`w-full px-3.5 py-2.5 [@media(max-height:920px)]:lg:py-1 pr-12 rounded-xl border bg-white text-sm text-[#0F1222] placeholder:text-[#9EA2B8] transition-colors focus:outline-none focus:ring-2 focus:ring-[#6D4FD3]/20 focus:border-[#6D4FD3] ${
                    errors.password_confirm
                      ? "border-rose-400 bg-rose-50/20"
                      : "border-[#E3E1F1]"
                  }`}
                  {...register("password_confirm")}
                />
                <button
                  type="button"
                  onClick={() => setShowConfirmPassword(!showConfirmPassword)}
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

            {/* Submit */}
            <div className="pt-2 [@media(max-height:920px)]:lg:pt-1">
              <Button
                type="submit"
                variant="primary"
                size="lg"
                isLoading={isSubmitting}
                className="w-full text-sm font-semibold py-2.5 [@media(max-height:920px)]:lg:py-2 rounded-xl shadow-xs"
              >
                Request access
              </Button>
            </div>
          </form>
        )}

        {/* Footer */}
        <div className="pt-2 [@media(max-height:920px)]:lg:pt-0 text-center text-xs text-[#5B607A]">
          Already have an account?{" "}
          <Link
            href="/login"
            className="font-semibold text-[#6D4FD3] hover:text-[#5B3FBD] transition-colors"
          >
            Sign in.
          </Link>
        </div>
      </div>
    </AuthLayout>
  );
}


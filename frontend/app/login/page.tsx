"use client";

import React, { useState, useEffect, Suspense } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { AxiosError } from "axios";

import { AuthLayout } from "@/components/auth/AuthLayout";
import { Button } from "@/components/ui/button";
import { loginSchema, LoginFormData } from "@/features/auth/schemas";
import { loginApi } from "@/api/auth";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { setAuthTokens } from "@/features/auth/authSlice";
import { ApiErrorResponse } from "@/types/auth";
import {
  ClockIcon,
  LockIcon,
  AlertTriangleIcon,
} from "@/components/icons";

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const dispatch = useAppDispatch();
  const isAuthenticated = useAppSelector((state) => state.auth.isAuthenticated);

  const [showPassword, setShowPassword] = useState(false);
  const [serverError, setServerError] = useState<{
    code: string;
    message: string;
  } | null>(null);

  const nextDestination = searchParams?.get("next") || "/dashboard";

  // Redirect if already authenticated
  useEffect(() => {
    if (isAuthenticated) {
      router.replace(nextDestination);
    }
  }, [isAuthenticated, nextDestination, router]);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormData>({
    resolver: zodResolver(loginSchema),
    defaultValues: {
      email: "",
      password: "",
    },
  });

  const onSubmit = async (data: LoginFormData) => {
    setServerError(null);
    try {
      const response = await loginApi(data);
      dispatch(
        setAuthTokens({
          accessToken: response.access,
          user: response.user,
        })
      );
      router.replace(nextDestination);
    } catch (err: unknown) {
      const axiosError = err as AxiosError<ApiErrorResponse>;
      if (axiosError.response?.data?.error) {
        const { code, message } = axiosError.response.data.error;
        setServerError({ code, message });
      } else {
        setServerError({
          code: "network_error",
          message:
            "Unable to connect to the authentication service. Please try again.",
        });
      }
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h2 className="text-xl sm:text-2xl font-bold tracking-tight text-[#0F1222]">
          Welcome back
        </h2>
        <p className="text-xs sm:text-sm text-[#5B607A] mt-1">
          Sign in to continue to your SANDESH workspace.
        </p>
      </div>

      {/* Server Alert Message */}
      {serverError && (
        <div
          role="alert"
          className={`p-3.5 rounded-xl border text-xs sm:text-sm transition-all ${
            serverError.code === "account_pending"
              ? "bg-amber-50 border-amber-200 text-amber-900"
              : serverError.code === "account_locked"
              ? "bg-rose-50 border-rose-200 text-rose-900"
              : "bg-red-50 border-red-200 text-red-900"
          }`}
        >
          <div className="flex items-start gap-2.5">
            <span className="shrink-0 mt-0.5">
              {serverError.code === "account_pending" ? (
                <ClockIcon size={18} className="text-amber-700" />
              ) : serverError.code === "account_locked" ? (
                <LockIcon size={18} className="text-rose-700" />
              ) : (
                <AlertTriangleIcon size={18} className="text-red-700" />
              )}
            </span>
            <div className="flex-1">
              <p className="font-semibold">
                {serverError.code === "account_pending"
                  ? "Approval Pending"
                  : serverError.code === "account_locked"
                  ? "Account Locked"
                  : serverError.code === "account_deactivated"
                  ? "Account Deactivated"
                  : "Sign In Error"}
              </p>
              <p className="mt-0.5">{serverError.message}</p>
              {serverError.code === "account_pending" && (
                <Link
                  href="/pending-approval"
                  className="inline-block mt-2 font-semibold text-[#6D4FD3] hover:underline"
                >
                  View review status &rarr;
                </Link>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Form */}
      <form method="post" onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
        {/* Email field */}
        <div className="space-y-1.5">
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
            className={`w-full px-3.5 py-2.5 rounded-xl border bg-white text-sm text-[#0F1222] placeholder:text-[#9EA2B8] transition-colors focus:outline-none focus:ring-2 focus:ring-[#6D4FD3]/20 focus:border-[#6D4FD3] ${
              errors.email ? "border-rose-400 bg-rose-50/20" : "border-[#E3E1F1]"
            }`}
            {...register("email")}
          />
          {errors.email && (
            <p className="text-xs text-rose-600 font-medium">
              {errors.email.message}
            </p>
          )}
        </div>

        {/* Password field */}
        <div className="space-y-1.5">
          <div className="flex items-center justify-between">
            <label
              htmlFor="password"
              className="block text-xs sm:text-sm font-semibold text-[#0F1222]"
            >
              Password
            </label>
            <Link
              href="/forgot-password"
              className="text-xs font-semibold text-[#6D4FD3] hover:text-[#5B3FBD] transition-colors"
            >
              Forgot password?
            </Link>
          </div>
          <div className="relative">
            <input
              id="password"
              type={showPassword ? "text" : "password"}
              autoComplete="current-password"
              placeholder="Enter your password"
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
          {errors.password && (
            <p className="text-xs text-rose-600 font-medium">
              {errors.password.message}
            </p>
          )}
        </div>

        {/* Submit Button */}
        <div className="pt-2">
          <Button
            type="submit"
            variant="primary"
            size="lg"
            isLoading={isSubmitting}
            className="w-full text-sm font-semibold py-2.5 rounded-xl shadow-xs"
          >
            Sign in
          </Button>
        </div>
      </form>

      {/* Footer */}
      <div className="pt-2 text-center text-xs text-[#5B607A]">
        New to SANDESH?{" "}
        <Link
          href="/register"
          className="font-semibold text-[#6D4FD3] hover:text-[#5B3FBD] transition-colors"
        >
          Create an account.
        </Link>
      </div>
    </div>
  );
}

export default function LoginPage() {
  return (
    <AuthLayout activeTab="login">
      <Suspense
        fallback={
          <div className="space-y-4 py-8 text-center text-sm text-[#5B607A]">
            Loading sign in...
          </div>
        }
      >
        <LoginForm />
      </Suspense>
    </AuthLayout>
  );
}

"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";

import { AuthLayout } from "@/components/auth/AuthLayout";
import { Button } from "@/components/ui/button";
import { MailIcon } from "@/components/icons";
import {
  forgotPasswordSchema,
  ForgotPasswordFormData,
} from "@/features/auth/schemas";
import { forgotPasswordApi } from "@/api/auth";

export default function ForgotPasswordPage() {
  const [submitted, setSubmitted] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ForgotPasswordFormData>({
    resolver: zodResolver(forgotPasswordSchema),
    defaultValues: {
      email: "",
    },
  });

  const onSubmit = async (data: ForgotPasswordFormData) => {
    setServerError(null);
    try {
      await forgotPasswordApi({ email: data.email });
      setSubmitted(true);
    } catch {
      // Even if network or server error, show neutral message or error if completely offline
      setSubmitted(true);
    }
  };

  return (
    <AuthLayout>
      <div className="space-y-6">
        {/* Header */}
        <div>
          <h2 className="text-xl sm:text-2xl font-bold tracking-tight text-[#0F1222]">
            Reset your password
          </h2>
          <p className="text-xs sm:text-sm text-[#5B607A] mt-1">
            Enter your registered email address. If an account exists, password
            reset instructions will be sent.
          </p>
        </div>

        {/* Neutral Success Message (Prevents Email Enumeration) */}
        {submitted ? (
          <div className="space-y-5 py-2">
            <div
              role="status"
              className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-900 text-xs sm:text-sm animate-in fade-in duration-200"
            >
              <div className="flex items-start gap-2.5">
                <span className="shrink-0 mt-0.5 text-emerald-700">
                  <MailIcon size={20} />
                </span>
                <div>
                  <p className="font-bold">Instructions dispatched</p>
                  <p className="mt-0.5 leading-relaxed">
                    If an account exists with that email address, an email with
                    password reset instructions has been sent. Please check your
                    inbox and spam folder.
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
                Return to sign in
              </Button>
            </Link>
          </div>
        ) : (
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
            {serverError && (
              <div
                role="alert"
                className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-900 text-xs sm:text-sm"
              >
                {serverError}
              </div>
            )}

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

            <div className="pt-2">
              <Button
                type="submit"
                variant="primary"
                size="lg"
                isLoading={isSubmitting}
                className="w-full text-sm font-semibold py-2.5 rounded-xl shadow-xs"
              >
                Send reset instructions
              </Button>
            </div>

            <div className="pt-2 text-center text-xs text-[#5B607A]">
              Remembered your password?{" "}
              <Link
                href="/login"
                className="font-semibold text-[#6D4FD3] hover:text-[#5B3FBD] transition-colors"
              >
                Back to sign in.
              </Link>
            </div>
          </form>
        )}
      </div>
    </AuthLayout>
  );
}


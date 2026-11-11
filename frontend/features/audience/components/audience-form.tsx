"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";

import { AppShell } from "@/components/layout/app-shell";
import { Button } from "@/components/ui/button";
import { ChevronRightIcon } from "@/components/icons";
import {
  createAudienceMemberApi,
  updateAudienceMemberApi,
} from "@/api/audience";
import {
  getFieldError,
  parseApiError,
  type ParsedApiError,
} from "@/lib/api-error";
import type { AudienceGender, AudienceMember } from "@/types/audience";
import { FormField, SelectField, inputClasses } from "@/features/users/components/form-controls";
import { InlineAlert } from "@/features/users/components/inline-alert";
import { audienceFormSchema, type AudienceFormData } from "../schemas";
import {
  AUDIENCE_GENDER_OPTIONS,
  getGenderLabel,
} from "../constants";
import { useAudienceMasters, useDistricts } from "../hooks/useAudienceMasters";

interface AudienceFormProps {
  mode: "create" | "edit";
  member?: AudienceMember;
}

const CHANNELS: Array<{ name: keyof AudienceFormData; label: string }> = [
  { name: "consent_email", label: "Email" },
  { name: "consent_sms", label: "SMS" },
  { name: "consent_whatsapp", label: "WhatsApp" },
  { name: "consent_push", label: "Web Push" },
];

function Card({
  title,
  description,
  children,
}: {
  title: string;
  description?: string;
  children: React.ReactNode;
}) {
  return (
    <section className="overflow-hidden rounded-2xl border border-[#E3E1F1] bg-white shadow-xs">
      <div className="border-b border-[#E3E1F1]/70 p-5">
        <h2 className="text-base font-semibold tracking-tight text-[#0F1222]">
          {title}
        </h2>
        {description && (
          <p className="mt-1 text-xs text-[#5B607A]">{description}</p>
        )}
      </div>
      <div className="p-5">{children}</div>
    </section>
  );
}

export function AudienceForm({ mode, member }: AudienceFormProps) {
  const router = useRouter();
  const { masters, isLoading: mastersLoading } = useAudienceMasters();
  const [serverError, setServerError] = useState<ParsedApiError | null>(null);

  const defaultState = member?.state ? String(member.state.id) : "";
  const [selectedState, setSelectedState] = useState(defaultState);
  const { districts } = useDistricts(selectedState);

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<AudienceFormData>({
    resolver: zodResolver(audienceFormSchema),
    defaultValues: {
      full_name: member?.full_name ?? "",
      email: member?.email ?? "",
      phone: member?.phone ?? "",
      date_of_birth: member?.date_of_birth ?? "",
      gender: member?.gender ?? "",
      state: defaultState,
      district: member?.district ? String(member.district.id) : "",
      city: member?.city ?? "",
      occupation: member?.occupation ? String(member.occupation.id) : "",
      department: member?.department ? String(member.department.id) : "",
      designation: member?.designation ?? "",
      organization_name: member?.organization_name ?? "",
      preferred_language: member?.preferred_language?.code ?? "",
      consent_given: member?.consent_given ?? false,
      consent_source: member?.consent_source ?? "",
      consent_email: member?.consent_email ?? false,
      consent_sms: member?.consent_sms ?? false,
      consent_whatsapp: member?.consent_whatsapp ?? false,
      consent_push: member?.consent_push ?? false,
      is_active: member?.is_active ?? true,
    },
  });

  const consentGiven = watch("consent_given");
  const stateValue = watch("state");

  useEffect(() => {
    setSelectedState(stateValue ?? "");
  }, [stateValue]);

  const onSubmit = async (data: AudienceFormData) => {
    setServerError(null);

    const payload = {
      full_name: data.full_name.trim(),
      email: data.email.trim() || null,
      phone: data.phone.trim() || null,
      date_of_birth: data.date_of_birth || null,
      gender: (data.gender || "") as AudienceGender,
      preferred_language: data.preferred_language,
      state: Number(data.state),
      district: data.district ? Number(data.district) : null,
      city: data.city.trim(),
      occupation: data.occupation ? Number(data.occupation) : null,
      department: data.department ? Number(data.department) : null,
      designation: data.designation.trim(),
      organization_name: data.organization_name.trim(),
      consent_given: data.consent_given,
      consent_source: data.consent_source.trim(),
      consent_email: data.consent_email,
      consent_sms: data.consent_sms,
      consent_whatsapp: data.consent_whatsapp,
      consent_push: data.consent_push,
      is_active: data.is_active,
    };

    try {
      if (mode === "create") {
        const created = await createAudienceMemberApi(payload);
        router.push(`/audience/${created.id}`);
      } else if (member) {
        await updateAudienceMemberApi(member.id, payload);
        router.push(`/audience/${member.id}`);
      }
      router.refresh();
    } catch (error: unknown) {
      const parsed = parseApiError(error);
      setServerError(parsed);
      const fields: Array<keyof AudienceFormData> = [
        "full_name",
        "email",
        "phone",
        "date_of_birth",
        "gender",
        "state",
        "district",
        "city",
        "occupation",
        "department",
        "designation",
        "organization_name",
        "preferred_language",
        "consent_given",
        "consent_source",
      ];
      fields.forEach((field) => {
        const message = getFieldError(parsed, field);
        if (message) setError(field, { type: "server", message });
      });
      const nonField = getFieldError(parsed, "non_field_errors");
      if (nonField) {
        setError("email", { type: "server", message: nonField });
      }
    }
  };

  const handleConsentToggle = (checked: boolean) => {
    setValue("consent_given", checked, { shouldValidate: true });
    if (!checked) {
      setValue("consent_email", false);
      setValue("consent_sms", false);
      setValue("consent_whatsapp", false);
      setValue("consent_push", false);
    } else if (
      !watch("consent_email") &&
      !watch("consent_sms") &&
      !watch("consent_whatsapp") &&
      !watch("consent_push")
    ) {
      setValue("consent_email", true);
      setValue("consent_sms", true);
      setValue("consent_whatsapp", true);
      setValue("consent_push", true);
    }
  };

  const cancelHref = mode === "edit" && member ? `/audience/${member.id}` : "/audience";
  const today = new Date().toISOString().slice(0, 10);

  return (
    <AppShell
      title={mode === "create" ? "Add Audience" : "Edit Audience"}
      breadcrumb="Workspace / Audience / Details"
    >
      <div className="space-y-6 pb-12">
        <Link
          href={cancelHref}
          className="inline-flex items-center gap-1 text-xs font-semibold text-[#5B607A] transition-colors hover:text-[#6D4FD3]"
        >
          <ChevronRightIcon size={14} className="rotate-180" />
          {mode === "create" ? "Back to audience" : "Back to audience member"}
        </Link>

        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#0F1222]">
            {mode === "create" ? "Add Audience" : "Edit Audience"}
          </h1>
          <p className="mt-1 text-sm text-[#5B607A]">
            {mode === "create"
              ? "Add a recipient to your audience with their contact, location and consent details."
              : `Update the details for ${member?.full_name ?? "this audience member"}.`}
          </p>
        </div>

        {serverError && (
          <InlineAlert tone="error" title="Audience could not be saved">
            {serverError.message}
          </InlineAlert>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-6" noValidate>
          <Card title="Personal Information">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <FormField
                label="Full name"
                htmlFor="audience-full-name"
                required
                error={errors.full_name?.message}
                className="sm:col-span-2"
              >
                <input
                  id="audience-full-name"
                  type="text"
                  autoComplete="name"
                  placeholder="e.g. Asha Verma"
                  disabled={isSubmitting}
                  className={inputClasses(Boolean(errors.full_name))}
                  {...register("full_name")}
                />
              </FormField>

              <FormField
                label="Date of birth"
                htmlFor="audience-dob"
                error={errors.date_of_birth?.message}
                hint="Age is calculated automatically from the date of birth."
              >
                <input
                  id="audience-dob"
                  type="date"
                  max={today}
                  disabled={isSubmitting}
                  className={inputClasses(Boolean(errors.date_of_birth))}
                  {...register("date_of_birth")}
                />
              </FormField>

              <FormField
                label="Gender"
                htmlFor="audience-gender"
                error={errors.gender?.message}
              >
                <SelectField
                  id="audience-gender"
                  placeholder="Select gender"
                  options={AUDIENCE_GENDER_OPTIONS}
                  disabled={isSubmitting}
                  hasError={Boolean(errors.gender)}
                  {...register("gender")}
                />
              </FormField>
            </div>
          </Card>

          <Card
            title="Contact Information"
            description="At least one contact method is required. Indian phone numbers are normalised to +91."
          >
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <FormField
                label="Email address"
                htmlFor="audience-email"
                error={errors.email?.message}
              >
                <input
                  id="audience-email"
                  type="email"
                  autoComplete="email"
                  placeholder="name@example.org"
                  disabled={isSubmitting}
                  className={inputClasses(Boolean(errors.email))}
                  {...register("email")}
                />
              </FormField>

              <FormField
                label="Phone number"
                htmlFor="audience-phone"
                error={errors.phone?.message}
                hint="Enter 10 digits or a full international number."
              >
                <input
                  id="audience-phone"
                  type="tel"
                  autoComplete="tel"
                  placeholder="9876543210"
                  disabled={isSubmitting}
                  className={inputClasses(Boolean(errors.phone))}
                  {...register("phone")}
                />
              </FormField>
            </div>
          </Card>

          <Card title="Location">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <FormField
                label="State / Union Territory"
                htmlFor="audience-state"
                required
                error={errors.state?.message}
              >
                <SelectField
                  id="audience-state"
                  placeholder="Select state"
                  options={masters.states.map((state) => ({
                    value: String(state.id),
                    label: state.name,
                  }))}
                  disabled={isSubmitting || mastersLoading}
                  hasError={Boolean(errors.state)}
                  {...register("state")}
                />
              </FormField>

              <FormField
                label="District"
                htmlFor="audience-district"
                error={errors.district?.message}
                hint={!selectedState ? "Select a state first." : undefined}
              >
                <SelectField
                  id="audience-district"
                  placeholder="Select district"
                  options={districts.map((district) => ({
                    value: String(district.id),
                    label: district.name,
                  }))}
                  disabled={isSubmitting || !selectedState}
                  hasError={Boolean(errors.district)}
                  {...register("district")}
                />
              </FormField>

              <FormField
                label="City / Town"
                htmlFor="audience-city"
                error={errors.city?.message}
              >
                <input
                  id="audience-city"
                  type="text"
                  placeholder="e.g. Pune"
                  disabled={isSubmitting}
                  className={inputClasses(Boolean(errors.city))}
                  {...register("city")}
                />
              </FormField>
            </div>
          </Card>

          <Card title="Professional Information">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <FormField
                label="Occupation"
                htmlFor="audience-occupation"
                error={errors.occupation?.message}
              >
                <SelectField
                  id="audience-occupation"
                  placeholder="Select occupation"
                  options={masters.occupations.map((occupation) => ({
                    value: String(occupation.id),
                    label: occupation.name,
                  }))}
                  disabled={isSubmitting || mastersLoading}
                  hasError={Boolean(errors.occupation)}
                  {...register("occupation")}
                />
              </FormField>

              <FormField
                label="Department"
                htmlFor="audience-department"
                error={errors.department?.message}
              >
                <SelectField
                  id="audience-department"
                  placeholder="Select department"
                  options={masters.departments.map((department) => ({
                    value: String(department.id),
                    label: department.name,
                  }))}
                  disabled={isSubmitting || mastersLoading}
                  hasError={Boolean(errors.department)}
                  {...register("department")}
                />
              </FormField>

              <FormField
                label="Designation"
                htmlFor="audience-designation"
                error={errors.designation?.message}
              >
                <input
                  id="audience-designation"
                  type="text"
                  placeholder="e.g. Senior Officer"
                  disabled={isSubmitting}
                  className={inputClasses(Boolean(errors.designation))}
                  {...register("designation")}
                />
              </FormField>

              <FormField
                label="Organization"
                htmlFor="audience-organization"
                error={errors.organization_name?.message}
              >
                <input
                  id="audience-organization"
                  type="text"
                  placeholder="e.g. Ministry of Health"
                  disabled={isSubmitting}
                  className={inputClasses(Boolean(errors.organization_name))}
                  {...register("organization_name")}
                />
              </FormField>
            </div>
          </Card>

          <Card
            title="Language & Consent"
            description="Choose the language this recipient prefers and record their communication preferences."
          >
            <div className="space-y-5">
              <FormField
                label="Preferred language"
                htmlFor="audience-language"
                required
                error={errors.preferred_language?.message}
              >
                <SelectField
                  id="audience-language"
                  placeholder="Select language"
                  options={masters.languages.map((language) => ({
                    value: language.code,
                    label: `${language.name} (${language.native_name})`,
                  }))}
                  disabled={isSubmitting || mastersLoading}
                  hasError={Boolean(errors.preferred_language)}
                  {...register("preferred_language")}
                />
              </FormField>

              <div className="rounded-xl border border-[#E3E1F1] bg-[#FAF9FD] p-4">
                <h3 className="text-sm font-semibold text-[#0F1222]">
                  Communication Consent
                </h3>
                <p className="mt-1 text-xs text-[#5B607A]">
                  Record how and when this recipient agreed to receive
                  communications.
                </p>

                <label className="mt-4 flex cursor-pointer items-start gap-3">
                  <input
                    type="checkbox"
                    className="mt-0.5 h-4 w-4 rounded border-[#C3C0D6] text-[#6D4FD3] focus:ring-[#6D4FD3]"
                    checked={consentGiven}
                    disabled={isSubmitting}
                    onChange={(event) => handleConsentToggle(event.target.checked)}
                  />
                  <span>
                    <span className="block text-xs font-semibold text-[#0F1222]">
                      Consent given
                    </span>
                    <span className="block text-[11px] text-[#5B607A]">
                      The recipient has agreed to receive communications.
                    </span>
                  </span>
                </label>

                {errors.consent_given?.message && (
                  <p className="mt-2 text-xs font-medium text-rose-600" role="alert">
                    {errors.consent_given.message}
                  </p>
                )}

                <div className="mt-4">
                  <FormField
                    label="Consent source"
                    htmlFor="audience-consent-source"
                    required={consentGiven}
                    error={errors.consent_source?.message}
                    hint="e.g. Registration form 2026, community camp, verbal opt-in."
                  >
                    <input
                      id="audience-consent-source"
                      type="text"
                      placeholder="Where and when consent was captured"
                      disabled={isSubmitting || !consentGiven}
                      className={inputClasses(Boolean(errors.consent_source))}
                      {...register("consent_source")}
                    />
                  </FormField>
                </div>

                <fieldset className="mt-4" disabled={isSubmitting || !consentGiven}>
                  <legend className="text-xs font-semibold text-[#0F1222]">
                    Channels this recipient consents to
                  </legend>
                  <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-4">
                    {CHANNELS.map((channel) => (
                      <label
                        key={channel.name}
                        className={`flex items-center gap-2 rounded-lg border border-[#E3E1F1] bg-white px-3 py-2 text-xs ${
                          consentGiven
                            ? "cursor-pointer text-[#0F1222]"
                            : "cursor-not-allowed text-[#9EA2B8]"
                        }`}
                      >
                        <input
                          type="checkbox"
                          className="h-3.5 w-3.5 rounded border-[#C3C0D6] text-[#6D4FD3] focus:ring-[#6D4FD3]"
                          disabled={isSubmitting || !consentGiven}
                          {...register(channel.name)}
                        />
                        {channel.label}
                      </label>
                    ))}
                  </div>
                  {member?.consent_recorded_at && (
                    <p className="mt-2 text-[11px] text-[#5B607A]">
                      Consent last recorded on{" "}
                      {new Date(member.consent_recorded_at).toLocaleString("en-IN")}.
                    </p>
                  )}
                </fieldset>
              </div>
            </div>
          </Card>

          <Card
            title="Account Status"
            description="Inactive members are retained but excluded from campaign audiences."
          >
            <label className="flex cursor-pointer items-start gap-3">
              <input
                type="checkbox"
                className="mt-0.5 h-4 w-4 rounded border-[#C3C0D6] text-[#6D4FD3] focus:ring-[#6D4FD3]"
                disabled={isSubmitting}
                {...register("is_active")}
              />
              <span>
                <span className="block text-xs font-semibold text-[#0F1222]">
                  Active audience member
                </span>
                <span className="block text-[11px] text-[#5B607A]">
                  Active members can be selected for campaigns when consent is
                  recorded and they have not opted out.
                </span>
              </span>
            </label>
            {member && (
              <p className="mt-3 text-[11px] text-[#5B607A]">
                Current gender on record: {getGenderLabel(member.gender)}.
              </p>
            )}
          </Card>

          <div className="flex flex-col-reverse gap-2.5 rounded-2xl border border-[#E3E1F1] bg-white p-4 shadow-xs sm:flex-row sm:items-center sm:justify-end">
            <Link
              href={cancelHref}
              className="inline-flex items-center justify-center rounded-xl border border-[#E3E1F1] bg-white px-4 py-2.5 text-sm font-semibold text-[#0F1222] transition-colors hover:bg-[#F4F3FB]"
            >
              Cancel
            </Link>
            <Button type="submit" variant="primary" isLoading={isSubmitting}>
              Save Audience
            </Button>
          </div>
        </form>
      </div>
    </AppShell>
  );
}

"use client";

import React, { useMemo } from "react";
import { useForm, type Resolver } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";

import { Button } from "@/components/ui/button";
import { useSegments } from "@/features/segments/hooks";
import {
  FormField,
  inputClasses,
  SelectField,
} from "@/features/users/components/form-controls";
import { InlineAlert } from "@/features/users/components/inline-alert";
import { CAMPAIGN_CATEGORIES } from "@/features/campaigns/constants";
import {
  campaignFormSchema,
  type CampaignFormData,
} from "@/features/campaigns/schemas";
import type { SegmentParams } from "@/types/segments";

const SEGMENT_PARAMS: SegmentParams = {
  page: 1,
  page_size: 100,
  is_active: true,
};

export interface CampaignFormValues {
  title: string;
  description: string;
  category: CampaignFormData["category"];
  objectives: string;
  segment: number | null;
  start_at: string | null;
  end_at: string | null;
}

interface CampaignFormProps {
  defaultValues?: Partial<CampaignFormData>;
  submitLabel: string;
  isSubmitting: boolean;
  serverError?: string | null;
  disabled?: boolean;
  onSubmit: (values: CampaignFormValues) => void | Promise<void>;
  onCancel: () => void;
}

/** Converts an ISO timestamp to the local value expected by datetime-local. */
function toLocalInput(value: string | null | undefined): string {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const pad = (part: number) => String(part).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(
    date.getDate()
  )}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

export { toLocalInput };

export function CampaignForm({
  defaultValues,
  submitLabel,
  isSubmitting,
  serverError,
  disabled = false,
  onSubmit,
  onCancel,
}: CampaignFormProps) {
  const { data, isLoading: segmentsLoading, error: segmentsError } =
    useSegments(SEGMENT_PARAMS);

  const segmentOptions = useMemo(
    () =>
      (data?.results ?? []).map((segment) => ({
        value: String(segment.id),
        label: segment.name,
      })),
    [data]
  );

  const resolver = zodResolver(campaignFormSchema) as unknown as Resolver<
    CampaignFormData
  >;

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<CampaignFormData>({
    resolver,
    defaultValues: {
      title: "",
      description: "",
      category: CAMPAIGN_CATEGORIES[0].value as CampaignFormData["category"],
      objectives: "",
      segment: "",
      start_at: "",
      end_at: "",
      ...defaultValues,
    },
  });

  const submit = (values: CampaignFormData) => {
    onSubmit({
      title: values.title.trim(),
      description: (values.description ?? "").trim(),
      category: values.category,
      objectives: (values.objectives ?? "").trim(),
      segment: values.segment ? Number(values.segment) : null,
      start_at: values.start_at ? new Date(values.start_at).toISOString() : null,
      end_at: values.end_at ? new Date(values.end_at).toISOString() : null,
    });
  };

  return (
    <form onSubmit={handleSubmit(submit)} className="space-y-6" noValidate>
      {serverError && (
        <InlineAlert tone="error" title="Campaign could not be saved">
          {serverError}
        </InlineAlert>
      )}

      <div className="rounded-lg border border-[#E3E1F1] bg-white shadow-xs">
        <div className="border-b border-[#E3E1F1]/70 p-5">
          <h2 className="text-base font-semibold tracking-tight text-[#0F1222]">
            Campaign details
          </h2>
          <p className="mt-1 text-xs text-[#5B607A]">
            Basic information, objectives and the target audience segment.
          </p>
        </div>

        <div className="space-y-4 p-5">
          <FormField
            label="Campaign title"
            htmlFor="campaign-title"
            required
            error={errors.title?.message}
          >
            <input
              id="campaign-title"
              type="text"
              maxLength={200}
              placeholder="e.g. Clean Water Awareness Drive"
              {...register("title")}
              disabled={disabled || isSubmitting}
              className={inputClasses(Boolean(errors.title))}
            />
          </FormField>

          <FormField
            label="Description"
            htmlFor="campaign-description"
            error={errors.description?.message}
            hint="Optional. What is this campaign about?"
          >
            <textarea
              id="campaign-description"
              rows={3}
              maxLength={1000}
              placeholder="Short summary for reviewers…"
              {...register("description")}
              disabled={disabled || isSubmitting}
              className={inputClasses(Boolean(errors.description))}
            />
          </FormField>

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              label="Category"
              htmlFor="campaign-category"
              required
              error={errors.category?.message}
            >
              <SelectField
                id="campaign-category"
                placeholder="Select category"
                options={CAMPAIGN_CATEGORIES}
                {...register("category")}
                disabled={disabled || isSubmitting}
                hasError={Boolean(errors.category)}
              />
            </FormField>

            <FormField
              label="Target segment"
              htmlFor="campaign-segment"
              required
              error={
                errors.segment?.message ||
                (segmentsError
                  ? "Segments could not be loaded. Try again."
                  : undefined)
              }
              hint={
                segmentsLoading
                  ? "Loading active segments…"
                  : "Only active segments can be targeted."
              }
            >
              <SelectField
                id="campaign-segment"
                placeholder={
                  segmentsLoading ? "Loading segments…" : "Select a segment"
                }
                options={segmentOptions}
                {...register("segment")}
                disabled={disabled || isSubmitting || segmentsLoading}
                hasError={Boolean(errors.segment)}
              />
            </FormField>
          </div>

          <FormField
            label="Objectives"
            htmlFor="campaign-objectives"
            error={errors.objectives?.message}
            hint="Required before submitting for approval. Max 2,000 characters."
          >
            <textarea
              id="campaign-objectives"
              rows={3}
              maxLength={2000}
              placeholder="e.g. Reach 80% of target villages in 30 days"
              {...register("objectives")}
              disabled={disabled || isSubmitting}
              className={inputClasses(Boolean(errors.objectives))}
            />
          </FormField>
        </div>
      </div>

      <div className="rounded-lg border border-[#E3E1F1] bg-white shadow-xs">
        <div className="border-b border-[#E3E1F1]/70 p-5">
          <h2 className="text-base font-semibold tracking-tight text-[#0F1222]">
            Schedule
          </h2>
          <p className="mt-1 text-xs text-[#5B607A]">
            Times are entered in your local (IST) timezone. The start must be in
            the future at submission.
          </p>
        </div>
        <div className="grid gap-4 p-5 sm:grid-cols-2">
          <FormField
            label="Start date/time"
            htmlFor="campaign-start-at"
            error={errors.start_at?.message}
          >
            <input
              id="campaign-start-at"
              type="datetime-local"
              {...register("start_at")}
              disabled={disabled || isSubmitting}
              className={inputClasses(Boolean(errors.start_at))}
            />
          </FormField>
          <FormField
            label="End date/time"
            htmlFor="campaign-end-at"
            error={errors.end_at?.message}
          >
            <input
              id="campaign-end-at"
              type="datetime-local"
              {...register("end_at")}
              disabled={disabled || isSubmitting}
              className={inputClasses(Boolean(errors.end_at))}
            />
          </FormField>
        </div>
      </div>

      <div className="flex flex-col-reverse gap-2.5 rounded-lg border border-[#E3E1F1] bg-white p-4 shadow-xs sm:flex-row sm:items-center sm:justify-between">
        <p className="text-[11px] text-[#5B607A]">
          Message templates are managed in the Day 5 templates module. At least
          one linked template is required before approval.
        </p>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onCancel}
            disabled={isSubmitting}
            className="inline-flex items-center justify-center rounded-md border border-[#E3E1F1] bg-white px-4 py-2.5 text-sm font-semibold text-[#0F1222] transition-colors hover:bg-[#F4F3FB] disabled:opacity-40"
          >
            Cancel
          </button>
          <Button
            type="submit"
            variant="primary"
            isLoading={isSubmitting}
            disabled={disabled || isSubmitting}
          >
            {submitLabel}
          </Button>
        </div>
      </div>
    </form>
  );
}

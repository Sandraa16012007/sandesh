"use client";

import React, { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useParams, useRouter } from "next/navigation";

import { AppShell } from "@/components/layout/app-shell";
import { AuthGate } from "@/components/auth/AuthGate";
import { Can } from "@/components/auth";
import { CheckIcon, LoaderIcon } from "@/components/icons";
import { Button } from "@/components/ui/button";
import { parseApiError, type ParsedApiError } from "@/lib/api-error";
import { useIsReadOnly } from "@/hooks";
import type { Resolver } from "react-hook-form";
import { updateSegmentApi } from "@/api/segments";
import { listDistrictsApi } from "@/api/audience";
import { useAudienceMasters } from "@/features/audience/hooks";
import { inputClasses } from "@/features/users/components/form-controls";
import {
  segmentFormSchema,
  type SegmentFormData,
} from "@/features/segments/schemas";
import type { SegmentFilters, SegmentRules } from "@/types/segments";
import { RuleEditor } from "@/features/segments/components/rule-editor";
import { SegmentPreviewPanel } from "@/features/segments/components/segment-preview-panel";
import { InlineAlert } from "@/features/users/components/inline-alert";
import { useSegment, useSegmentPreview } from "@/features/segments/hooks";
import { ELIGIBILITY_NOTE } from "@/features/segments/constants";

const EMPTY_FILTERS: SegmentFilters = {};

export default function EditSegmentPage() {
  const { id } = useParams();
  const segmentId = id ? Number(id) : NaN;
  const router = useRouter();
  const isReadOnly = useIsReadOnly("segments");

  const { segment, isLoading: segmentLoading, error: segmentError } = useSegment(
    segmentId || null
  );

  const { masters, isLoading: mastersLoading } = useAudienceMasters();

  const [allDistricts, setAllDistricts] = useState<
    { id: number; name: string; state_id: number }[]
  >([]);

  const resolver: Resolver<SegmentFormData> =
    zodResolver(segmentFormSchema) as unknown as Resolver<SegmentFormData>;

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<SegmentFormData>({
    resolver,
    defaultValues: {
      name: "",
      description: "",
      rules: { version: 1, filters: {} },
    },
  });

  // When segment data is loaded, populate the form
  useEffect(() => {
    if (segment) {
      reset({
        name: segment.name || "",
        description: segment.description || "",
        rules: segment.rules || { version: 1, filters: {} },
      });
    }
  }, [segment, reset]);

  const rules = (watch("rules") ?? {
    version: 1,
    filters: {},
  }) as { version: number; filters: SegmentFilters };
  const filters = rules.filters ?? EMPTY_FILTERS;

  // Re-fetch districts for the selected states
  useEffect(() => {
    const ids = (filters.state_ids ?? []).filter(Boolean);
    if (ids.length === 0) {
      setAllDistricts([]);
      return;
    }
    (async () => {
      try {
        const fetched = await Promise.all(ids.map((id) => listDistrictsApi(id)));
        setAllDistricts(fetched.flat());
      } catch {
        setAllDistricts([]);
      }
    })();
  }, [JSON.stringify(filters.state_ids)]);

  const { preview, isLoading: previewLoading, error: previewError } =
    useSegmentPreview({ version: 1, filters } as SegmentRules);

  const [serverError, setServerError] = useState<ParsedApiError | null>(null);

  const onSubmit = async (data: SegmentFormData) => {
    setServerError(null);
    try {
      const rawFilters = (data.rules?.filters ?? {}) as Record<string, unknown>;
      const cleanedFilters: Record<string, unknown> = {};
      for (const [k, v] of Object.entries(rawFilters)) {
        if (v !== undefined && v !== null && v !== "") {
          if (Array.isArray(v) && v.length === 0) continue;
          cleanedFilters[k] = v;
        }
      }

      await updateSegmentApi(segmentId, {
        name: data.name.trim(),
        description: (data.description || "").trim(),
        rules: {
          version: 1,
          filters: cleanedFilters,
        } as SegmentRules,
      });

      router.push(`/segments/${segmentId}`);
      router.refresh();
    } catch (err) {
      setServerError(parseApiError(err));
    }
  };

  return (
    <AuthGate permission="segments.write">
      <AppShell
        title={segment ? `Edit ${segment.name}` : "Edit segment"}
        breadcrumb={`Workspace / Segments / ${segment?.name ?? "Edit"}`}
      >
        <div className="space-y-6 pb-12">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-[#0F1222]">
                Edit Segment
              </h1>
              <p className="mt-1 text-sm text-[#5B607A]">
                Modify filter rules and see the matching audience count updated live.
              </p>
            </div>
          </div>

          {segmentError && (
            <InlineAlert tone="error" title="Could not load segment">
              {segmentError.message}
            </InlineAlert>
          )}

          {serverError && (
            <InlineAlert tone="error" title="Segment could not be saved">
              {serverError.message}
            </InlineAlert>
          )}

          {segmentLoading ? (
            <div className="flex flex-col items-center justify-center py-20">
              <LoaderIcon size={24} className="animate-spin text-[#6D4FD3]" />
              <p className="mt-2 text-xs text-[#5B607A]">Loading segment details…</p>
            </div>
          ) : (
            <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
              <div className="grid gap-6 lg:grid-cols-4">
                {/* Left: form + rule editor */}
                <div className="lg:col-span-3 space-y-6">
                  <div className="rounded-lg border border-[#E3E1F1] bg-white shadow-xs">
                    <div className="border-b border-[#E3E1F1]/70 p-5">
                      <h2 className="text-sm font-semibold uppercase tracking-wider text-[#5B607A]">
                        Basic Information
                      </h2>
                    </div>
                    <div className="p-5 space-y-4">
                      <div className="space-y-1.5">
                        <label
                          htmlFor="seg-name"
                          className="block text-xs sm:text-sm font-semibold text-[#0F1222]"
                        >
                          Segment name <span className="text-rose-500">*</span>
                        </label>
                        <div className="relative">
                          <input
                            id="seg-name"
                            type="text"
                            placeholder="e.g. Pune Hindi-speaking Senior Citizens"
                            {...register("name")}
                            disabled={isReadOnly || isSubmitting}
                            className={`
                              w-full px-3.5 py-2.5 rounded-md border bg-white text-sm text-[#0F1222] placeholder:text-[#9EA2B8]
                              transition-colors
                              focus:outline-none focus:ring-2 focus:ring-[#6D4FD3]/20 focus:border-[#6D4FD3]
                              ${inputClasses(Boolean(errors.name))}
                            `}
                          />
                          {errors.name && (
                            <p
                              className="text-xs text-rose-600 font-medium mt-1"
                              role="alert"
                            >
                              {errors.name.message}
                            </p>
                          )}
                        </div>
                      </div>
                      <div className="space-y-1.5">
                        <label
                          htmlFor="seg-description"
                          className="block text-xs sm:text-sm font-semibold text-[#0F1222]"
                        >
                          Description
                        </label>
                        <textarea
                          id="seg-description"
                          placeholder="What is this segment for?"
                          {...register("description")}
                          disabled={isReadOnly || isSubmitting}
                          rows={3}
                          className="w-full px-3.5 py-2.5 rounded-md border bg-white text-sm text-[#0F1222] placeholder:text-[#9EA2B8] transition-colors focus:outline-none focus:ring-2 focus:ring-[#6D4FD3]/20 focus:border-[#6D4FD3] border-[#E3E1F1]"
                        />
                        {errors.description && (
                          <p
                            className="text-xs text-rose-600 font-medium mt-1"
                            role="alert"
                          >
                            {errors.description.message}
                          </p>
                        )}
                      </div>
                    </div>
                  </div>

                  <RuleEditor
                    rules={filters}
                    onChange={(nextFilters) => {
                      setValue(
                        "rules",
                        { version: 1, filters: nextFilters },
                        { shouldValidate: true }
                      );
                    }}
                    languages={masters.languages}
                    states={masters.states}
                    occupations={masters.occupations}
                    departments={masters.departments}
                    districts={allDistricts}
                    isLoading={mastersLoading}
                    disabled={isReadOnly || isSubmitting}
                  />
                </div>

                {/* Right: preview panel */}
                <div className="lg:col-span-1">
                  <SegmentPreviewPanel
                    preview={preview}
                    isLoading={previewLoading}
                  />
                  {previewError && (
                    <div className="mt-3">
                      <InlineAlert tone="error" title="Preview unavailable">
                        {previewError.message}
                      </InlineAlert>
                    </div>
                  )}
                </div>
              </div>

              <div className="flex flex-col-reverse gap-2.5 rounded-lg border border-[#E3E1F1] bg-white p-4 shadow-xs sm:flex-row sm:items-center sm:justify-end">
                <p className="text-xs text-[#5B607A]">{ELIGIBILITY_NOTE}</p>
                <button
                  type="button"
                  onClick={() => router.push(`/segments/${segmentId}`)}
                  disabled={isSubmitting}
                  className="inline-flex items-center justify-center rounded-md border border-[#E3E1F1] bg-white px-4 py-2.5 text-sm font-semibold text-[#0F1222] transition-colors hover:bg-[#F4F3FB] disabled:opacity-40"
                >
                  Cancel
                </button>
                <Can permission="segments.write">
                  <Button
                    type="submit"
                    variant="primary"
                    isLoading={isSubmitting}
                    disabled={isReadOnly || isSubmitting || mastersLoading}
                  >
                    <CheckIcon size={17} strokeWidth={2.4} />
                    Save Changes
                  </Button>
                </Can>
              </div>
            </form>
          )}
        </div>
      </AppShell>
    </AuthGate>
  );
}


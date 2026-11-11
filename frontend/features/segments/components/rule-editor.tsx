"use client";

import React, { useCallback, useMemo } from "react";

import { MultiSelect } from "./multi-select";
import { inputClasses } from "@/features/users/components/form-controls";
import type { Department, Language, Occupation, State } from "@/types/audience";
import type { SegmentFilters } from "@/types/segments";

type DistrictOption = { id: number; name: string; state_id: number };

function NumberField({
  label,
  value,
  onChange,
  htmlFor,
  hint,
  disabled,
  error,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  htmlFor: string;
  hint?: string;
  disabled?: boolean;
  error?: string | null;
}) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={htmlFor} className="block text-xs sm:text-sm font-semibold text-[#0F1222]">
        {label}
      </label>
      <input
        id={htmlFor}
        type="number"
        min="0"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        disabled={disabled}
        className={inputClasses(Boolean(error))}
      />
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

interface RuleEditorProps {
  rules: SegmentFilters;
  onChange: (filters: SegmentFilters) => void;
  languages: Language[];
  states: State[];
  occupations: Occupation[];
  departments: Department[];
  districts: DistrictOption[];
  isLoading?: boolean;
  disabled?: boolean;
}

export function RuleEditor({
  rules,
  onChange,
  languages,
  states,
  occupations,
  departments,
  districts,
  isLoading = false,
  disabled = false,
}: RuleEditorProps) {
  const filters = rules ?? {};

  const setFilter = useCallback(
    (key: string, value: unknown) => {
      const next = { ...filters, [key]: value } as SegmentFilters;
      onChange(next);
    },
    [filters, onChange]
  );

  const updateAge = useCallback(
    (key: "age_min" | "age_max", raw: string) => {
      const value = raw === "" ? undefined : Number(raw);
      setFilter(key, value);
    },
    [setFilter]
  );

  const stateIds = ((filters.state_ids ?? []) as number[]).map(String);
  const districtsForStates = useMemo(() => {
    if (stateIds.length === 0) return [];
    return districts.filter((d) => stateIds.includes(String(d.state_id)));
  }, [districts, stateIds]);

  const cities = ((filters.cities ?? []) as string[]).map(String);
  const toggleCity = useCallback(
    (city: string) => {
      const current = (filters.cities ?? []) as string[];
      const next = current.includes(city)
        ? current.filter((c) => c !== city)
        : [...current, city];
      setFilter("cities", next);
    },
    [filters, setFilter]
  );

  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {/* --- Demographics --- */}
      <section className="col-span-full rounded-lg border border-[#E3E1F1] bg-white shadow-xs">
        <div className="border-b border-[#E3E1F1]/70 p-3">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-[#5B607A]">
            Demographics
          </h2>
        </div>
        <div className="p-3 grid gap-3 sm:grid-cols-4">
          <div className="max-w-xs">
            <NumberField
              label="Minimum age"
              value={String(filters.age_min ?? "")}
              onChange={(v) => updateAge("age_min", v)}
              htmlFor="seg-age-min"
              hint="Members younger than this are excluded."
              disabled={disabled}
            />
          </div>
          <div className="max-w-xs">
            <NumberField
              label="Maximum age"
              value={String(filters.age_max ?? "")}
              onChange={(v) => updateAge("age_max", v)}
              htmlFor="seg-age-max"
              hint="Members older than this are excluded."
              disabled={disabled}
            />
          </div>
          <div className="sm:col-span-2">
            <MultiSelect
              label="Gender"
              value={(filters.genders ?? []).map(String)}
              options={[
                { value: "MALE", label: "Male" },
                { value: "FEMALE", label: "Female" },
                { value: "OTHER", label: "Other" },
                { value: "PREFER_NOT_TO_SAY", label: "Prefer not to say" },
              ]}
              onChange={(values) =>
                setFilter("genders", values.map((v) => v as unknown))
              }
              placeholder="Select genders"
              disabled={disabled}
            />
          </div>
        </div>
      </section>

      {/* --- Location --- */}
      <section className="col-span-full rounded-lg border border-[#E3E1F1] bg-white shadow-xs">
        <div className="border-b border-[#E3E1F1]/70 p-3">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-[#5B607A]">
            Location
          </h2>
        </div>
        <div className="p-3 grid gap-3 sm:grid-cols-3">
          <div>
            <MultiSelect
              label="State / Union Territory"
              value={stateIds}
              options={states.map((s) => ({ value: String(s.id), label: s.name }))}
              onChange={(values) =>
                setFilter("state_ids", values.map((v) => Number(v)))
              }
              placeholder="Select states"
              disabled={disabled || isLoading}
            />
          </div>
          <div>
            <MultiSelect
              label="District"
              value={((filters.district_ids ?? []) as number[]).map(String)}
              options={districtsForStates.map((d) => ({
                value: String(d.id),
                label: d.name,
              }))}
              onChange={(values) =>
                setFilter("district_ids", values.map((v) => Number(v)))
              }
              placeholder="Select districts"
              disabled={disabled || isLoading || stateIds.length === 0}
            />
          </div>
          <div>
            <div className="space-y-2">
              <label className="block text-xs sm:text-sm font-semibold text-[#0F1222]">
                City / Town
              </label>
              <div className="flex flex-wrap gap-1.5 min-h-[34px]">
                {cities.map((city) => (
                  <span
                    key={city}
                    className="inline-flex items-center gap-1.5 rounded-md border border-[#E3E1F1] bg-[#F4F3FB] px-2.5 py-1.5 text-xs text-[#0F1222]"
                  >
                    {city}
                    <button
                      type="button"
                      onClick={() => toggleCity(city)}
                      disabled={disabled}
                      aria-label={`Remove ${city}`}
                      className="inline-flex items-center justify-center p-0 text-[#5B607A] hover:text-rose-600 transition-colors disabled:opacity-40"
                    >
                      <span className="sr-only">Remove</span>
                      <span aria-hidden="true">×</span>
                    </button>
                  </span>
                ))}
                {!disabled && (
                  <input
                    type="text"
                    placeholder="Add a city…"
                    onChange={(event) => {
                      const city = event.target.value.trim();
                      if (city && !cities.includes(city)) {
                        toggleCity(city);
                        event.target.value = "";
                      }
                    }}
                    onKeyDown={(event) => {
                      if (event.key === "Enter") {
                        event.preventDefault();
                        const city = event.currentTarget.value.trim();
                        if (city && !cities.includes(city)) {
                          toggleCity(city);
                          event.currentTarget.value = "";
                        }
                      }
                    }}
                    className="w-full min-w-[180px] px-3 py-3 rounded-md border border-[#E3E1F1] bg-white text-sm text-[#0F1222] focus:outline-none focus:ring-2 focus:ring-[#6D4FD3]/20"
                  />
                )}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* --- Language --- */}
      <section className="rounded-lg border border-[#E3E1F1] bg-white shadow-xs">
        <div className="border-b border-[#E3E1F1]/70 p-3">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-[#5B607A]">
            Language
          </h2>
        </div>
        <div className="p-3">
          <MultiSelect
            label="Preferred language"
            value={(filters.languages ?? []).map(String)}
            options={languages.map((l) => ({ value: l.code, label: l.name }))}
            onChange={(values) =>
              setFilter("languages", values as unknown as string[])
            }
            placeholder="Select languages"
            disabled={disabled || isLoading}
          />
        </div>
      </section>

      {/* --- Occupation --- */}
      <section className="rounded-lg border border-[#E3E1F1] bg-white shadow-xs">
        <div className="border-b border-[#E3E1F1]/70 p-3">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-[#5B607A]">
            Occupation
          </h2>
        </div>
        <div className="p-3">
          <MultiSelect
            label="Occupation"
            value={((filters.occupation_ids ?? []) as number[]).map(String)}
            options={occupations.map((o) => ({ value: String(o.id), label: o.name }))}
            onChange={(values) =>
              setFilter("occupation_ids", values.map((v) => Number(v)))
            }
            placeholder="Select occupations"
            disabled={disabled || isLoading}
          />
        </div>
      </section>

      {/* --- Department --- */}
      <section className="rounded-lg border border-[#E3E1F1] bg-white shadow-xs">
        <div className="border-b border-[#E3E1F1]/70 p-3">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-[#5B607A]">
            Department
          </h2>
        </div>
        <div className="p-3 space-y-3">
          <MultiSelect
            label="Department"
            value={((filters.department_ids ?? []) as number[]).map(String)}
            options={departments.map((d) => ({ value: String(d.id), label: d.name }))}
            onChange={(values) =>
              setFilter("department_ids", values.map((v) => Number(v)))
            }
            placeholder="Select departments"
            disabled={disabled || isLoading}
          />
          <label className="flex cursor-pointer items-start gap-3">
            <input
              type="checkbox"
              checked={Boolean(filters.include_sub_departments)}
              onChange={(event) =>
                setFilter("include_sub_departments", event.target.checked)
              }
              disabled={disabled}
              className="mt-0.5 h-4 w-4 rounded border-[#C3C0D6] text-[#6D4FD3] focus:ring-[#6D4FD3]"
            />
            <span>
              <span className="block text-xs sm:text-sm font-semibold text-[#0F1222]">
                Include sub-departments
              </span>
              <span className="block text-[11px] text-[#5B607A]">
                Match members of the selected departments and their nested
                sub-departments.
              </span>
            </span>
          </label>
        </div>
      </section>

      {/* --- Engagement (placeholder) --- */}
      <section className="rounded-lg border border-[#E3E1F1] bg-[#F4F3FB] shadow-xs">
        <div className="border-b border-[#E3E1F1]/70 p-3">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-[#5B607A]">
            Engagement
          </h2>
        </div>
        <div className="p-3">
          <p className="text-xs text-[#5B607A]">
            Engagement filtering is reserved for Milestone 3, when engagement
            scores and last-engaged timestamps are populated. The control is
            intentionally disabled.
          </p>
          <fieldset className="mt-3 disabled:opacity-50" disabled>
            <legend className="text-[11px] font-semibold text-[#5B607A] mb-2">
              Engagement score range
            </legend>
            <div className="grid gap-2 sm:grid-cols-2">
              <NumberField
                label="Min score"
                value=""
                onChange={() => {}}
                htmlFor="seg-eng-min"
                disabled
              />
              <NumberField
                label="Max score"
                value=""
                onChange={() => {}}
                htmlFor="seg-eng-max"
                disabled
              />
            </div>
          </fieldset>
        </div>
      </section>
    </div>
  );
}

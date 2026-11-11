"use client";

import React from "react";
import { FilterIcon, SearchIcon } from "@/components/icons";
import { inputClasses, SelectField } from "@/features/users/components/form-controls";
import type { AudienceMasters } from "../hooks/useAudienceMasters";
import {
  AUDIENCE_GENDER_OPTIONS,
  AUDIENCE_OPT_OUT_OPTIONS,
  AUDIENCE_STATUS_OPTIONS,
} from "../constants";

export interface AudienceFilterValue {
  search: string;
  gender: string;
  language: string;
  state: string;
  district: string;
  occupation: string;
  department: string;
  status: string;
  optOut: string;
  ageMin: string;
  ageMax: string;
}

export interface AudienceFiltersProps {
  value: AudienceFilterValue;
  onChange: (patch: Partial<AudienceFilterValue>) => void;
  onClear: () => void;
  masters: AudienceMasters;
  districts: Array<{ id: number; name: string }>;
  isRefreshing?: boolean;
}

export function AudienceFilters({
  value,
  onChange,
  onClear,
  masters,
  districts,
  isRefreshing = false,
}: AudienceFiltersProps) {
  const hasFilters = Boolean(
    value.search ||
      value.gender ||
      value.language ||
      value.state ||
      value.district ||
      value.occupation ||
      value.department ||
      value.status ||
      value.optOut ||
      value.ageMin ||
      value.ageMax
  );

  return (
    <div className="border-b border-[#E3E1F1]/70 bg-white p-4 sm:p-5">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#5B607A]">
          <FilterIcon size={14} className="text-[#6D4FD3]" />
          Filters
          {isRefreshing && (
            <span className="text-[10px] font-medium normal-case tracking-normal text-[#9EA2B8]">
              Updating…
            </span>
          )}
        </div>
        <button
          type="button"
          onClick={onClear}
          disabled={!hasFilters}
          className="text-xs font-semibold text-[#6D4FD3] underline-offset-4 transition-colors hover:text-[#5B3FBD] hover:underline disabled:cursor-not-allowed disabled:text-[#9EA2B8] disabled:no-underline cursor-pointer"
        >
          Clear filters
        </button>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <div className="relative sm:col-span-2 xl:col-span-2">
          <SearchIcon
            size={16}
            className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-[#9EA2B8]"
          />
          <input
            type="search"
            value={value.search}
            onChange={(event) => onChange({ search: event.target.value })}
            placeholder="Search by name, email or phone..."
            aria-label="Search audience"
            className={`${inputClasses(false)} pl-10`}
          />
        </div>

        <SelectField
          aria-label="Filter by gender"
          value={value.gender}
          onChange={(event) => onChange({ gender: event.target.value })}
          placeholder="All genders"
          options={AUDIENCE_GENDER_OPTIONS}
        />

        <SelectField
          aria-label="Filter by language"
          value={value.language}
          onChange={(event) => onChange({ language: event.target.value })}
          placeholder="All languages"
          options={masters.languages.map((language) => ({
            value: language.code,
            label: language.name,
          }))}
        />

        <SelectField
          aria-label="Filter by state"
          value={value.state}
          onChange={(event) => onChange({ state: event.target.value, district: "" })}
          placeholder="All states"
          options={masters.states.map((state) => ({
            value: String(state.id),
            label: state.name,
          }))}
        />

        <SelectField
          aria-label="Filter by district"
          value={value.district}
          onChange={(event) => onChange({ district: event.target.value })}
          placeholder={value.state ? "All districts" : "Select a state first"}
          disabled={!value.state}
          options={districts.map((district) => ({
            value: String(district.id),
            label: district.name,
          }))}
        />

        <SelectField
          aria-label="Filter by occupation"
          value={value.occupation}
          onChange={(event) => onChange({ occupation: event.target.value })}
          placeholder="All occupations"
          options={masters.occupations.map((occupation) => ({
            value: String(occupation.id),
            label: occupation.name,
          }))}
        />

        <SelectField
          aria-label="Filter by department"
          value={value.department}
          onChange={(event) => onChange({ department: event.target.value })}
          placeholder="All departments"
          options={masters.departments.map((department) => ({
            value: String(department.id),
            label: department.name,
          }))}
        />

        <SelectField
          aria-label="Filter by account status"
          value={value.status}
          onChange={(event) => onChange({ status: event.target.value })}
          options={AUDIENCE_STATUS_OPTIONS}
        />

        <SelectField
          aria-label="Filter by opt-out status"
          value={value.optOut}
          onChange={(event) => onChange({ optOut: event.target.value })}
          options={AUDIENCE_OPT_OUT_OPTIONS}
        />

        <div className="flex items-center gap-2">
          <input
            type="number"
            min={0}
            max={120}
            inputMode="numeric"
            value={value.ageMin}
            onChange={(event) => onChange({ ageMin: event.target.value })}
            placeholder="Min age"
            aria-label="Minimum age"
            className={inputClasses(false)}
          />
          <span className="text-xs text-[#9EA2B8]">–</span>
          <input
            type="number"
            min={0}
            max={120}
            inputMode="numeric"
            value={value.ageMax}
            onChange={(event) => onChange({ ageMax: event.target.value })}
            placeholder="Max age"
            aria-label="Maximum age"
            className={inputClasses(false)}
          />
        </div>
      </div>
    </div>
  );
}

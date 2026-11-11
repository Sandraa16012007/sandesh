"use client";

import { useEffect, useState } from "react";
import {
  listDepartmentsApi,
  listDistrictsApi,
  listLanguagesApi,
  listOccupationsApi,
  listStatesApi,
} from "@/api/audience";
import type {
  Department,
  District,
  Language,
  Occupation,
  State,
} from "@/types/audience";

export interface AudienceMasters {
  languages: Language[];
  states: State[];
  occupations: Occupation[];
  departments: Department[];
}

const EMPTY: AudienceMasters = {
  languages: [],
  states: [],
  occupations: [],
  departments: [],
};

/** Loads all selector data for the audience form and filters. */
export function useAudienceMasters() {
  const [masters, setMasters] = useState<AudienceMasters>(EMPTY);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let isActive = true;

    Promise.all([
      listLanguagesApi(),
      listStatesApi(),
      listOccupationsApi(),
      listDepartmentsApi(),
    ])
      .then(([languages, states, occupations, departments]) => {
        if (!isActive) return;
        setMasters({ languages, states, occupations, departments });
      })
      .catch(() => {
        if (!isActive) return;
        setMasters(EMPTY);
      })
      .finally(() => {
        if (isActive) setIsLoading(false);
      });

    return () => {
      isActive = false;
    };
  }, []);

  return { masters, isLoading };
}

/** Loads the districts of the selected state (dependent selector). */
export function useDistricts(stateId: string | number | null | undefined) {
  const key = stateId ? String(stateId) : "";
  const [result, setResult] = useState<{ key: string; districts: District[] } | null>(
    null
  );

  useEffect(() => {
    if (!key) return;
    let isActive = true;

    listDistrictsApi(key)
      .then((data) => {
        if (isActive) setResult({ key, districts: data });
      })
      .catch(() => {
        if (isActive) setResult({ key, districts: [] });
      });

    return () => {
      isActive = false;
    };
  }, [key]);

  const districts = key && result?.key === key ? result.districts : [];
  const isLoading = Boolean(key) && result?.key !== key;

  return { districts, isLoading };
}

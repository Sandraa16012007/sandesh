"use client";

import React, { useMemo, useState } from "react";

import { AuthGate } from "@/components/auth/AuthGate";
import { useDebouncedValue, useIsReadOnly } from "@/hooks";
import { useAppSelector } from "@/lib/store";
import { useSegments } from "@/features/segments/hooks";
import { SegmentTable } from "@/features/segments/components/segment-table";
import type { SegmentParams } from "@/types/segments";

export default function SegmentsPage() {
  const user = useAppSelector((state) => state.auth.user);
  const isReadOnly = useIsReadOnly("segments");
  const canWrite = Boolean(user?.permissions?.includes("segments.write"));

  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [search, setSearch] = useState("");
  const [tab, setTab] = useState<"active" | "archived">("active");

  const debouncedSearch = useDebouncedValue(search, 400);

  const params = useMemo<SegmentParams>(() => {
    const next: SegmentParams = { page, page_size: pageSize };
    if (debouncedSearch.trim()) next.search = debouncedSearch.trim();
    next.is_active = tab === "active";
    return next;
  }, [page, pageSize, debouncedSearch, tab]);

  const { data, isLoading, isRefreshing, error, refresh } = useSegments(params);

  const segments = useMemo(() => data?.results ?? [], [data]);
  const count = data?.count ?? 0;

  return (
    <AuthGate permission="segments.view">
      <SegmentTable
        segments={segments}
        count={count}
        page={page}
        pageSize={pageSize}
        isLoading={isLoading}
        isRefreshing={isRefreshing}
        error={error}
        onPageChange={setPage}
        onPageSizeChange={(size) => {
          setPageSize(size);
          setPage(1);
        }}
        onRefresh={refresh}
        isReadOnly={isReadOnly}
        canWrite={canWrite}
        tab={tab}
        onTabChange={(nextTab) => {
          setTab(nextTab);
          setPage(1);
        }}
        search={search}
        onSearchChange={(nextSearch) => {
          setSearch(nextSearch);
          setPage(1);
        }}
      />
    </AuthGate>
  );
}

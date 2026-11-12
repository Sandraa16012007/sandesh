"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";

import { AppShell } from "@/components/layout/app-shell";
import { Can } from "@/components/auth";
import { PlusIcon, RefreshIcon, XCircleIcon } from "@/components/icons";
import { parseApiError, type ParsedApiError } from "@/lib/api-error";
import { useAppSelector } from "@/lib/store";
import { useIsReadOnly } from "@/hooks";
import {
  deleteSegmentApi,
  duplicateSegmentApi,
  recountSegmentApi,
  updateSegmentApi,
} from "@/api/segments";
import { listSegmentMembersApi } from "@/api/segments";
import type { PaginatedAudience } from "@/types/audience";
import { ConfirmActionDialog } from "@/features/users/components/confirm-action-dialog";
import { InlineAlert } from "@/features/users/components/inline-alert";
import { Pagination } from "@/features/users/components/pagination";
import { useSegment } from "@/features/segments/hooks";
import { ELIGIBILITY_NOTE } from "@/features/segments/constants";

// This route fetches per-segment data client-side and cannot be statically
// prerendered at build time.
export const dynamic = "force-dynamic";

export default function SegmentDetailPage() {
  const { id } = useParams();
  const router = useRouter();
  const segmentId = id ? Number(id) : NaN;
  const isReadOnly = useIsReadOnly("segments");

  const { segment, isLoading, error, refresh } = useSegment(
    segmentId ?? null
  );

  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [members, setMembers] = useState<PaginatedAudience | null>(null);
  const [membersLoading, setMembersLoading] = useState(false);
  const [membersError, setMembersError] = useState<ParsedApiError | null>(null);
  const [openArchive, setOpenArchive] = useState(false);
  const [openDelete, setOpenDelete] = useState(false);
  const [serverError, setServerError] = useState<ParsedApiError | null>(null);

  useEffect(() => {
    let isActive = true;
    if (!segmentId) return;

    const fetchMembers = async () => {
      setMembersLoading(true);
      try {
        const data = await listSegmentMembersApi(segmentId, {
          page,
          page_size: pageSize,
        });
        if (isActive) {
          setMembers(data);
          setMembersError(null);
        }
      } catch (err) {
        if (isActive) setMembersError(parseApiError(err));
      } finally {
        if (isActive) setMembersLoading(false);
      }
    };

    fetchMembers();

    return () => {
      isActive = false;
    };
  }, [segmentId, page, pageSize]);

  const refetchMembers = useCallback(async () => {
    if (!segmentId) return;
    setMembersLoading(true);
    try {
      const data = await listSegmentMembersApi(segmentId, {
        page,
        page_size: pageSize,
      });
      setMembers(data);
      setMembersError(null);
    } catch (err) {
      setMembersError(parseApiError(err));
    } finally {
      setMembersLoading(false);
    }
  }, [segmentId, page, pageSize]);

  const handleArchive = useCallback(async () => {
    if (!segment) return;
    setServerError(null);
    try {
      await updateSegmentApi(segment.id, { is_active: !segment.is_active });
      setOpenArchive(false);
      refresh();
      refetchMembers();
    } catch (err) {
      setServerError(parseApiError(err));
    }
  }, [segment, refresh, refetchMembers]);

  const handleDelete = useCallback(async () => {
    if (!segmentId) return;
    setServerError(null);
    try {
      await deleteSegmentApi(segmentId);
      setOpenDelete(false);
      router.push("/segments");
      router.refresh();
    } catch (err) {
      setServerError(parseApiError(err));
    }
  }, [segmentId]);

  const handleDuplicate = useCallback(async () => {
    if (!segment) return;
    setServerError(null);
    try {
      const created = await duplicateSegmentApi(segment.id);
      router.push(`/segments/${created.id}`);
      router.refresh();
    } catch (err) {
      setServerError(parseApiError(err));
    }
  }, [segment]);

  const handleRecount = useCallback(async () => {
    if (!segmentId) return;
    setServerError(null);
    try {
      await recountSegmentApi(segmentId);
      refresh();
      refetchMembers();
    } catch (err) {
      setServerError(parseApiError(err));
    }
  }, [segmentId, refresh, refetchMembers]);

  return (
    <AppShell title={segment?.name ?? "Segment"} breadcrumb="Workspace / Segments">
      <div className="space-y-6 pb-12">
        {isLoading ? (
          <div className="flex flex-col items-center justify-center py-20">
            <div className="h-10 w-10 rounded-full bg-[#F0EEF8] animate-pulse mb-2" />
            <p className="text-xs text-[#5B607A]">Loading segment…</p>
          </div>
        ) : error ? (
          <div className="rounded-md border border-[#E3E1F1] bg-[#FAF9FD] p-4">
            <InlineAlert tone="error" title="Could not load segment">
              {error.message}
            </InlineAlert>
          </div>
        ) : segment ? (
          <>
            <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h1 className="text-2xl font-bold tracking-tight text-[#0F1222]">
                  {segment.name}
                </h1>
                {!segment.is_active && (
                  <span className="mt-1 inline-flex items-center gap-1 rounded-full border border-[#EBE8F7] bg-[#EBE8F7] px-2 py-0.5 text-[10px] font-semibold text-[#6D4FD3]">
                    Archived
                  </span>
                )}
                <p className="mt-1 text-sm text-[#5B607A]">
                  {segment.description || "No description."}
                </p>
              </div>

              <div className="flex shrink-0 flex-wrap items-center gap-2 self-start sm:self-auto">
                <Can permission="segments.write">
                  <Link
                    href={`/segments/${segment.id}/edit`}
                    className="inline-flex items-center gap-2 rounded-md bg-[#6D4FD3] px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-[#5B3FBD]"
                  >
                    Edit segment
                  </Link>
                </Can>
                <Can permission="segments.write">
                  <button
                    type="button"
                    onClick={handleRecount}
                    disabled={isReadOnly || !segment.is_active}
                    className="inline-flex items-center gap-2 rounded-md border border-[#E3E1F1] bg-white px-4 py-2.5 text-sm font-semibold text-[#0F1222] transition-colors hover:bg-[#F4F3FB] disabled:opacity-40"
                  >
                    <RefreshIcon size={16} strokeWidth={2.4} />
                    Recount
                  </button>
                </Can>
                <Can permission="segments.write">
                  <button
                    type="button"
                    onClick={handleDuplicate}
                    disabled={isReadOnly}
                    className="inline-flex items-center gap-2 rounded-md border border-[#E3E1F1] bg-white px-4 py-2.5 text-sm font-semibold text-[#0F1222] transition-colors hover:bg-[#F4F3FB] disabled:opacity-40"
                  >
                    <PlusIcon size={16} strokeWidth={2.4} />
                    Duplicate
                  </button>
                </Can>
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-3">
              <div className="rounded-md border border-[#E3E1F1] bg-white p-4">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-[#5B607A]">Last count</p>
                <p className="mt-1 text-2xl font-bold text-[#0F1222]">
                  {segment.last_count ?? "–"}
                </p>
                <p className="text-[11px] text-[#5B607A] mt-1">
                  {segment.last_count_at
                    ? new Date(segment.last_count_at).toLocaleString()
                    : "Never counted"}
                </p>
              </div>
              <div className="rounded-md border border-[#E3E1F1] bg-white p-4">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-[#5B607A]">Status</p>
                <p className="mt-1 text-xs font-semibold">
                  {segment.is_active ? "Active" : "Archived"}
                </p>
              </div>
              <div className="rounded-md border border-[#E3E1F1] bg-white p-4">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-[#5B607A]">Created by</p>
                <p className="mt-1 text-sm text-[#0F1222]">
                  {segment.created_by_name || "—"}
                </p>
              </div>
            </div>

            <div className="rounded-lg border border-[#E3E1F1] bg-white shadow-xs">
              <div className="border-b border-[#E3E1F1]/70 p-5">
                <h2 className="text-base font-semibold tracking-tight text-[#0F1222]">
                  Rules
                </h2>
                <p className="mt-1 text-sm text-[#5B607A]">
                  {segment.rules_summary ?? "All eligible recipients"}
                </p>
              </div>

              <div className="border-t border-[#E3E1F1]/60 p-5">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[#5B607A] mb-3">
                  Sample members
                </h3>
                {membersLoading ? (
                  <div className="flex flex-col items-center justify-center py-10">
                    <div className="h-8 w-8 rounded-full bg-[#F0EEF8] animate-pulse mb-2" />
                    <p className="text-xs text-[#5B607A]">Loading members…</p>
                  </div>
                ) : membersError ? (
                  <div className="flex flex-col items-center justify-center py-10 text-center">
                    <p className="text-xs text-rose-600">{membersError.message}</p>
                    <button
                      type="button"
                      onClick={refetchMembers}
                      className="mt-2 text-xs text-[#6D4FD3] underline underline-offset-4 hover:text-[#5B3FBD]"
                    >
                      Try again
                    </button>
                  </div>
                ) : !members || members.results.length === 0 ? (
                  <div className="flex flex-col items-center justify-center py-10 text-center">
                    <p className="text-xs text-[#5B607A]">No matching members.</p>
                  </div>
                ) : (
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="bg-[#FAF9FD]">
                        <th className="px-4 sm:px-6 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
                          Name
                        </th>
                        <th className="px-4 sm:px-6 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
                          Contact
                        </th>
                        <th className="px-4 sm:px-6 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
                          Language
                        </th>
                        <th className="px-4 sm:px-6 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
                          State
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#E3E1F1]/60">
                      {members.results.map((member) => (
                        <tr key={member.id}>
                          <td className="px-4 sm:px-6 py-3 text-[#0F1222] font-medium">
                            {member.full_name}
                          </td>
                          <td className="px-4 sm:px-6 py-3 text-[#0F1222]">
                            {member.email ?? member.phone ?? "—"}
                          </td>
                          <td className="px-4 sm:px-6 py-3 text-[#5B607A]">
                            {member.preferred_language?.name ?? "—"}
                          </td>
                          <td className="px-4 sm:px-6 py-3 text-[#5B607A]">
                            {member.state?.name ?? "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
                <Pagination
                  page={page}
                  pageSize={pageSize}
                  count={members ? members.count : 0}
                  pageSizeOptions={[10, 20, 50, 100]}
                  itemLabel="members"
                  onPageChange={setPage}
                  onPageSizeChange={(size) => {
                    setPageSize(size);
                    setPage(1);
                  }}
                  disabled={membersLoading}
                />
              </div>
            </div>

            <p className="text-[11px] text-[#5B607A]">
              {ELIGIBILITY_NOTE}
            </p>

            <div className="flex gap-3">
              <Can permission="segments.write">
                <button
                  type="button"
                  onClick={() => setOpenArchive(true)}
                  disabled={isReadOnly}
                  className="inline-flex items-center gap-2 rounded-md border border-[#E3E1F1] bg-white px-4 py-2.5 text-sm font-semibold text-[#0F1222] transition-colors hover:bg-rose-50 hover:text-rose-600 disabled:opacity-40"
                >
                  <XCircleIcon size={16} />
                  {!segment.is_active ? "Restore" : "Archive"}
                </button>
              </Can>
              <Can permission="segments.write">
                <button
                  type="button"
                  onClick={() => setOpenDelete(true)}
                  disabled={isReadOnly}
                  className="inline-flex items-center gap-2 rounded-md border border-[#E3E1F1] bg-white px-4 py-2.5 text-sm font-semibold text-[#0F1222] transition-colors hover:bg-rose-50 hover:text-rose-600 disabled:opacity-40"
                >
                  <XCircleIcon size={16} />
                  Delete
                </button>
              </Can>
            </div>

            {serverError && (
              <InlineAlert tone="error" title="Action could not be completed">
                {serverError.message}
              </InlineAlert>
            )}

            {openArchive && (
              <ConfirmActionDialog
                onClose={() => setOpenArchive(false)}
                title={
                  segment.is_active ? "Archive segment?" : "Restore segment?"
                }
                description={
                  segment.is_active
                    ? "Archived segments are hidden from the default list and cannot be selected for new campaigns."
                    : "Restoring makes the segment visible and selectable for campaigns again."
                }
                confirmLabel={segment.is_active ? "Archive" : "Restore"}
                cancelLabel="Cancel"
                variant="primary"
                onConfirm={handleArchive}
                onSuccess={() => {}}
              />
            )}
            {openDelete && (
              <ConfirmActionDialog
                onClose={() => setOpenDelete(false)}
                title="Delete segment?"
                description="This cannot be undone. The segment will be removed and can no longer be used by campaigns."
                confirmLabel="Delete"
                cancelLabel="Cancel"
                variant="danger"
                onConfirm={handleDelete}
                onSuccess={() => {}}
              />
            )}
          </>
        ) : null}
      </div>
    </AppShell>
  );
}

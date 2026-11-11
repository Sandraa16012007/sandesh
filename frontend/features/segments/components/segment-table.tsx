"use client";

import React, { useCallback, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { AppShell } from "@/components/layout/app-shell";
import { Can } from "@/components/auth";
import {
  LoaderIcon,
  MoreVerticalIcon,
  PlusIcon,
  XCircleIcon,
} from "@/components/icons";
import { parseApiError, type ParsedApiError } from "@/lib/api-error";
import type { Segment } from "@/types/segments";
import { ConfirmActionDialog } from "@/features/users/components/confirm-action-dialog";
import { Modal } from "@/features/users/components/modal";
import { InlineAlert } from "@/features/users/components/inline-alert";
import { Pagination } from "@/features/users/components/pagination";
import { useDebouncedValue } from "@/hooks";
import { deleteSegmentApi, updateSegmentApi } from "@/api/segments";
import { SEGMENT_PAGE_SIZE_OPTIONS, ELIGIBILITY_NOTE } from "../constants";

interface SegmentTableProps {
  segments: Segment[];
  count: number;
  page: number;
  pageSize: number;
  isLoading: boolean;
  isRefreshing: boolean;
  error: ParsedApiError | null;
  onPageChange: (page: number) => void;
  onPageSizeChange: (size: number) => void;
  onRefresh: () => void;
  isReadOnly: boolean;
  canWrite: boolean;
}

function formatDate(value: string | null): string {
  if (!value) return "—";
  return new Date(value).toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

function countBadge(count: number | null) {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[10px] font-semibold border-[#E3E1F1] bg-[#FAF9FD] text-[#5B607A]">
      {count === null ? "–" : count}
    </span>
  );
}

export function SegmentTable({
  segments,
  count,
  page,
  pageSize,
  isLoading,
  isRefreshing,
  error,
  onPageChange,
  onPageSizeChange,
  onRefresh,
  isReadOnly,
  canWrite,
}: SegmentTableProps) {
  const router = useRouter();
  const [openDeleteId, setOpenDeleteId] = useState<number | null>(null);
  const [openArchiveId, setOpenArchiveId] = useState<number | null>(null);
  const [serverError, setServerError] = useState<ParsedApiError | null>(null);

  const debouncedError = useDebouncedValue(error, 400);
  const canManage = Boolean(canWrite && !isReadOnly);

  const handleArchive = useCallback(
    async (id: number) => {
      setServerError(null);
      try {
        await updateSegmentApi(id, { is_active: false });
        setOpenArchiveId(null);
        onRefresh();
      } catch (err) {
        setServerError(parseApiError(err));
      }
    },
    [onRefresh]
  );

  const handleDelete = useCallback(
    async (id: number) => {
      setServerError(null);
      try {
        await deleteSegmentApi(id);
        setOpenDeleteId(null);
        router.refresh();
        onRefresh();
      } catch (err) {
        setServerError(parseApiError(err));
      }
    },
    [onRefresh, router]
  );

  return (
    <>
      <AppShell title="Segments" breadcrumb="Workspace / Segments">
        <div className="space-y-6 pb-12">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-[#0F1222]">
                Segments
              </h1>
              <p className="mt-1 text-sm text-[#5B607A]">
                Reusable dynamic audiences built from combined filters.
              </p>
            </div>

            <div className="flex shrink-0 flex-wrap items-center gap-2 self-start sm:self-auto">
              <Can permission="segments.write">
                <Link
                  href="/segments/new"
                  className="inline-flex items-center gap-2 rounded-xl bg-[#6D4FD3] px-4 py-2.5 text-sm font-semibold text-white transition-all duration-150 hover:bg-[#5B3FBD] active:scale-95"
                >
                  <PlusIcon size={17} strokeWidth={2.4} />
                  New segment
                </Link>
              </Can>
            </div>
          </div>

          {isReadOnly && (
            <div className="rounded-md border border-[#E9E2FB] bg-[#F5F3FF] px-4 py-3 text-xs text-[#6D4FD3]">
              You have read-only access. Contact details are masked for the
              Communication Team role.
            </div>
          )}

          {serverError && (
            <InlineAlert tone="error" title="Action could not be completed">
              {serverError.message}
            </InlineAlert>
          )}

          {debouncedError && (
            <InlineAlert tone="error" title="Could not load segments">
              {debouncedError.message}
            </InlineAlert>
          )}

          <div className="overflow-hidden rounded-lg border border-[#E3E1F1] bg-white shadow-xs">
            <table className="w-full text-sm border-b border-[#E3E1F1]/60">
              <thead>
                <tr className="bg-[#FAF9FD]">
                  <th className="px-4 sm:px-6 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
                    Name
                  </th>
                  <th className="px-4 sm:px-6 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
                    Description
                  </th>
                  <th className="px-4 sm:px-6 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
                    Last count
                  </th>
                  <th className="px-4 sm:px-6 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
                    Updated
                  </th>
                  <th className="px-4 sm:px-6 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E3E1F1]/60">
                {isLoading ? (
                  <tr>
                    <td colSpan={5} className="px-4 sm:px-6 py-12 text-center">
                      <div className="flex flex-col items-center gap-2">
                        <LoaderIcon size={24} className="animate-spin text-[#6D4FD3]" />
                        <p className="text-xs text-[#5B607A]">Loading segments…</p>
                      </div>
                    </td>
                  </tr>
                ) : segments.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="px-4 sm:px-6 py-12 text-center">
                      <div className="flex flex-col items-center gap-2">
                        <p className="text-sm font-semibold text-[#0F1222]">
                          No segments yet
                        </p>
                        <p className="text-xs text-[#5B607A] mt-1">
                          Build your first dynamic audience from combined
                          filters.
                        </p>
                        {canManage && (
                          <Link
                            href="/segments/new"
                            className="mt-2 inline-flex items-center gap-2 rounded-md border border-[#E3E1F1] bg-white px-4 py-2.5 text-sm font-semibold text-[#6D4FD3] transition-colors hover:bg-[#F4F3FB]"
                          >
                            <PlusIcon size={16} strokeWidth={2.4} />
                            Create segment
                          </Link>
                        )}
                      </div>
                    </td>
                  </tr>
                ) : (
                  segments.map((segment) => (
                    <tr key={segment.id} className="hover:bg-[#F4F3FB]/40 transition-colors">
                      <td className="px-4 sm:px-6 py-4 text-[#0F1222] font-medium">
                        <Link
                          href={`/segments/${segment.id}`}
                          className="transition-colors hover:text-[#6D4FD3]"
                        >
                          {segment.name}
                        </Link>
                        {!segment.is_active && (
                          <span className="ml-2 inline-flex items-center gap-1 rounded-full border border-[#EBE8F7] bg-[#EBE8F7] px-2 py-0.5 text-[9px] font-semibold text-[#6D4FD3]">
                            Archived
                          </span>
                        )}
                      </td>
                      <td className="px-4 sm:px-6 py-4 text-[#5B607A]">
                        {segment.description || "—"}
                      </td>
                      <td className="px-4 sm:px-6 py-4 text-[#0F1222]">
                        {countBadge(segment.last_count)}
                      </td>
                      <td className="px-4 sm:px-6 py-4 text-[#5B607A]">
                        {formatDate(segment.updated_at)}
                      </td>
                      <td className="px-4 sm:px-6 py-4 text-right">
                        <div className="flex items-center justify-end gap-2">
                          <Can permission="segments.view">
                            <Link
                              href={`/segments/${segment.id}`}
                              className="p-1.5 text-[#5B607A] hover:text-[#0F1222] hover:bg-[#F4F3FB] rounded-lg transition-colors"
                              title="View details"
                            >
                              <MoreVerticalIcon size={16} />
                            </Link>
                          </Can>
                          {canManage && (
                            <>
                              <button
                                type="button"
                                onClick={() => setOpenArchiveId(segment.id)}
                                disabled={!segment.is_active}
                                className="p-1.5 text-[#5B607A] hover:text-rose-600 hover:bg-rose-50 rounded-lg transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
                                title={!segment.is_active ? "Already archived" : "Archive segment"}
                              >
                                <XCircleIcon size={16} />
                              </button>
                              <Link
                                href={`/segments/${segment.id}`}
                                className="p-1.5 text-[#5B607A] hover:text-[#0F1222] hover:bg-[#F4F3FB] rounded-lg transition-colors"
                                title="Edit"
                              >
                                <MoreVerticalIcon size={16} />
                              </Link>
                            </>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>

            <Pagination
              page={page}
              pageSize={pageSize}
              count={count}
              pageSizeOptions={SEGMENT_PAGE_SIZE_OPTIONS}
              itemLabel="segments"
              onPageChange={onPageChange}
              onPageSizeChange={onPageSizeChange}
              disabled={isLoading || isRefreshing}
            />
          </div>

          <p className="text-[11px] text-[#5B607A]">
            {ELIGIBILITY_NOTE}
          </p>

          {openArchiveId != null && (
            <ConfirmActionDialog
              title="Archive segment?"
              description={
                "Archived segments are hidden from the default list and cannot be selected for new campaigns."
              }
              confirmLabel="Archive"
              cancelLabel="Cancel"
              variant="primary"
              onClose={() => setOpenArchiveId(null)}
              onConfirm={() => handleArchive(openArchiveId!)}
              onSuccess={() => {}}
            />
          )}
          {openDeleteId != null && (
            <ConfirmActionDialog
              title="Delete segment?"
              description={
                "This cannot be undone. The segment will be removed and can no longer be used by campaigns."
              }
              confirmLabel="Delete"
              cancelLabel="Cancel"
              variant="danger"
              onClose={() => setOpenDeleteId(null)}
              onConfirm={() => handleDelete(openDeleteId!)}
              onSuccess={() => {}}
            />
          )}

          {serverError && (
            <Modal
              open={!!serverError}
              onClose={() => setServerError(null)}
              title="Action could not be completed"
              size="sm"
            >
              <InlineAlert tone="error">{serverError.message}</InlineAlert>
            </Modal>
          )}
        </div>
      </AppShell>
    </>
  );
}

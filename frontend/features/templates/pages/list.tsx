"use client";

import React, { useMemo, useState } from "react";
import Link from "next/link";

import { AuthGate } from "@/components/auth/AuthGate";
import { Can } from "@/components/auth";
import { AppShell } from "@/components/layout/app-shell";
import {
  LoaderIcon,
  PlusIcon,
  RefreshIcon,
  SearchIcon,
  TemplatesIcon,
} from "@/components/icons";
import { Badge } from "@/components/ui/badge";
import { useDebouncedValue } from "@/hooks";
import { useAppSelector } from "@/lib/store";
import { hasPermission } from "@/lib/permissions";
import { useTemplates } from "@/features/templates/hooks";
import {
  activateTemplateApi,
  deactivateTemplateApi,
  deleteTemplateApi,
  duplicateTemplateApi,
} from "@/api/templates";
import { ConfirmActionDialog } from "@/features/users/components/confirm-action-dialog";
import { InlineAlert } from "@/features/users/components/inline-alert";
import { Pagination } from "@/features/users/components/pagination";
import { inputClasses, SelectField } from "@/features/users/components/form-controls";
import { formatDate } from "@/features/users/utils";
import {
  CHANNEL_HINTS,
  INDIAN_LANGUAGES,
  TEMPLATE_CATEGORIES,
} from "@/features/templates/constants";
import type { MessageTemplate, TemplateParams } from "@/types/templates";

export default function TemplateListPage() {
  const user = useAppSelector((state) => state.auth.user);
  const canWrite = hasPermission(user, "templates.write");
  const canManage = hasPermission(user, "templates.manage");

  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [language, setLanguage] = useState("");
  const [channel, setChannel] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  const [actionTarget, setActionTarget] = useState<{
    template: MessageTemplate;
    action: "duplicate" | "activate" | "deactivate" | "delete";
  } | null>(null);

  const debouncedSearch = useDebouncedValue(search, 400);

  const params = useMemo<TemplateParams>(() => {
    const next: TemplateParams = { page, page_size: pageSize };
    if (debouncedSearch.trim()) next.search = debouncedSearch.trim();
    if (category) next.category = category;
    if (language) next.language = language;
    if (channel) next.channel_hint = channel;
    if (statusFilter !== "") next.is_active = statusFilter === "active";
    return next;
  }, [page, pageSize, debouncedSearch, category, language, channel, statusFilter]);

  const { templates, count, isLoading, isRefreshing, error, refresh } = useTemplates(params);

  const hasFilters =
    Boolean(debouncedSearch) ||
    Boolean(category) ||
    Boolean(language) ||
    Boolean(channel) ||
    Boolean(statusFilter);

  const handleActionConfirm = async () => {
    if (!actionTarget) return;
    const { template, action } = actionTarget;
    if (action === "duplicate") {
      await duplicateTemplateApi(template.id);
    } else if (action === "activate") {
      await activateTemplateApi(template.id);
    } else if (action === "deactivate") {
      await deactivateTemplateApi(template.id);
    } else if (action === "delete") {
      await deleteTemplateApi(template.id);
    }
  };

  return (
    <AuthGate permission="templates.view">
      <AppShell title="Message Templates" breadcrumb="Workspace / Templates">
        <div className="space-y-6 pb-12">
          {/* Header */}
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-[#0F1222]">
                Message Templates
              </h1>
              <p className="mt-1 text-sm text-[#5B607A]">
                Create and manage reusable communication content across languages and channels.
              </p>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => refresh()}
                className="inline-flex items-center gap-2 rounded-md border border-[#E3E1F1] bg-white px-4 py-2.5 text-sm font-semibold text-[#0F1222] transition-colors hover:bg-[#F4F3FB]"
                aria-label="Refresh template list"
              >
                <RefreshIcon size={16} className={isRefreshing ? "animate-spin text-[#6D4FD3]" : "text-[#5B607A]"} />
                <span>Refresh</span>
              </button>

              <Can permission="templates.write">
                <Link
                  href="/templates/new"
                  className="inline-flex items-center gap-2 rounded-md bg-[#6D4FD3] px-4 py-2.5 text-sm font-semibold text-white shadow-xs transition-colors hover:bg-[#5B3EC2]"
                >
                  <PlusIcon size={16} />
                  <span>Create Template</span>
                </Link>
              </Can>
            </div>
          </div>

          {/* Filters Bar */}
          <div className="rounded-lg border border-[#E3E1F1] bg-white p-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
              <div className="relative">
                <SearchIcon size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-[#8C8FA7]" />
                <input
                  type="text"
                  placeholder="Search templates by name..."
                  value={search}
                  onChange={(e) => {
                    setSearch(e.target.value);
                    setPage(1);
                  }}
                  className={`${inputClasses} pl-9`}
                />
              </div>

              <SelectField
                id="filter-category"
                value={category}
                onChange={(e) => {
                  setCategory(e.target.value);
                  setPage(1);
                }}
                placeholder="All Categories"
                options={TEMPLATE_CATEGORIES}
              />

              <SelectField
                id="filter-language"
                value={language}
                onChange={(e) => {
                  setLanguage(e.target.value);
                  setPage(1);
                }}
                placeholder="All Languages"
                options={INDIAN_LANGUAGES.map((l) => ({ value: l.code, label: `${l.name} (${l.code})` }))}
              />

              <SelectField
                id="filter-channel"
                value={channel}
                onChange={(e) => {
                  setChannel(e.target.value);
                  setPage(1);
                }}
                placeholder="All Channels"
                options={CHANNEL_HINTS}
              />

              <SelectField
                id="filter-status"
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value);
                  setPage(1);
                }}
                placeholder="All Statuses"
                options={[
                  { value: "active", label: "Active" },
                  { value: "inactive", label: "Inactive" },
                ]}
              />
            </div>

            {hasFilters && (
              <div className="mt-3 flex items-center justify-between border-t border-[#E3E1F1] pt-3 text-xs text-[#5B607A]">
                <span>Filters applied</span>
                <button
                  type="button"
                  onClick={() => {
                    setSearch("");
                    setCategory("");
                    setLanguage("");
                    setChannel("");
                    setStatusFilter("");
                    setPage(1);
                  }}
                  className="font-medium text-[#6D4FD3] hover:underline"
                >
                  Clear all filters
                </button>
              </div>
            )}
          </div>

          {/* List Content */}
          {error ? (
            <InlineAlert tone="error" title="Could not load templates">
              {error.message}
            </InlineAlert>
          ) : isLoading ? (
            <div className="flex flex-col items-center justify-center rounded-lg border border-[#E3E1F1] bg-white py-20">
              <LoaderIcon size={24} className="animate-spin text-[#6D4FD3]" />
              <p className="mt-2 text-xs text-[#5B607A]">Loading message templates…</p>
            </div>
          ) : templates.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-lg border border-[#E3E1F1] bg-white py-16 text-center">
              <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-[#F4F3FB] text-[#6D4FD3]">
                <TemplatesIcon size={24} />
              </div>
              <h3 className="mt-4 text-sm font-semibold text-[#0F1222]">
                {hasFilters ? "No matching templates" : "No templates yet"}
              </h3>
              <p className="mt-1 max-w-sm text-xs text-[#5B607A]">
                {hasFilters
                  ? "Try adjusting your search or filters to find what you're looking for."
                  : "No templates yet. Create a reusable message template to get started."}
              </p>
              {!hasFilters && canWrite && (
                <Link
                  href="/templates/new"
                  className="mt-4 inline-flex items-center gap-2 rounded-md bg-[#6D4FD3] px-3.5 py-2 text-xs font-semibold text-white shadow-xs hover:bg-[#5B3EC2]"
                >
                  <PlusIcon size={14} />
                  <span>Create Template</span>
                </Link>
              )}
            </div>
          ) : (
            <div className="overflow-hidden rounded-lg border border-[#E3E1F1] bg-white shadow-xs">
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-sm">
                  <thead>
                    <tr className="border-b border-[#E3E1F1] bg-[#F4F3FB]/50 text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
                      <th scope="col" className="px-4 py-3">Template Name</th>
                      <th scope="col" className="px-4 py-3">Category</th>
                      <th scope="col" className="px-4 py-3">Language</th>
                      <th scope="col" className="px-4 py-3">Channel</th>
                      <th scope="col" className="px-4 py-3">Status</th>
                      <th scope="col" className="px-4 py-3">Last Updated</th>
                      <th scope="col" className="px-4 py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E3E1F1]">
                    {templates.map((tmpl) => (
                      <tr key={tmpl.id} className="transition-colors hover:bg-[#F4F3FB]/30">
                        <td className="px-4 py-3.5">
                          <Link
                            href={`/templates/${tmpl.id}`}
                            className="font-semibold text-[#0F1222] hover:text-[#6D4FD3] hover:underline"
                          >
                            {tmpl.name}
                          </Link>
                          {tmpl.created_by_name && (
                            <p className="text-xs text-[#5B607A] mt-0.5">By {tmpl.created_by_name}</p>
                          )}
                        </td>
                        <td className="px-4 py-3.5 text-xs text-[#0F1222]">
                          {tmpl.category_display || tmpl.category}
                        </td>
                        <td className="px-4 py-3.5 text-xs text-[#0F1222]">
                          <span className="font-medium">{tmpl.language_name || tmpl.language}</span>
                          <span className="ml-1 uppercase text-[#8C8FA7]">({tmpl.language})</span>
                        </td>
                        <td className="px-4 py-3.5 text-xs text-[#0F1222]">
                          <span className="inline-block rounded bg-[#F4F3FB] px-2 py-0.5 text-[11px] font-medium text-[#5B607A]">
                            {tmpl.channel_hint}
                          </span>
                        </td>
                        <td className="px-4 py-3.5">
                          <Badge variant={tmpl.is_active ? "approved" : "neutral"}>
                            {tmpl.is_active ? "Active" : "Inactive"}
                          </Badge>
                        </td>
                        <td className="px-4 py-3.5 text-xs text-[#5B607A]">
                          {formatDate(tmpl.updated_at)}
                        </td>
                        <td className="px-4 py-3.5 text-right">
                          <div className="flex items-center justify-end gap-2 text-xs">
                            <Link
                              href={`/templates/${tmpl.id}`}
                              className="font-semibold text-[#6D4FD3] hover:underline"
                            >
                              Edit
                            </Link>

                            {canWrite && (
                              <button
                                type="button"
                                onClick={() => setActionTarget({ template: tmpl, action: "duplicate" })}
                                className="font-medium text-[#5B607A] hover:text-[#0F1222]"
                              >
                                Duplicate
                              </button>
                            )}

                            {canManage && (
                              tmpl.is_active ? (
                                <button
                                  type="button"
                                  onClick={() => setActionTarget({ template: tmpl, action: "deactivate" })}
                                  className="font-medium text-[#5B607A] hover:text-[#0F1222]"
                                >
                                  Deactivate
                                </button>
                              ) : (
                                <button
                                  type="button"
                                  onClick={() => setActionTarget({ template: tmpl, action: "activate" })}
                                  className="font-medium text-[#6D4FD3] hover:underline"
                                >
                                  Activate
                                </button>
                              )
                            )}

                            {canManage && (
                              <button
                                type="button"
                                onClick={() => setActionTarget({ template: tmpl, action: "delete" })}
                                className="font-medium text-[#DC2626] hover:underline"
                              >
                                Delete
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="border-t border-[#E3E1F1] px-4 py-3">
                <Pagination
                  page={page}
                  pageSize={pageSize}
                  count={count}
                  onPageChange={setPage}
                  onPageSizeChange={(newSize) => {
                    setPageSize(newSize);
                    setPage(1);
                  }}
                  pageSizeOptions={[10, 20, 50, 100]}
                  itemLabel="templates"
                />
              </div>
            </div>
          )}

          {/* Action Dialog */}
          {actionTarget && (
            <ConfirmActionDialog
              title={
                actionTarget.action === "delete"
                  ? "Delete Message Template"
                  : actionTarget.action === "duplicate"
                  ? "Duplicate Message Template"
                  : actionTarget.action === "activate"
                  ? "Activate Message Template"
                  : "Deactivate Message Template"
              }
              description={
                actionTarget.action === "delete"
                  ? `Are you sure you want to delete "${actionTarget.template.name}"? Templates linked to any campaign cannot be deleted.`
                  : actionTarget.action === "duplicate"
                  ? `Create a duplicate copy of "${actionTarget.template.name}"? The new copy will start as inactive.`
                  : actionTarget.action === "activate"
                  ? `Activate "${actionTarget.template.name}"? It will become available for linking to new campaigns.`
                  : `Deactivate "${actionTarget.template.name}"? Inactive templates cannot be newly linked to campaigns.`
              }
              confirmLabel={
                actionTarget.action === "delete"
                  ? "Delete Template"
                  : actionTarget.action === "duplicate"
                  ? "Duplicate"
                  : actionTarget.action === "activate"
                  ? "Activate"
                  : "Deactivate"
              }
              variant={actionTarget.action === "delete" ? "danger" : "primary"}
              onClose={() => setActionTarget(null)}
              onConfirm={handleActionConfirm}
              onSuccess={() => {
                setActionTarget(null);
                refresh();
              }}
            />
          )}
        </div>
      </AppShell>
    </AuthGate>
  );
}

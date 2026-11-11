"use client";

import React, { useCallback, useRef, useState } from "react";
import Link from "next/link";
import {
  downloadAudienceImportTemplateApi,
  uploadAudienceImportApi,
} from "@/api/audience";
import {
  CheckIcon,
  ChevronRightIcon,
  CloseIcon,
  DownloadIcon,
  FileTextIcon,
  RefreshIcon,
  UploadCloudIcon,
} from "@/components/icons";
import { Button } from "@/components/ui/button";
import { AppShell } from "@/components/layout/app-shell";
import { InlineAlert } from "@/features/users/components/inline-alert";
import { parseApiError, getFieldError, type ParsedApiError } from "@/lib/api-error";
import { useImportJob } from "../hooks/useAudienceImports";
import { downloadBlob, formatFileSize } from "../utils";
import { ImportErrorTable } from "./import-error-table";
import { ImportStatusBadge } from "./import-status-badge";
import {
  ImportCountsGrid,
  ImportOutcomeAlert,
  ImportProgressBar,
} from "./import-summary";

const STEPS = [
  { number: 1, title: "Download template" },
  { number: 2, title: "Upload file" },
  { number: 3, title: "Confirm consent" },
  { number: 4, title: "Import progress" },
] as const;

const MAX_FILE_BYTES = 5 * 1024 * 1024;
const CONSENT_SOURCE_PLACEHOLDER =
  "e.g. Website registration, paper form, event registration";

type StepNumber = (typeof STEPS)[number]["number"];

export function ImportWizard() {
  const [step, setStep] = useState<StepNumber>(1);
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [consentConfirmed, setConsentConfirmed] = useState(false);
  const [consentSource, setConsentSource] = useState("");
  const [jobId, setJobId] = useState<number | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState<ParsedApiError | null>(null);
  const [isDownloadingTemplate, setIsDownloadingTemplate] = useState(false);
  const [templateError, setTemplateError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const { job, isLoading, error, refresh, isPolling } = useImportJob(jobId);

  const validateAndSetFile = useCallback((candidate: File | null) => {
    setUploadError(null);
    if (!candidate) return;
    if (!candidate.name.toLowerCase().endsWith(".csv")) {
      setFile(null);
      setFileError("Only .csv files are accepted.");
      return;
    }
    if (candidate.size === 0) {
      setFile(null);
      setFileError("The selected file is empty.");
      return;
    }
    if (candidate.size > MAX_FILE_BYTES) {
      setFile(null);
      setFileError(
        `The file is ${formatFileSize(candidate.size)}; the maximum is 5 MB.`
      );
      return;
    }
    setFileError(null);
    setFile(candidate);
  }, []);

  const handleDownloadTemplate = async () => {
    setIsDownloadingTemplate(true);
    setTemplateError(null);
    try {
      const blob = await downloadAudienceImportTemplateApi();
      downloadBlob(blob, "sandesh-audience-template.csv");
    } catch (cause) {
      setTemplateError(parseApiError(cause).message);
    } finally {
      setIsDownloadingTemplate(false);
    }
  };

  const handleStartImport = async () => {
    if (!file || !consentConfirmed || !consentSource.trim()) return;
    setIsUploading(true);
    setUploadError(null);
    try {
      const created = await uploadAudienceImportApi({
        file,
        consent_confirmed: consentConfirmed,
        consent_source: consentSource.trim(),
      });
      setJobId(created.id);
      setStep(4);
    } catch (cause) {
      setUploadError(parseApiError(cause));
    } finally {
      setIsUploading(false);
    }
  };

  const resetWizard = () => {
    setStep(1);
    setFile(null);
    setFileError(null);
    setConsentConfirmed(false);
    setConsentSource("");
    setJobId(null);
    setUploadError(null);
    setTemplateError(null);
    if (inputRef.current) inputRef.current.value = "";
  };

  const canContinueFromUpload = Boolean(file);
  const canStartImport = Boolean(
    file && consentConfirmed && consentSource.trim()
  );

  return (
    <AppShell title="Import audience" breadcrumb="Workspace / Audience / Import">
      <div className="space-y-6 pb-12">
        <Link
          href="/audience"
          className="inline-flex items-center gap-1 text-xs font-semibold text-[#5B607A] transition-colors hover:text-[#6D4FD3]"
        >
          <ChevronRightIcon size={14} className="rotate-180" />
          Back to audience
        </Link>

        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#0F1222]">
            Import audience from CSV
          </h1>
          <p className="mt-1 text-sm text-[#5B607A]">
            Add up to 10,000 recipients at once. Valid rows are saved; invalid
            rows are reported for correction.
          </p>
        </div>
        <Link
          href="/audience/imports"
          className="inline-flex shrink-0 items-center gap-1.5 rounded-xl border border-[#E3E1F1] bg-white px-4 py-2.5 text-sm font-semibold text-[#0F1222] transition-colors hover:bg-[#F4F3FB]"
        >
          Import history
          <ChevronRightIcon size={15} />
        </Link>
      </div>

      <StepIndicator currentStep={step} />

      <section className="rounded-2xl border border-[#E3E1F1] bg-white p-5 shadow-xs sm:p-6">
        {step === 1 && (
          <div className="space-y-5">
            <StepHeading
              title="Download the CSV template"
              description="Use the template so every column is named and ordered exactly as the importer expects."
            />

            <div className="rounded-xl border border-[#E9E2FB] bg-[#F5F3FF] p-4">
              <p className="text-xs font-semibold text-[#4A3A85]">
                Template columns
              </p>
              <p className="mt-1 font-mono text-[11px] leading-relaxed text-[#5B4A9A]">
                full_name, email, phone, date_of_birth, gender, occupation,
                preferred_language, state, district, city, department_code,
                designation, organization_name, consent_given, consent_email,
                consent_sms, consent_whatsapp, consent_push
              </p>
              <ul className="mt-3 space-y-1 text-[11px] text-[#5B4A9A]">
                <li>• Comma-separated UTF-8 file with a header row (BOM tolerated).</li>
                <li>• Maximum 5 MB and 10,000 data rows.</li>
                <li>
                  • Required headers: full_name, preferred_language, state, and
                  at least one of email or phone per row.
                </li>
              </ul>
            </div>

            {templateError && (
              <InlineAlert tone="error" title="Template could not be downloaded">
                {templateError}
              </InlineAlert>
            )}

            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#E3E1F1]/70 pt-5">
              <Button
                type="button"
                variant="outline"
                onClick={handleDownloadTemplate}
                isLoading={isDownloadingTemplate}
              >
                <DownloadIcon size={16} />
                Download CSV template
              </Button>
              <Button type="button" onClick={() => setStep(2)}>
                Continue
                <ChevronRightIcon size={15} />
              </Button>
            </div>
          </div>
        )}

        {step === 2 && (
          <div className="space-y-5">
            <StepHeading
              title="Upload your completed CSV"
              description="Select the CSV file you prepared from the template. Nothing is saved until you confirm consent and start the import."
            />

            <div
              onDragOver={(event) => {
                event.preventDefault();
                setIsDragging(true);
              }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={(event) => {
                event.preventDefault();
                setIsDragging(false);
                validateAndSetFile(event.dataTransfer.files?.[0] ?? null);
              }}
              className={`rounded-2xl border-2 border-dashed p-8 text-center transition-colors ${
                isDragging
                  ? "border-[#6D4FD3] bg-[#F5F3FF]"
                  : "border-[#D9D5EC] bg-[#FAF9FD]"
              }`}
            >
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-white text-[#6D4FD3] shadow-xs">
                <UploadCloudIcon size={24} />
              </div>
              <p className="mt-3 text-sm font-semibold text-[#0F1222]">
                Drag and drop your CSV here
              </p>
              <p className="mt-1 text-xs text-[#5B607A]">
                or choose a file from your computer · .csv up to 5 MB
              </p>
              <input
                ref={inputRef}
                id="audience-import-file"
                type="file"
                accept=".csv,text/csv"
                aria-label="CSV file"
                className="sr-only"
                onChange={(event) =>
                  validateAndSetFile(event.target.files?.[0] ?? null)
                }
              />
              <Button
                type="button"
                variant="secondary"
                size="sm"
                className="mt-4"
                onClick={() => inputRef.current?.click()}
              >
                Choose file
              </Button>
            </div>

            {fileError && (
              <p role="alert" className="text-xs font-medium text-rose-600">
                {fileError}
              </p>
            )}

            {file && (
              <div className="flex items-center gap-3 rounded-xl border border-[#E3E1F1] bg-white px-4 py-3">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#F4F0FD] text-[#6D4FD3]">
                  <FileTextIcon size={17} />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-semibold text-[#0F1222]">
                    {file.name}
                  </p>
                  <p className="text-[11px] text-[#5B607A]">
                    {formatFileSize(file.size)}
                  </p>
                </div>
                <button
                  type="button"
                  aria-label="Remove selected file"
                  onClick={() => {
                    setFile(null);
                    if (inputRef.current) inputRef.current.value = "";
                  }}
                  className="rounded-md p-1 text-[#5B607A] hover:bg-[#F4F3FB] hover:text-[#0F1222]"
                >
                  <CloseIcon size={15} />
                </button>
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#E3E1F1]/70 pt-5">
              <Button type="button" variant="ghost" onClick={() => setStep(1)}>
                Back
              </Button>
              <Button
                type="button"
                disabled={!canContinueFromUpload}
                onClick={() => setStep(3)}
              >
                Continue
                <ChevronRightIcon size={15} />
              </Button>
            </div>
          </div>
        )}

        {step === 3 && (
          <div className="space-y-5">
            <StepHeading
              title="Confirm consent"
              description="Recipients must have agreed to be contacted. This confirmation applies to every row that does not carry its own consent columns."
            />

            <div className="rounded-xl border border-[#E3E1F1] bg-[#FAF9FD] p-4">
              <label className="flex cursor-pointer items-start gap-3 text-sm text-[#0F1222]">
                <input
                  type="checkbox"
                  checked={consentConfirmed}
                  onChange={(event) => setConsentConfirmed(event.target.checked)}
                  className="mt-0.5 h-4 w-4 shrink-0 rounded border-[#C9C4E2] text-[#6D4FD3] focus:ring-[#6D4FD3]"
                />
                <span>
                  I confirm these recipients have consented to be contacted
                </span>
              </label>

              <div className="mt-4">
                <label
                  htmlFor="consent-source"
                  className="block text-xs font-semibold text-[#0F1222]"
                >
                  Consent source
                </label>
                <input
                  id="consent-source"
                  type="text"
                  value={consentSource}
                  maxLength={200}
                  placeholder={CONSENT_SOURCE_PLACEHOLDER}
                  onChange={(event) => setConsentSource(event.target.value)}
                  className="mt-1.5 w-full rounded-xl border border-[#E3E1F1] bg-white px-3.5 py-2.5 text-sm text-[#0F1222] outline-none transition-colors placeholder:text-[#9EA2B8] focus:border-[#6D4FD3] focus:ring-2 focus:ring-[#6D4FD3]/15"
                />
                <p className="mt-1.5 text-[11px] text-[#5B607A]">
                  Required. Recorded on every imported member for audit.
                </p>
              </div>
            </div>

            {uploadError && (
              <InlineAlert tone="error" title="The import could not be started">
                {uploadError.message}
                {getFieldError(uploadError, "file") && (
                  <p className="mt-1">{getFieldError(uploadError, "file")}</p>
                )}
                {getFieldError(uploadError, "consent_source") && (
                  <p className="mt-1">
                    {getFieldError(uploadError, "consent_source")}
                  </p>
                )}
                {getFieldError(uploadError, "consent_confirmed") && (
                  <p className="mt-1">
                    {getFieldError(uploadError, "consent_confirmed")}
                  </p>
                )}
              </InlineAlert>
            )}

            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#E3E1F1]/70 pt-5">
              <Button type="button" variant="ghost" onClick={() => setStep(2)}>
                Back
              </Button>
              <Button
                type="button"
                disabled={!canStartImport}
                isLoading={isUploading}
                onClick={handleStartImport}
              >
                Start import
              </Button>
            </div>
          </div>
        )}

        {step === 4 && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <StepHeading
                title="Import progress and result"
                description="Status refreshes automatically until the import finishes. You can leave this page and return from import history; the file does not need to be uploaded again."
              />
              {job && <ImportStatusBadge status={job.status} />}
            </div>

            {isUploading && (
              <InlineAlert tone="info" title="Uploading your file">
                Your file is being validated and queued for import.
              </InlineAlert>
            )}

            {!jobId && !isUploading && uploadError && (
              <InlineAlert tone="error" title="The import could not be started">
                {uploadError.message}
              </InlineAlert>
            )}

            {jobId && error && !job && (
              <InlineAlert tone="error" title="Import status could not be loaded">
                {error.message}
              </InlineAlert>
            )}

            {jobId && isLoading && !job && (
              <div className="space-y-3" aria-live="polite">
                <div className="h-3 w-40 animate-pulse rounded-md bg-[#F0EEF8]" />
                <div className="h-2.5 w-full animate-pulse rounded-full bg-[#F0EEF8]" />
                <p className="text-xs text-[#5B607A]">Fetching import status…</p>
              </div>
            )}

            {job && (
              <div className="space-y-5" aria-live="polite">
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E3E1F1] bg-[#FAF9FD] px-4 py-3">
                  <div className="flex min-w-0 items-center gap-2.5">
                    <FileTextIcon size={16} className="shrink-0 text-[#6D4FD3]" />
                    <div className="min-w-0">
                      <p className="truncate text-sm font-semibold text-[#0F1222]">
                        {job.file_name}
                      </p>
                      <p className="text-[11px] text-[#5B607A]">
                        Job #{job.id} · started {job.started_at ? new Date(job.started_at).toLocaleString("en-IN") : "—"}
                      </p>
                    </div>
                  </div>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={refresh}
                    isLoading={isLoading && !isPolling}
                  >
                    <RefreshIcon size={14} />
                    Refresh status
                  </Button>
                </div>

                <ImportProgressBar job={job} />
                <ImportCountsGrid job={job} />
                <ImportOutcomeAlert job={job} />

                {error && (
                  <InlineAlert tone="error" title="Status may be out of date">
                    {error.message}
                  </InlineAlert>
                )}

                {(job.error_count > 0 || job.duplicate_count > 0) && (
                  <ImportErrorTable key={job.id} job={job} />
                )}

                <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#E3E1F1]/70 pt-5">
                  <Button type="button" variant="ghost" onClick={resetWizard}>
                    Import another file
                  </Button>
                  <Link
                    href="/audience/imports"
                    className="inline-flex items-center gap-1.5 rounded-xl border border-[#E3E1F1] bg-white px-4 py-2 text-sm font-medium text-[#0F1222] transition-colors hover:bg-[#F4F3FB]"
                  >
                    View import history
                    <ChevronRightIcon size={15} />
                  </Link>
                </div>
              </div>
            )}

            {!jobId && (
              <div className="flex items-center justify-between gap-3 border-t border-[#E3E1F1]/70 pt-5">
                <Button
                  type="button"
                  variant="ghost"
                  onClick={() => {
                    setUploadError(null);
                    setStep(3);
                  }}
                >
                  Back
                </Button>
              </div>
            )}
          </div>
        )}
        </section>
      </div>
    </AppShell>
  );
}

function StepIndicator({ currentStep }: { currentStep: StepNumber }) {
  return (
    <ol className="grid grid-cols-2 gap-2 sm:grid-cols-4">
      {STEPS.map((item) => {
        const isCurrent = item.number === currentStep;
        const isComplete = item.number < currentStep;
        return (
          <li
            key={item.number}
            aria-current={isCurrent ? "step" : undefined}
            className={`flex items-center gap-2.5 rounded-xl border px-3 py-2.5 ${
              isCurrent
                ? "border-[#D9CEF8] bg-[#F5F3FF]"
                : "border-[#E3E1F1] bg-white"
            }`}
          >
            <span
              className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-[11px] font-bold ${
                isComplete
                  ? "bg-emerald-100 text-emerald-700"
                  : isCurrent
                    ? "bg-[#6D4FD3] text-white"
                    : "bg-[#F0EEF8] text-[#5B607A]"
              }`}
            >
              {isComplete ? <CheckIcon size={12} strokeWidth={3} /> : item.number}
            </span>
            <span
              className={`text-xs font-semibold ${
                isCurrent ? "text-[#4A3A85]" : "text-[#5B607A]"
              }`}
            >
              {item.title}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

function StepHeading({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <div>
      <h2 className="text-base font-semibold tracking-tight text-[#0F1222]">
        {title}
      </h2>
      <p className="mt-1 max-w-2xl text-xs text-[#5B607A] sm:text-sm">
        {description}
      </p>
    </div>
  );
}

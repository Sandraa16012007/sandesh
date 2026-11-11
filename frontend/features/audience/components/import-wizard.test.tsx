import React from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { Provider } from "react-redux";
import { configureStore } from "@reduxjs/toolkit";

import authReducer, { setAuthTokens } from "@/features/auth/authSlice";
import healthReducer from "@/lib/store/slices/healthSlice";
import uiReducer from "@/lib/store/slices/uiSlice";
import type { UserProfile } from "@/types/auth";
import type { ImportJob } from "@/types/audience";
import * as audienceApi from "@/api/audience";
import { ImportWizard } from "./import-wizard";

vi.mock("@/api/audience", () => ({
  downloadAudienceImportTemplateApi: vi.fn(),
  uploadAudienceImportApi: vi.fn(),
  listAudienceImportJobsApi: vi.fn(),
  getAudienceImportJobApi: vi.fn(),
  listAudienceImportErrorsApi: vi.fn(),
  downloadAudienceImportErrorsApi: vi.fn(),
}));

const downloadTemplate = vi.mocked(audienceApi.downloadAudienceImportTemplateApi);
const uploadImport = vi.mocked(audienceApi.uploadAudienceImportApi);
const getImportJob = vi.mocked(audienceApi.getAudienceImportJobApi);
const listImportErrors = vi.mocked(audienceApi.listAudienceImportErrorsApi);

const JOB: ImportJob = {
  id: 7,
  file_name: "audience.csv",
  status: "COMPLETED_WITH_ERRORS",
  status_display: "Completed with errors",
  consent_confirmed: true,
  consent_source: "Website registration",
  total_rows: 3,
  processed_rows: 3,
  created_count: 2,
  duplicate_count: 0,
  error_count: 1,
  progress_percent: 100,
  failure_message: "",
  uploaded_by: 1,
  uploaded_by_name: "Admin User",
  created_at: "2026-01-01T10:00:00Z",
  started_at: "2026-01-01T10:00:00Z",
  finished_at: "2026-01-01T10:00:02Z",
};

function renderWizard() {
  const store = configureStore({
    reducer: { auth: authReducer, health: healthReducer, ui: uiReducer },
  });
  store.dispatch(
    setAuthTokens({
      accessToken: "access_token",
      user: {
        id: 1,
        email: "admin@sandesh.gov.in",
        full_name: "Admin User",
        role: "ADMIN",
        status: "ACTIVE",
        permissions: ["audience.view", "audience.import"],
      } as unknown as UserProfile,
    })
  );

  return render(
    <Provider store={store}>
      <ImportWizard />
    </Provider>
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  downloadTemplate.mockResolvedValue(new Blob(["full_name\n"], { type: "text/csv" }));
  uploadImport.mockResolvedValue(JOB);
  getImportJob.mockResolvedValue(JOB);
  listImportErrors.mockResolvedValue({
    count: 1,
    next: null,
    previous: null,
    results: [
      {
        id: 1,
        row_number: 2,
        field: "email",
        error_code: "required",
        message: "At least one of email or phone is required.",
      },
    ],
  });
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("ImportWizard", () => {
  it("renders the four steps and downloads the template", async () => {
    renderWizard();

    expect(
      screen.getByRole("heading", { name: "Download the CSV template" })
    ).toBeInTheDocument();
    expect(screen.getByText("Download template")).toBeInTheDocument();
    expect(screen.getByText("Upload file")).toBeInTheDocument();
    expect(screen.getByText("Confirm consent")).toBeInTheDocument();
    expect(screen.getByText("Import progress")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Download CSV template/ }));

    await waitFor(() => expect(downloadTemplate).toHaveBeenCalledTimes(1));
  });

  it("walks through upload, consent and shows the import result", async () => {
    renderWizard();

    fireEvent.click(screen.getByRole("button", { name: /^Continue$/ }));

    expect(
      screen.getByRole("heading", { name: "Upload your completed CSV" })
    ).toBeInTheDocument();

    const file = new File(["full_name\n"], "audience.csv", { type: "text/csv" });
    fireEvent.change(screen.getByLabelText("CSV file"), {
      target: { files: [file] },
    });

    fireEvent.click(screen.getByRole("button", { name: /^Continue$/ }));

    expect(
      screen.getByRole("heading", { name: "Confirm consent" })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Start import" })
    ).toBeDisabled();

    fireEvent.click(
      screen.getByLabelText(
        "I confirm these recipients have consented to be contacted"
      )
    );
    fireEvent.change(screen.getByLabelText("Consent source"), {
      target: { value: "Website registration" },
    });

    fireEvent.click(screen.getByRole("button", { name: "Start import" }));

    await waitFor(() =>
      expect(uploadImport).toHaveBeenCalledWith({
        file,
        consent_confirmed: true,
        consent_source: "Website registration",
      })
    );

    expect(
      await screen.findByRole("heading", {
        name: "Import progress and result",
      })
    ).toBeInTheDocument();
    expect(await screen.findByText("audience.csv")).toBeInTheDocument();
    expect(
      (await screen.findAllByText("Completed with errors")).length
    ).toBeGreaterThan(0);
    expect(await screen.findByText("Row errors")).toBeInTheDocument();
    expect(
      await screen.findByText("At least one of email or phone is required.")
    ).toBeInTheDocument();
  });
});

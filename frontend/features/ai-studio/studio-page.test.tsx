import React, { useSyncExternalStore } from "react";
import { AxiosError, AxiosHeaders, type AxiosRequestConfig, type AxiosResponse } from "axios";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { useSearchParams } from "next/navigation";
import { Provider } from "react-redux";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { aiStudioApi } from "@/api/ai-studio";
import { apiClient } from "@/api/client";
import { AI_GENERATION_TIMEOUT_MS } from "@/lib/api-timeouts";
import { clearAuth, setAuthTokens } from "@/features/auth/authSlice";
import { store } from "@/lib/store";
import { CampaignAiPanel } from "@/features/campaigns/components/campaign-ai-panel";
import { router } from "@/test/setup";
import type {
  CampaignTranslation, ContentAnalysis, ContentReview, ContentReviewEvent, GeneratedDraft, OptimizedDraft,
  PersonalizedDraft, ReviewCandidate, ToneReport, TranslationJob,
} from "@/types/ai-studio";
import type { Campaign } from "@/types/campaigns";
import drafts from "./fixtures/generated-content.json";
import { AiStudioPage } from "./studio-page";

vi.mock("@/components/layout/app-shell", () => ({
  AppShell: ({ children }: { children: React.ReactNode }) => <main>{children}</main>,
}));

const [original, revision, regenerated] = drafts as GeneratedDraft[];
const campaign = {
  id: 7,
  title: "Community library notice",
  code: "CMP-2026-00007",
  category: "ORGANIZATIONAL_ANNOUNCEMENT",
  category_display: "Organizational Announcement",
  status: "DRAFT",
  status_display: "Draft",
  created_by: 1,
} satisfies Partial<Campaign>;
const profile = {
  id: 1,
  email: "author@example.test",
  full_name: "Studio Author",
  role: "COMMUNICATION_TEAM" as const,
  status: "ACTIVE" as const,
  permissions: ["campaigns.view", "campaigns.create", "segments.view"],
};

function response(data: unknown, status = 200, headers = {}) {
  return {
    data,
    status,
    statusText: "",
    headers,
    config: { headers: new AxiosHeaders() },
  } satisfies AxiosResponse;
}

function mockError(status: number, code: string, message: string, headers = {}) {
  return Object.assign(new AxiosError(message), {
    response: response({ error: { code, message, details: {} } }, status, headers),
  });
}

function mockApi({
  saved = [original],
  current = campaign as Partial<Campaign>,
  mutation,
  translation,
  review,
  quality,
}: {
  saved?: GeneratedDraft[];
  current?: Partial<Campaign> | (() => Partial<Campaign>);
  mutation?: (config: AxiosRequestConfig) => AxiosResponse | Promise<AxiosResponse>;
  translation?: (config: AxiosRequestConfig) => AxiosResponse | Promise<AxiosResponse>;
  review?: (config: AxiosRequestConfig) => AxiosResponse | Promise<AxiosResponse>;
  quality?: (config: AxiosRequestConfig) => AxiosResponse | Promise<AxiosResponse>;
} = {}) {
  let versions = [...saved];
  const request = vi.spyOn(apiClient, "request");
  request.mockImplementation(async (config) => {
    if (/\/(review-candidates|quality-check|reviews|review-audit|template)(\/|$)/.test(config.url || "")) {
      if (quality) return quality(config);
      if (!config.method) return paginated([]);
      throw new Error(`Unexpected quality request to ${config.url}`);
    }
    if (config.url === "/segments" || /\/(personalizations|sentiment|optimizations)$/.test(config.url || "")) {
      if (review) return review(config);
      if (!config.method) return response({ results: [], count: 0, next: null, previous: null });
      throw new Error(`Unexpected personalization request to ${config.url}`);
    }
    if (config.url?.includes("/translations")) {
      if (translation) return translation(config);
      if (config.url.includes("/jobs")) return response({ job: null });
      if (!config.method) return response({ results: [], count: 0, next: null, previous: null });
      throw new Error(`Unexpected translation write to ${config.url}`);
    }
    if (config.method === "POST" || config.method === "PATCH") {
      const result = await mutation?.(config);
      if (!result) throw new Error(`Unexpected write to ${config.url}`);
      versions = [result.data as GeneratedDraft, ...versions];
      return result;
    }
    if (config.url === "/campaigns") {
      return response({ results: [typeof current === "function" ? current() : current], count: 1, next: null, previous: null });
    }
    if (config.url === "/campaigns/7") return response(typeof current === "function" ? current() : current);
    if (config.url === "/campaigns/7/generated-content") {
      return response({ results: versions, count: versions.length, next: null, previous: null });
    }
    const draft = versions.find(({ id }) => config.url === `/campaigns/7/generated-content/${id}`);
    if (draft) return response(draft);
    throw new Error(`Unexpected request to ${config.url}`);
  });
  return request;
}

function paginated<T>(results: T[]) {
  return response({ results, count: results.length, next: null, previous: null });
}

function subscribeToTestLocation(update: () => void) {
  window.addEventListener("studio-location", update);
  return () => window.removeEventListener("studio-location", update);
}

function useTestSearchParams() {
  const search = useSyncExternalStore(subscribeToTestLocation, () => window.location.search);
  return new URLSearchParams(search) as ReturnType<typeof useSearchParams>;
}

function studio() {
  return <Provider store={store}><AiStudioPage /></Provider>;
}

function campaignPanel() {
  return <Provider store={store}><CampaignAiPanel campaign={campaign as Campaign} /></Provider>;
}

function writes(request: ReturnType<typeof mockApi>) {
  return request.mock.calls.map(([config]) => config).filter(({ method }) => method === "POST" || method === "PATCH");
}

describe("AI Content Studio", () => {
  beforeEach(() => {
    window.history.replaceState(null, "", "/ai-studio?campaign=7");
    const replace = window.history.replaceState.bind(window.history);
    vi.spyOn(window.history, "replaceState").mockImplementation((...args) => {
      replace(...args);
      window.dispatchEvent(new Event("studio-location"));
    });
    vi.mocked(useSearchParams).mockImplementation(useTestSearchParams);
    router.replace.mockClear();
    store.dispatch(setAuthTokens({ accessToken: "studio-test", user: profile }));
  });

  afterEach(() => {
    cleanup();
    store.dispatch(clearAuth());
    vi.restoreAllMocks();
  });

  it("restores a campaign deep link after sign-in and never fetches drafts before authorization", () => {
    store.dispatch(clearAuth());
    const request = mockApi();
    const view = render(studio());
    expect(router.replace).toHaveBeenCalledWith("/login?next=%2Fai-studio%3Fcampaign%3D7");
    expect(request).not.toHaveBeenCalled();
    act(() => {
      store.dispatch(setAuthTokens({ accessToken: "limited", user: { ...profile, permissions: [] } }));
    });
    view.rerender(studio());
    expect(router.replace).toHaveBeenCalledWith("/403");
    expect(request).not.toHaveBeenCalled();
  });

  it("selects a campaign, loads saved content, and opens other tabs without AI writes", async () => {
    window.history.replaceState(null, "", "/ai-studio");
    const request = mockApi();
    const view = render(studio());
    expect(await screen.findByRole("option", { name: /Community library notice/ })).toBeVisible();
    expect(screen.getByText(/Choose a campaign to see its saved drafts/)).toBeVisible();
    fireEvent.change(screen.getByLabelText("Campaign"), { target: { value: "7" } });
    expect(window.location.search).toBe("?campaign=7");
    view.rerender(studio());

    expect(await screen.findByText(original.subject)).toBeVisible();
    expect(screen.getByLabelText("Campaign")).toHaveValue("7");
    fireEvent.keyDown(screen.getByRole("tab", { name: "Content" }), { key: "ArrowRight" });
    expect(screen.getByRole("tabpanel", { name: "Translations" })).toBeVisible();
    fireEvent.click(screen.getByRole("tab", { name: "Personalization" }));
    expect(screen.getByRole("tabpanel", { name: "Personalization" })).toBeVisible();
    fireEvent.click(screen.getByRole("tab", { name: "Quality & Review" }));
    expect(screen.getByRole("tabpanel", { name: "Quality & Review" })).toBeVisible();
    expect(writes(request)).toEqual([]);
  });

  it("screens, submits, approves and publishes the selected copy with persisted comments and audit history", async () => {
    const candidate: ReviewCandidate = {
      ...original, kind: "DRAFT", language: "en", stale: false, translation_review_status: null,
      translation_source_id: null, translation_id: null,
    };
    let linkedTemplates: Campaign["linked_templates"] = [];
    const now = "2026-05-01T12:00:00Z";
    let record: ContentReview | undefined;
    const audit: ContentReviewEvent[] = [];
    const add = (action: ContentReviewEvent["action"], templateId: number | null = null) => {
      audit.unshift({ id: audit.length + 1, action, actor_id: audit.length < 2 ? 1 : 2, review_id: 17, created_at: now, template_id: templateId });
    };
    const request = mockApi({ current: () => ({ ...campaign, linked_templates: linkedTemplates }), quality(config) {
      const url = config.url!;
      if (url.endsWith("/review-candidates")) return paginated([candidate]);
      if (url.endsWith(`/review-candidates/${original.id}`)) return response(candidate);
      if (url.endsWith("/reviews")) return paginated(record ? [record] : []);
      if (url.endsWith("/review-audit")) return paginated([...audit]);
      if (url.endsWith("/quality-check")) {
        record = {
          id: 17, status: "CHECKED", content_id: original.id, content_version: original.version, stale: false,
          checked_at: now, submitted_at: null, submitted_by: null, submission_comment: "",
          reviewed_at: null, reviewed_by: null, reviewer_comment: "",
          report: { language: "en", status: "WARNING", policy_fingerprint: "a".repeat(64), findings: [
            { code: "UNSUPPORTED_CLAIM", status: "WARNING", field: "content", reason: "Check the claim.", recommendation: "Verify the source." },
          ] },
        };
        add("content.quality_check");
        return response(record, 201);
      }
      if (url.endsWith("/submit") && record) {
        record = { ...record, status: "PENDING_REVIEW", submitted_at: now, submitted_by: 1, submission_comment: config.data.comment };
        add("content.review_submit");
        return response(record);
      }
      if (url.endsWith("/approve") && record) {
        record = { ...record, status: "APPROVED", reviewed_at: now, reviewed_by: 2, reviewer_comment: config.data.comment };
        add("content.review_approve");
        return response(record);
      }
      if (url.endsWith("/template") && !config.method) return paginated([{ id: 42, name: "Existing library notice" }]);
      if (url.endsWith("/template") && record) {
        const linked = {
          template_id: 42, template_name: "Existing library notice", content_review_id: record.id,
          language: "en", language_name: "English", is_default: true, subject_snapshot: "", content_snapshot: "", snapshot_at: null,
        };
        linkedTemplates = [linked];
        add("content.review_template_link", 42);
        return response(linked, 201);
      }
      throw new Error(`Unexpected quality route ${url}`);
    } });
    const view = render(studio());
    fireEvent.click(await screen.findByRole("button", { name: "Open in Quality & Review" }));
    const panel = within(await screen.findByRole("tabpanel", { name: "Quality & Review" }));
    expect(window.location.search).toContain(`copy=${original.id}`);
    const check = await panel.findByRole("button", { name: "Run quality check" });
    await waitFor(() => expect(check).toBeEnabled());
    fireEvent.click(check);
    expect(await panel.findByText("Verify the source.")).toBeVisible();
    expect(panel.getAllByText("WARNING")).toHaveLength(2);
    fireEvent.change(panel.getByLabelText("Submission comment (optional)"), { target: { value: "Review the schedule." } });
    fireEvent.click(panel.getByRole("button", { name: "Submit for review" }));
    expect(await panel.findByText("Waiting for a campaign manager to decide.")).toBeVisible();
    expect(panel.queryByRole("button", { name: "Approve content" })).not.toBeInTheDocument();
    act(() => {
      store.dispatch(setAuthTokens({ accessToken: "manager-test", user: {
        ...profile, id: 2, role: "CAMPAIGN_MANAGER", permissions: ["campaigns.view", "campaigns.manage", "templates.write"],
      } }));
    });
    expect(panel.getByRole("button", { name: "Request changes" })).toBeDisabled();
    fireEvent.change(panel.getByLabelText("Reviewer comment (required to request changes)"), { target: { value: "Confirmed hours." } });
    fireEvent.click(panel.getByRole("button", { name: "Approve content" }));
    expect(await panel.findByText("Reviewer comment", { exact: true })).toBeVisible();
    expect(panel.getByText("Confirmed hours.")).toBeVisible();
    fireEvent.change(await panel.findByLabelText("Template action"), { target: { value: "existing" } });
    await panel.findByRole("option", { name: "Existing library notice" });
    fireEvent.change(panel.getByLabelText("Matching template"), { target: { value: "42" } });
    fireEvent.click(panel.getByRole("button", { name: "Link template" }));
    expect(await panel.findByText(/Existing library notice is linked/)).toBeVisible();
    expect(await panel.findByText("Template linked")).toBeVisible();
    expect(writes(request).map(({ url }) => url?.split("/").at(-1))).toEqual(["quality-check", "submit", "approve", "template"]);
    expect(writes(request).at(-1)?.data).toEqual({ template_id: 42, channel_hint: "ANY", is_default: false });
    view.unmount();
    render(studio());
    expect(await screen.findByText("Confirmed hours.")).toBeVisible();
    expect(writes(request)).toHaveLength(4);
  });

  it("shows blocked reports and allows submitting anyway", async () => {
    window.history.replaceState(null, "", `/ai-studio?campaign=7&tab=quality&copy=${original.id}`);
    const candidate = { ...original, kind: "DRAFT", language: "en", stale: false, translation_review_status: null };
    const request = mockApi({ quality(config) {
      if (config.url?.endsWith("/review-candidates")) return paginated([candidate]);
      if (config.url?.includes("/review-candidates/")) return response(candidate);
      if (config.url?.endsWith("/review-audit")) return paginated([]);
      return paginated([{
        id: 20, status: "CHECKED", content_id: original.id, content_version: 1, stale: false,
        checked_at: "2026-05-01T12:00:00Z",
        report: { status: "BLOCKED", findings: [
          { code: "POSSIBLE_IDENTITY_DATA", status: "BLOCKED", field: "content", reason: "Possible ID.", recommendation: "Remove identifiers." },
        ] },
      }]);
    } });
    render(studio());
    expect(await screen.findByText("Remove identifiers.")).toBeVisible();
    expect(screen.getByRole("button", { name: "Submit anyway" })).toBeVisible();
    expect(screen.queryByRole("button", { name: /link template/ })).not.toBeInTheDocument();
    expect(writes(request)).toEqual([]);
  });

  it("shows shorten and expand buttons in standalone AI Content Studio", async () => {
    window.history.replaceState(null, "", "/ai-studio?campaign=7");
    mockApi();
    render(studio());
    expect(await screen.findByText(original.subject)).toBeVisible();
    expect(screen.getByRole("button", { name: "Shorten" })).toBeVisible();
    expect(screen.getByRole("button", { name: "Expand" })).toBeVisible();
  });

  it("generates a variation, analyzes its tone, compares local edits, and saves another revision", async () => {
    window.history.replaceState(null, "", "/ai-studio?campaign=7&tab=personalization");
    const personalized: PersonalizedDraft = {
      ...original, id: 300, status: "PERSONALIZED", operation: "personalize", personalization_source_id: original.id,
      source_version: 1, source_hash: "a".repeat(64), segment_id: 12, method: "local",
      audience_profile: { group: "students", basis: "segment_filter" }, content: "Please utilize the library schedule.",
    };
    const finding = { level: "moderate", evidence: "One example cue.", guidance: "Review approved instructions." } as const;
    const tone: ToneReport = { urgency: finding, formality: finding, clarity: finding, empathy: finding, actionable_language: finding };
    const report: ContentAnalysis = {
      content_id: personalized.id, cached: false, language: "en", source_hash: "a".repeat(64), rules_version: 1,
      sentiment: { label: "neutral", method: "english_rules", confidence: null, confidence_kind: null,
        model: "rules", revision: null, analysis_language: "en", limitations: ["Heuristic without a confidence score."] },
      tone, limitations: ["Writing signals for human review."],
      suggestions: [{ code: "plain_use", guidance: "Replace utilize with use.", auto_applicable: true }],
    };
    const after = { subject: personalized.subject, content: "Please use the library schedule." };
    const first: OptimizedDraft = {
      ...original, ...after, id: 301, status: "OPTIMIZED", operation: "optimize", optimization_source_id: personalized.id,
      source_version: 1, source_hash: "b".repeat(64), language: "en", method: "local",
      comparison: { before_content_id: personalized.id, before: { subject: personalized.subject, content: personalized.content },
        after, changed_fields: ["content"], before_tone: tone, after_tone: tone },
    };
    let variants: PersonalizedDraft[] = [];
    let revisions: OptimizedDraft[] = [];
    const list = (results: unknown[]) => response({ results, count: results.length, next: null, previous: null });
    const request = mockApi({ review(config) {
      if (config.url === "/segments") return list([{ id: 12, name: "Student segment" }]);
      if (config.url?.endsWith("/personalizations")) {
        if (config.method === "POST") {
          variants = [personalized];
          return response({ results: variants }, 201);
        }
        return list(variants);
      }
      if (config.url?.endsWith("/sentiment")) return response(report);
      if (config.method !== "POST") return list(revisions);
      if (config.data.method === "local") revisions = [first];
      else revisions = [{ ...first, ...config.data.copy, id: 302, version: 2, parent_id: first.id, method: "manual",
        comparison: { before_content_id: first.id, before: after, after: config.data.copy,
          changed_fields: ["subject"], before_tone: null, after_tone: null } }, ...revisions];
      return response(revisions[0], 201);
    } });

    render(studio());
    const panel = await screen.findByRole("tabpanel", { name: "Personalization" });
    const controls = within(panel);
    fireEvent.click(await controls.findByRole("checkbox", { name: "Student segment" }));
    fireEvent.click(controls.getByRole("button", { name: "Generate variations" }));
    expect(await controls.findByText(personalized.content)).toBeVisible();
    fireEvent.click(controls.getByRole("button", { name: "Analyze copy" }));
    expect(await controls.findByText("neutral sentiment")).toBeVisible();
    expect(controls.getByText("Replace utilize with use.")).toBeVisible();
    const local = await controls.findByRole("button", { name: "Apply local style edits" });
    fireEvent.click(local);
    expect(await controls.findByText(after.content)).toBeVisible();
    expect(controls.getByRole("heading", { name: /^Before$/ })).toBeVisible();
    expect(controls.getByText(personalized.content)).toBeVisible();
    await waitFor(() => expect(controls.getByRole("button", { name: "Edit copy" })).toBeEnabled());
    fireEvent.click(controls.getByRole("button", { name: "Edit copy" }));
    fireEvent.change(controls.getByLabelText("Subject"), { target: { value: "Library schedule update" } });
    fireEvent.click(controls.getByRole("button", { name: "Save revision" }));
    expect(await controls.findByText("Library schedule update")).toBeVisible();
    expect(controls.getByRole("combobox", { name: "Optimization version" })).toHaveValue("302");
    fireEvent.change(controls.getByRole("combobox", { name: "Optimization version" }), { target: { value: "301" } });
    expect(controls.getByRole("combobox", { name: "Optimization version" })).toHaveValue("301");
    expect(writes(request).map(({ data }) => data)).toEqual([
      { segment_ids: [12] }, {}, { method: "local" },
      { method: "manual", parent_id: first.id, copy: { ...after, subject: "Library schedule update" } },
    ]);
  });

  it("opens the personalization tab for a campaign reader without enabling edits", async () => {
    window.history.replaceState(null, "", "/ai-studio?campaign=7&tab=personalization");
    store.dispatch(setAuthTokens({ accessToken: "reader", user: { ...profile, permissions: ["campaigns.view"] } }));
    const request = mockApi();
    render(studio());
    expect(await screen.findByRole("button", { name: "Analyze copy" })).toBeEnabled();
    expect(screen.queryByRole("button", { name: "Generate variations" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Apply local style edits" })).not.toBeInTheDocument();
    expect(writes(request)).toEqual([]);
  });

  it("translates selected languages, retains partial results, and saves Unicode revisions and reviews across reload", async () => {
    const translationsUrl = `/campaigns/7/generated-content/${original.id}/translations`;
    let records: CampaignTranslation[] = [];
    const first: CampaignTranslation = {
      ...original,
      id: 201,
      subject: "पुस्तकालय की सूचना",
      content: "नमस्कार {{recipient_name}}।",
      language: "hi",
      operation: "translate",
      provider: "indictrans2",
      model: "ai4bharat/indictrans2-en-indic-dist-200M",
      translation_source_id: original.id,
      source_version: original.version,
      source_hash: "a".repeat(64),
      review_status: "pending",
      reviewed_at: null,
      reviewed_by_id: null,
      review_notes: "",
      is_latest: true,
      stale: false,
    };
    let job: TranslationJob | null = null;
    const requests = mockApi({
      async translation(config) {
        if (config.url?.includes("/jobs")) return response({ job });
        if (!config.method) return response({ results: records, count: records.length, next: null, previous: null });
        if (config.url === translationsUrl) {
          job = {
            id: 16, source_id: original.id, source_version: original.version, status: "running", targets: ["hi", "ml"],
            results: [{ language: "hi", status: "running" }, { language: "ml", status: "queued" }],
          };
          return response(job, 202);
        }
        if (config.url === `${translationsUrl}/201/revisions`) {
          const next: CampaignTranslation = {
            ...first, ...config.data, id: 202, parent_id: first.id, version: 2, operation: "revise",
          };
          records = [next, { ...records[0], is_latest: false }];
          return response(next, 201);
        }
        const id = Number(config.url?.split("/").at(-1));
        records = records.map((record) => record.id === id
          ? { ...record, ...config.data, reviewed_at: "2026-05-01T12:00:00Z", reviewed_by_id: 1 }
          : record);
        return response(records.find((record) => record.id === id));
      },
    });
    store.dispatch(setAuthTokens({
      accessToken: "translation-test",
      user: { ...profile, role: "CAMPAIGN_MANAGER", permissions: ["campaigns.view", "campaigns.manage"] },
    }));
    let view = render(studio());
    fireEvent.click(screen.getByRole("tab", { name: "Translations" }));
    let panel = within(screen.getByRole("tabpanel", { name: "Translations" }));
    expect(await panel.findByText(original.subject)).toBeVisible();
    fireEvent.click(panel.getByRole("checkbox", { name: "Hindi" }));
    fireEvent.click(panel.getByRole("checkbox", { name: "Malayalam" }));
    fireEvent.click(panel.getByRole("button", { name: "Translate" }));
    expect(await panel.findByText(/first language may also need to load the model/)).toBeVisible();
    expect(window.location.search).toContain("job=16");
    expect(writes(requests)).toEqual([expect.objectContaining({
      url: translationsUrl, data: { target_languages: ["hi", "ml"] },
    })]);
    view.unmount();
    act(() => { store.dispatch(aiStudioApi.util.resetApiState()); });
    view = render(studio());
    panel = within(screen.getByRole("tabpanel", { name: "Translations" }));
    expect(await panel.findByText("Hindi · Running")).toBeVisible();
    records = [first];
    job = {
      ...job!, status: "completed", results: [
        { language: "hi", status: "ok", cached: false, translation_id: first.id },
        { language: "ml", status: "error", code: "model_unavailable" },
      ],
    };
    expect(await panel.findByText(first.subject, {}, { timeout: 7000 })).toHaveAttribute("dir", "auto");
    expect(panel.getByText(first.content).closest("[lang]")).toHaveAttribute("lang", "hi");
    expect(panel.getByText(/local model could not be loaded/)).toBeVisible();
    expect(panel.getByRole("button", { name: "Retry failed languages" })).toBeVisible();

    const notes = await panel.findByRole("textbox", { name: "Reviewer notes (optional)" });
    fireEvent.change(notes, { target: { value: "Use a shorter message." } });
    fireEvent.click(panel.getByRole("button", { name: "Needs Changes" }));
    await waitFor(() => expect(panel.getByText("Needs changes", { exact: true })).toBeVisible());

    fireEvent.click(await panel.findByRole("button", { name: "Edit translation" }));
    const updated = "नमस्कार {{recipient_name}}। पुस्तकालय खुला है।";
    fireEvent.change(panel.getByRole("textbox", { name: "Message" }), { target: { value: updated } });
    fireEvent.click(panel.getByRole("button", { name: "Save revision" }));
    expect(await panel.findByText(updated, { selector: "dd" })).toBeVisible();
    expect(writes(requests)).toContainEqual(expect.objectContaining({
      url: `${translationsUrl}/201/revisions`, method: "POST", data: { content: updated },
    }));
    await waitFor(() => expect(panel.getByRole("button", { name: "Accept" })).toBeEnabled());
    fireEvent.change(panel.getByRole("textbox", { name: "Reviewer notes (optional)" }), { target: { value: "Ready to use." } });
    fireEvent.click(panel.getByRole("button", { name: "Accept" }));
    expect(await panel.findByText("Accepted", { exact: true })).toBeVisible();

    view.unmount();
    act(() => { store.dispatch(aiStudioApi.util.resetApiState()); });
    render(studio());
    const restored = within(screen.getByRole("tabpanel", { name: "Translations" }));
    expect(await restored.findByText(updated)).toBeVisible();
    expect(restored.getByText("Accepted", { exact: true })).toBeVisible();
    expect(restored.getByRole("textbox", { name: "Reviewer notes (optional)" })).toHaveValue("Ready to use.");
    fireEvent.change(restored.getByLabelText("Translation versions"), { target: { value: "201" } });
    expect(restored.getByText("Previous translation revision")).toBeVisible();
    expect(restored.getByText("Use a shorter message.")).toBeVisible();
    expect(restored.queryByRole("button", { name: "Accept" })).not.toBeInTheDocument();
    fireEvent.change(restored.getByLabelText("Translation versions"), { target: { value: "202" } });
    act(() => { store.dispatch(setAuthTokens({ accessToken: "owner-test", user: profile })); });
    expect(restored.getByRole("button", { name: "Edit translation" })).toBeVisible();
    expect(restored.queryByRole("button", { name: "Accept" })).not.toBeInTheDocument();
    expect(restored.getByText("Ready to use.")).toBeVisible();
  }, 15000);

  it("shows stale translations in an older English draft without translation or review writes", async () => {
    const stale = {
      ...original, id: 201, subject: "പഴയ വിവർത്തനം", language: "ml", source_version: original.version,
      review_status: "pending", review_notes: "", is_latest: true, stale: true,
    };
    const requests = mockApi({
      saved: [revision, original],
      translation: (config) => config.url?.includes("/jobs") ? response({ job: null }) : response({
        results: config.url?.includes(`/${original.id}/translations`) ? [stale] : [], count: 1, next: null, previous: null,
      }),
    });
    render(studio());
    fireEvent.click(screen.getByRole("tab", { name: "Translations" }));
    const panel = within(screen.getByRole("tabpanel", { name: "Translations" }));
    fireEvent.change(await panel.findByLabelText("English source draft"), { target: { value: original.id } });
    expect(await panel.findByText(stale.subject)).toBeVisible();
    expect(panel.getByText("Stale translation", { exact: true })).toBeVisible();
    expect(panel.getByRole("button", { name: "Translate" })).toBeDisabled();
    expect(panel.queryByRole("button", { name: "Edit translation" })).not.toBeInTheDocument();
    expect(panel.queryByRole("button", { name: "Accept" })).not.toBeInTheDocument();
    expect(writes(requests)).toEqual([]);
  });

  it("generates only on request, saves the correct options, and copies channel content", async () => {
    const request = mockApi({ saved: [], mutation: () => response(original) });
    const clipboard = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText: clipboard } });
    render(studio());

    expect(await screen.findByText("There are no saved drafts for this campaign.")).toBeVisible();
    expect(writes(request)).toEqual([]);
    fireEvent.change(screen.getByLabelText("Content type"), { target: { value: "announcement" } });
    fireEvent.change(screen.getByLabelText("Channel hint"), { target: { value: "EMAIL" } });
    fireEvent.change(screen.getByLabelText("Instructions (optional)"), { target: { value: " Mention the start day. " } });
    fireEvent.click(screen.getByRole("button", { name: "Generate" }));
    expect(await screen.findByText(original.subject)).toBeVisible();
    expect(writes(request)).toEqual([expect.objectContaining({
      url: "/campaigns/7/generate",
      method: "POST",
      timeout: AI_GENERATION_TIMEOUT_MS,
      data: { prompt_type: "announcement", channels: ["EMAIL"], instructions: "Mention the start day." },
      headers: { "Idempotency-Key": expect.any(String) },
    })]);
    fireEvent.change(screen.getByLabelText("Preview channel"), { target: { value: "EMAIL" } });
    fireEvent.click(screen.getByRole("button", { name: "Copy subject" }));
    await waitFor(() => expect(clipboard).toHaveBeenCalledWith(original.variants[0].subject));
    fireEvent.click(screen.getByRole("button", { name: "Copy message" }));
    await waitFor(() => expect(clipboard).toHaveBeenLastCalledWith(original.variants[0].content));
  });

  it("saves a manual successor, regenerates explicitly, and leaves older versions readable", async () => {
    const request = mockApi({
      mutation: (config) => config.method === "PATCH" ? response(revision, 201) : response(regenerated, 201),
    });
    render(studio());

    fireEvent.click(await screen.findByRole("button", { name: "Edit draft" }));
    fireEvent.change(screen.getByLabelText("Subject"), { target: { value: revision.subject } });
    fireEvent.change(screen.getByLabelText("Message"), { target: { value: revision.content } });
    expect(screen.getByRole("button", { name: "Regenerate" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Save revision" }));
    expect(await screen.findByText(revision.subject)).toBeVisible();
    expect(writes(request)[0]).toMatchObject({
      url: "/campaigns/7/generated-content/101",
      method: "PATCH",
      data: { subject: revision.subject, content: revision.content },
    });
    const regenerate = screen.getByRole("button", { name: "Regenerate" });
    await waitFor(() => expect(regenerate).toBeEnabled());
    fireEvent.click(regenerate);
    expect(await screen.findByText(regenerated.subject)).toBeVisible();
    expect(writes(request)[1]).toMatchObject({
      url: "/campaigns/7/generated-content/102/regenerate",
      method: "POST",
      timeout: AI_GENERATION_TIMEOUT_MS,
      data: {},
    });

    const history = screen.getByRole("region", { name: "Version history" });
    fireEvent.click(within(history).getByRole("button", { name: /Version 1/ }));
    expect(await screen.findByText(original.subject)).toBeVisible();
    expect(screen.queryByRole("button", { name: "Edit draft" })).not.toBeInTheDocument();
    expect(regenerate).toBeDisabled();
  });

  it("shares one pending generation and one saved history across the campaign tab and studio", async () => {
    const generation = Promise.withResolvers<AxiosResponse>();
    const request = mockApi({
      saved: [],
      mutation: (config) => config.url?.endsWith("/regenerate")
        ? response({ ...regenerated, parent_id: 101, version: 2 }, 201)
        : generation.promise,
    });
    const view = render(campaignPanel());
    expect(await screen.findByText("There are no saved drafts for this campaign.")).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Generate Campaign Copy" }));
    await waitFor(() => expect(writes(request)).toHaveLength(1));

    view.rerender(studio());
    const busy = await screen.findByRole("button", { name: "Generating…" });
    expect(busy).toBeDisabled();
    fireEvent.click(busy);
    expect(writes(request)).toHaveLength(1);
    generation.resolve(response(original));
    expect(await screen.findByText(original.subject)).toBeVisible();

    const regenerate = screen.getByRole("button", { name: "Regenerate" });
    await waitFor(() => expect(regenerate).toBeEnabled());
    fireEvent.click(regenerate);
    expect(await screen.findByText(regenerated.subject)).toBeVisible();
    await waitFor(() => expect(within(screen.getByRole("region", { name: "Version history" }))
      .getByRole("button", { name: /Weekday library opening/ })).toBeVisible());
    view.rerender(campaignPanel());
    expect(await screen.findByText(regenerated.subject)).toBeVisible();
    expect(writes(request)).toHaveLength(2);
    expect(request.mock.calls.filter(([config]) => config.url === "/campaigns/7/generated-content")).toHaveLength(3);
  });

  it.each(["shorten", "expand"] as const)("keeps the campaign %s action on the shared writer", async (action) => {
    const request = mockApi({ mutation: () => response({ ...original, id: 104, subject: "Refined library copy" }) });
    render(campaignPanel());
    expect(await screen.findByText(original.subject)).toBeVisible();
    fireEvent.change(screen.getByLabelText("Tone"), { target: { value: "formal" } });
    fireEvent.click(screen.getByRole("button", { name: new RegExp(`^${action}$`, "i") }));
    expect(await screen.findByText("Refined library copy")).toBeVisible();
    expect(writes(request)).toEqual([expect.objectContaining({
      url: "/campaigns/7/generate",
      data: { action_type: action, tone: "formal" },
    })]);
  });

  it.each([
    { status: "APPROVED" as const, status_display: "Approved" },
    { status: "CANCELLED" as const, status_display: "Cancelled" },
  ])("shows saved content with read-only permissions (%j)", async (override) => {
    const request = mockApi({ current: { ...campaign, ...override } });
    render(studio());
    expect(await screen.findByText(original.subject)).toBeVisible();
    expect(screen.getByText("Read-only workspace")).toBeVisible();
    expect(screen.queryByRole("button", { name: "Generate" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Edit draft" })).not.toBeInTheDocument();
    expect(writes(request)).toEqual([]);
  });

  it("honors Retry-After, permits manual editing, and reuses the key on an explicit retry", async () => {
    let attempts = 0;
    const request = mockApi({
      mutation: () => {
        if (++attempts === 1) throw mockError(429, "throttled", "Retry later", { "retry-after": "2" });
        return response({ ...original, id: 104 });
      },
    });
    const view = render(studio());
    expect(await screen.findByText(original.subject)).toBeVisible();
    const generate = screen.getByRole("button", { name: "Generate" });
    fireEvent.click(generate);
    expect(await screen.findByText("Gemini quota reached")).toBeVisible();
    expect(generate).toBeDisabled();
    expect(screen.getByRole("button", { name: "Edit draft" })).toBeEnabled();
    view.rerender(campaignPanel());
    const campaignGenerate = screen.getByRole("button", { name: "Generate Campaign Copy" });
    expect(campaignGenerate).toBeDisabled();
    await waitFor(() => expect(campaignGenerate).toBeEnabled(), { timeout: 5000 });
    expect(writes(request)).toHaveLength(1);
    fireEvent.click(campaignGenerate);
    await waitFor(() => expect(writes(request)).toHaveLength(2));
    expect(writes(request)[1].headers).toEqual(writes(request)[0].headers);
  });

  it.each([
    [429, "gemini_quota_exhausted", "Gemini’s project quota is exhausted."],
    [503, "gemini_unavailable", "Gemini is temporarily unavailable."],
  ])("shows the provider error on the campaign generation panel (%s)", async (status, code, message) => {
    const request = mockApi({ mutation: () => { throw mockError(status, code, message); } });
    render(campaignPanel());
    const generate = await screen.findByRole("button", { name: "Generate Campaign Copy" });
    fireEvent.click(generate);
    expect(await screen.findByRole("alert")).toHaveTextContent(message);
    expect(generate).toBeEnabled();
    expect(writes(request)).toHaveLength(1);
  });

  it("keeps typed changes after a failed save and shows the backend error", async () => {
    mockApi({ mutation: () => { throw mockError(400, "validation_error", "Unknown placeholder."); } });
    render(studio());
    fireEvent.click(await screen.findByRole("button", { name: "Edit draft" }));
    fireEvent.change(screen.getByLabelText("Message"), { target: { value: "Hello {{unknown}}" } });
    fireEvent.click(screen.getByRole("button", { name: "Save revision" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Unknown placeholder.");
    expect(screen.getByLabelText("Message")).toHaveValue("Hello {{unknown}}");
  });

  it.each(["ERR_NETWORK", "ETIMEDOUT"])("keeps the request key after a transport failure (%s)", async (code) => {
    let attempts = 0;
    const request = mockApi({
      mutation: () => {
        if (++attempts === 1) throw new AxiosError("mock transport failure", code);
        return response({ ...original, id: 104, subject: "Recovered draft" });
      },
    });
    render(campaignPanel());
    expect(await screen.findByText(original.subject)).toBeVisible();
    const generate = screen.getByRole("button", { name: "Generate Campaign Copy" });
    fireEvent.click(generate);
    expect(await screen.findByRole("alert")).toHaveTextContent(/Retry with the same options here/);
    expect(writes(request)).toHaveLength(1);
    fireEvent.click(generate);
    expect(await screen.findByText("Recovered draft")).toBeVisible();
    expect(writes(request)[1].headers).toEqual(writes(request)[0].headers);
  });

  it("clears cached drafts when the session ends", async () => {
    mockApi();
    render(studio());
    expect(await screen.findByText(original.subject)).toBeVisible();
    act(() => { store.dispatch(clearAuth()); });
    const cached = aiStudioApi.endpoints.draftHistory.select(7)(store.getState());
    expect(cached.data).toBeUndefined();
    expect(screen.queryByText(original.subject)).not.toBeInTheDocument();
  });
});

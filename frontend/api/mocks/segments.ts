import { http, HttpResponse } from "msw";
import type { Segment, SegmentPreview, SegmentRules } from "@/types/segments";

// ---------------------------------------------------------------------------
// Segment fixtures
// ---------------------------------------------------------------------------

export const MOCK_SEGMENTS: Segment[] = [
  {
    id: 1,
    name: "Young Women MH",
    description: "Women under 30 in Maharashtra",
    rules: {
      version: 1,
      filters: { age_max: 30, genders: ["FEMALE"], state_ids: [14] },
    },
    rules_version: 1,
    is_active: true,
    last_count: 1240,
    last_count_at: "2026-03-10T10:00:00Z",
    created_by: 1,
    created_by_name: "Admin User",
    created_at: "2026-03-01T09:00:00Z",
    updated_at: "2026-03-10T10:00:00Z",
    rules_summary: "Age any–30; Gender: FEMALE; States: 1 selected",
  },
  {
    id: 2,
    name: "Karnataka Teachers",
    description: "Teachers in Karnataka",
    rules: {
      version: 1,
      filters: {
        genders: ["FEMALE", "MALE"],
        state_ids: [11],
        occupation_ids: [3],
      },
    },
    rules_version: 1,
    is_active: true,
    last_count: 890,
    last_count_at: "2026-03-05T11:00:00Z",
    created_by: 1,
    created_by_name: "Admin User",
    created_at: "2026-02-20T09:00:00Z",
    updated_at: "2026-03-05T11:00:00Z",
    rules_summary: "Gender: FEMALE, MALE; States: 1 selected; Occupations: 1 selected",
  },
  {
    id: 3,
    name: "Opted-Out Archive",
    description: "Archived segment",
    rules: { version: 1, filters: {} },
    rules_version: 1,
    is_active: false,
    last_count: 0,
    last_count_at: "2026-01-15T09:00:00Z",
    created_by: 1,
    created_by_name: "Admin User",
    created_at: "2026-01-10T09:00:00Z",
    updated_at: "2026-01-15T09:00:00Z",
  },
];

let nextSegmentId = MOCK_SEGMENTS.length + 1;
const segmentDb = [...MOCK_SEGMENTS];

function findSegment(id: number) {
  return segmentDb.find((s) => s.id === id);
}

// ---------------------------------------------------------------------------
// Handlers
// ---------------------------------------------------------------------------

export const segmentsHandlers = [
  // GET /api/v1/segments — paginated list (default active-only)
  http.get("/api/v1/segments", async ({ request }) => {
    const url = new URL(request.url);
    const isActive = url.searchParams.get("is_active");
    const search = (url.searchParams.get("search") || "").trim().toLowerCase();
    const page = Number(url.searchParams.get("page")) || 1;
    const pageSize = Number(url.searchParams.get("page_size")) || 20;

    const filtered = segmentDb.filter((s) => {
      if (isActive !== null) {
        const wantActive = isActive.toLowerCase() === "true";
        if (s.is_active !== wantActive) return false;
      }
      if (search && !s.name.toLowerCase().includes(search)) return false;
      return true;
    });

    const total = filtered.length;
    const start = (page - 1) * pageSize;
    const results = filtered.slice(start, start + pageSize);

    return HttpResponse.json(
      { count: total, next: start + pageSize < total ? null : null, previous: page > 1 ? null : null, results },
      { status: 200 }
    );
  }),

  // POST /api/v1/segments — create
  http.post("/api/v1/segments", async ({ request }) => {
    const body = (await request.json()) as {
      name?: string;
      description?: string;
      rules?: SegmentRules;
      is_active?: boolean;
    };
    if (!body.name) {
      return HttpResponse.json(
        { error: { code: "validation_error", message: "Name is required.", details: { name: ["Name is required."] } } },
        { status: 400 }
      );
    }
    if (segmentDb.some((s) => s.name.toLowerCase() === body.name!.toLowerCase())) {
      return HttpResponse.json(
        { error: { code: "validation_error", message: "A segment with this name already exists.", details: { name: ["A segment with this name already exists."] } } },
        { status: 400 }
      );
    }
    const segment: Segment = {
      id: nextSegmentId++,
      name: body.name,
      description: body.description ?? "",
      rules: body.rules ?? { version: 1, filters: {} },
      rules_version: body.rules?.version ?? 1,
      is_active: body.is_active ?? true,
      last_count: 420,
      last_count_at: new Date().toISOString(),
      created_by: 1,
      created_by_name: "Admin User",
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };
    segmentDb.push(segment);
    return HttpResponse.json(segment, { status: 201 });
  }),

  // GET /api/v1/segments/{id}
  http.get("/api/v1/segments/:id", ({ params }) => {
    const segment = findSegment(Number(params.id));
    if (!segment) {
      return HttpResponse.json(
        { error: { code: "not_found", message: "Segment not found.", details: {} } },
        { status: 404 }
      );
    }
    return HttpResponse.json(segment, { status: 200 });
  }),

  // PATCH /api/v1/segments/{id}
  http.patch("/api/v1/segments/:id", async ({ params, request }) => {
    const segment = findSegment(Number(params.id));
    if (!segment) {
      return HttpResponse.json(
        { error: { code: "not_found", message: "Segment not found.", details: {} } },
        { status: 404 }
      );
    }
    const body = (await request.json()) as Partial<Segment>;
    Object.assign(segment, body);
    segment.updated_at = new Date().toISOString();
    if (body.rules) segment.rules = body.rules;
    return HttpResponse.json(segment, { status: 200 });
  }),

  // DELETE /api/v1/segments/{id}
  http.delete("/api/v1/segments/:id", ({ params }) => {
    const index = segmentDb.findIndex((s) => s.id === Number(params.id));
    if (index === -1) {
      return HttpResponse.json(
        { error: { code: "not_found", message: "Segment not found.", details: {} } },
        { status: 404 }
      );
    }
    segmentDb.splice(index, 1);
    return new HttpResponse(null, { status: 204 });
  }),

  // POST /api/v1/segments/{id}/duplicate
  http.post("/api/v1/segments/:id/duplicate", ({ params }) => {
    const source = findSegment(Number(params.id));
    if (!source) {
      return HttpResponse.json(
        { error: { code: "not_found", message: "Segment not found.", details: {} } },
        { status: 404 }
      );
    }
    const copy: Segment = {
      ...source,
      id: nextSegmentId++,
      name: `Copy of ${source.name}`,
      last_count: null,
      last_count_at: null,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };
    segmentDb.push(copy);
    return HttpResponse.json(copy, { status: 201 });
  }),

  // POST /api/v1/segments/{id}/recount
  http.post("/api/v1/segments/:id/recount", ({ params }) => {
    const segment = findSegment(Number(params.id));
    if (!segment) {
      return HttpResponse.json(
        { error: { code: "not_found", message: "Segment not found.", details: {} } },
        { status: 404 }
      );
    }
    segment.last_count = 1240;
    segment.last_count_at = new Date().toISOString();
    segment.updated_at = new Date().toISOString();
    return HttpResponse.json(segment, { status: 200 });
  }),

  // POST /api/v1/segments/preview
  http.post("/api/v1/segments/preview", async ({ request }) => {
    await request.json();
    return HttpResponse.json<SegmentPreview>(
      {
        count: 312,
        by_language: [
          { code: "hi", name: "Hindi", count: 140 },
          { code: "en", name: "English", count: 120 },
          { code: "mr", name: "Marathi", count: 52 },
        ],
        by_state: [
          { id: 14, name: "Maharashtra", count: 210 },
          { id: 11, name: "Karnataka", count: 102 },
        ],
        reach_by_channel: { email: 250, sms: 300, whatsapp: 290 },
      },
      { status: 200 }
    );
  }),

  // GET /api/v1/segments/{id}/members
  http.get("/api/v1/segments/:id/members", ({ params, request }) => {
    const segment = findSegment(Number(params.id));
    if (!segment) {
      return HttpResponse.json(
        { error: { code: "not_found", message: "Segment not found.", details: {} } },
        { status: 404 }
      );
    }
    const url = new URL(request.url);
    const page = Number(url.searchParams.get("page")) || 1;
    const pageSize = Number(url.searchParams.get("page_size")) || 20;
    const results = [
      {
        id: 1,
        full_name: "Priya Sharma",
        email: "priya.sharma@example.com",
        phone: "+919876543210",
        age: 36,
        gender: "FEMALE",
        preferred_language: { code: "hi", name: "Hindi", native_name: "हिन्दी", is_rtl: false },
        state: { id: 32, code: "DL", name: "Delhi" },
        district: { id: 303, name: "New Delhi", state_id: 32 },
        city: "New Delhi",
        occupation: { id: 1, name: "Government Employee" },
        department: { id: 1, name: "Public Health", code: "PH" },
        designation: "Senior Officer",
        organization_name: "Ministry of Health",
        is_active: true,
        is_unsubscribed: false,
        consent_given: true,
        consent_email: true,
        consent_sms: true,
        consent_whatsapp: true,
        consent_push: false,
        source: "MANUAL",
        created_at: "2026-01-10T09:00:00Z",
        updated_at: "2026-01-10T09:00:00Z",
      },
    ];
    return HttpResponse.json(
      { count: results.length, next: null, previous: null, results },
      { status: 200 }
    );
  }),
];

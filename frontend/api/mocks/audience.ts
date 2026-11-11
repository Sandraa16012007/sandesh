import { http, HttpResponse } from "msw";
import type {
  AudienceGender,
  AudienceMember,
  AudienceMemberListItem,
  AudienceStats,
  Department,
  District,
  Language,
  Occupation,
  PaginatedAudience,
  State,
} from "@/types/audience";

// ---------------------------------------------------------------------------
// Master data fixtures
// ---------------------------------------------------------------------------

export const MOCK_LANGUAGES: Language[] = [
  { code: "en", name: "English", native_name: "English", script: "Latin", is_rtl: false, is_active: true, sort_order: 1 },
  { code: "hi", name: "Hindi", native_name: "हिन्दी", script: "Devanagari", is_rtl: false, is_active: true, sort_order: 2 },
  { code: "mr", name: "Marathi", native_name: "मराठी", script: "Devanagari", is_rtl: false, is_active: true, sort_order: 3 },
  { code: "ml", name: "Malayalam", native_name: "മലയാളം", script: "Malayalam", is_rtl: false, is_active: true, sort_order: 4 },
  { code: "ur", name: "Urdu", native_name: "اردو", script: "Perso-Arabic", is_rtl: true, is_active: true, sort_order: 5 },
  { code: "bn", name: "Bengali", native_name: "বাংলা", script: "Bengali", is_rtl: false, is_active: true, sort_order: 6 },
  { code: "te", name: "Telugu", native_name: "తెలుగు", script: "Telugu", is_rtl: false, is_active: true, sort_order: 7 },
  { code: "ta", name: "Tamil", native_name: "தமிழ்", script: "Tamil", is_rtl: false, is_active: true, sort_order: 8 },
  { code: "gu", name: "Gujarati", native_name: "ગુજરાતી", script: "Gujarati", is_rtl: false, is_active: true, sort_order: 9 },
  { code: "kn", name: "Kannada", native_name: "ಕನ್ನಡ", script: "Kannada", is_rtl: false, is_active: true, sort_order: 10 },
  { code: "or", name: "Odia", native_name: "ଓଡ଼ିଆ", script: "Odia", is_rtl: false, is_active: true, sort_order: 11 },
  { code: "pa", name: "Punjabi", native_name: "ਪੰਜਾਬੀ", script: "Gurmukhi", is_rtl: false, is_active: true, sort_order: 12 },
  { code: "as", name: "Assamese", native_name: "অসমীয়া", script: "Bengali-Assamese", is_rtl: false, is_active: true, sort_order: 13 },
];

export const MOCK_STATES: State[] = [
  { id: 12, code: "KL", name: "Kerala", type: "STATE" },
  { id: 14, code: "MH", name: "Maharashtra", type: "STATE" },
  { id: 26, code: "UP", name: "Uttar Pradesh", type: "STATE" },
  { id: 32, code: "DL", name: "Delhi", type: "UT" },
  { id: 11, code: "KA", name: "Karnataka", type: "STATE" },
  { id: 23, code: "TN", name: "Tamil Nadu", type: "STATE" },
];

export const MOCK_DISTRICTS: Record<number, District[]> = {
  12: [
    { id: 201, state_id: 12, name: "Thiruvananthapuram", lgd_code: "KL-TH" },
    { id: 202, state_id: 12, name: "Ernakulam", lgd_code: "KL-EK" },
  ],
  14: [
    { id: 101, state_id: 14, name: "Mumbai", lgd_code: "MH-MU" },
    { id: 102, state_id: 14, name: "Pune", lgd_code: "MH-PU" },
  ],
  26: [{ id: 401, state_id: 26, name: "Lucknow", lgd_code: "UP-LK" }],
  32: [
    { id: 303, state_id: 32, name: "New Delhi", lgd_code: "DL-ND" },
    { id: 304, state_id: 32, name: "South Delhi", lgd_code: "DL-SD" },
  ],
  11: [{ id: 501, state_id: 11, name: "Bengaluru Urban", lgd_code: "KA-BU" }],
  23: [{ id: 601, state_id: 23, name: "Chennai", lgd_code: "TN-CH" }],
};

export const MOCK_OCCUPATIONS: Occupation[] = [
  { id: 1, name: "Government Employee", sort_order: 1, is_active: true },
  { id: 2, name: "Healthcare Worker", sort_order: 2, is_active: true },
  { id: 3, name: "Teacher/Educator", sort_order: 3, is_active: true },
  { id: 4, name: "Farmer", sort_order: 4, is_active: true },
  { id: 5, name: "Self-Employed/Business", sort_order: 5, is_active: true },
  { id: 6, name: "Student", sort_order: 6, is_active: true },
  { id: 7, name: "Homemaker", sort_order: 7, is_active: true },
  { id: 8, name: "Daily Wage Worker", sort_order: 8, is_active: true },
  { id: 9, name: "NGO/Social Worker", sort_order: 9, is_active: true },
  { id: 10, name: "Retired", sort_order: 10, is_active: true },
  { id: 11, name: "Other", sort_order: 11, is_active: true },
];

export const MOCK_DEPARTMENTS: Department[] = [
  { id: 1, name: "Public Health", code: "PH", organization_id: 1, parent_id: null, is_active: true },
  { id: 2, name: "Education", code: "EDU", organization_id: 1, parent_id: null, is_active: true },
  { id: 3, name: "Communications", code: "COMM", organization_id: 1, parent_id: null, is_active: true },
];

// ---------------------------------------------------------------------------
// Audience member fixtures
// ---------------------------------------------------------------------------

function lang(code: string) {
  const match = MOCK_LANGUAGES.find((l) => l.code === code)!;
  return { code: match.code, name: match.name, native_name: match.native_name, is_rtl: match.is_rtl };
}

function state(id: number) {
  const match = MOCK_STATES.find((s) => s.id === id)!;
  return { id: match.id, code: match.code, name: match.name };
}

function district(id: number | null) {
  if (!id) return null;
  for (const list of Object.values(MOCK_DISTRICTS)) {
    const match = list.find((d) => d.id === id);
    if (match) return { id: match.id, name: match.name, state_id: match.state_id };
  }
  return null;
}

function occupation(id: number | null) {
  if (!id) return null;
  const match = MOCK_OCCUPATIONS.find((o) => o.id === id);
  return match ? { id: match.id, name: match.name } : null;
}

function department(id: number | null) {
  if (!id) return null;
  const match = MOCK_DEPARTMENTS.find((d) => d.id === id);
  return match ? { id: match.id, name: match.name, code: match.code } : null;
}

let nextId = 100;

const audienceDb: AudienceMember[] = [
  {
    id: 1,
    full_name: "Priya Sharma",
    email: "priya.sharma@example.com",
    phone: "+919876543210",
    age: 36,
    date_of_birth: "1990-05-15",
    gender: "FEMALE",
    preferred_language: lang("hi"),
    state: state(32),
    district: district(303),
    city: "New Delhi",
    occupation: occupation(1),
    department: department(1),
    designation: "Senior Officer",
    organization_name: "Ministry of Health",
    is_active: true,
    is_unsubscribed: false,
    consent_given: true,
    consent_source: "Registration form 2026",
    consent_recorded_at: "2026-01-10T09:00:00Z",
    consent_email: true,
    consent_sms: true,
    consent_whatsapp: true,
    consent_push: false,
    source: "MANUAL",
    deactivated_at: null,
    unsubscribed_at: null,
    engagement_score: null,
    last_engaged_at: null,
    created_by: 1,
    created_at: "2026-01-10T09:00:00Z",
    updated_at: "2026-01-10T09:00:00Z",
  },
  {
    id: 2,
    full_name: "Ramesh Kumar",
    email: "ramesh.kumar@example.com",
    phone: "+919876543211",
    age: 40,
    date_of_birth: "1985-11-20",
    gender: "MALE",
    preferred_language: lang("mr"),
    state: state(14),
    district: district(101),
    city: "Mumbai",
    occupation: occupation(4),
    department: null,
    designation: "Farmer",
    organization_name: "",
    is_active: true,
    is_unsubscribed: false,
    consent_given: true,
    consent_source: "SMS opt-in",
    consent_recorded_at: "2026-02-05T10:00:00Z",
    consent_email: false,
    consent_sms: true,
    consent_whatsapp: true,
    consent_push: false,
    source: "MANUAL",
    deactivated_at: null,
    unsubscribed_at: null,
    engagement_score: null,
    last_engaged_at: null,
    created_by: 1,
    created_at: "2026-02-05T10:00:00Z",
    updated_at: "2026-02-05T10:00:00Z",
  },
  {
    id: 3,
    full_name: "Ananya Krishnan",
    email: "ananya@example.com",
    phone: "+919876543212",
    age: 30,
    date_of_birth: "1995-03-08",
    gender: "FEMALE",
    preferred_language: lang("ml"),
    state: state(12),
    district: district(201),
    city: "Thiruvananthapuram",
    occupation: occupation(3),
    department: department(2),
    designation: "Primary Teacher",
    organization_name: "State School System",
    is_active: false,
    is_unsubscribed: false,
    consent_given: false,
    consent_source: "",
    consent_recorded_at: null,
    consent_email: false,
    consent_sms: false,
    consent_whatsapp: false,
    consent_push: false,
    source: "MANUAL",
    deactivated_at: "2026-03-10T08:00:00Z",
    unsubscribed_at: null,
    engagement_score: null,
    last_engaged_at: null,
    created_by: 1,
    created_at: "2026-03-01T08:00:00Z",
    updated_at: "2026-03-10T08:00:00Z",
  },
  {
    id: 4,
    full_name: "Mohammed Ali",
    email: null,
    phone: "+919876543213",
    age: 47,
    date_of_birth: "1978-07-25",
    gender: "MALE",
    preferred_language: lang("ur"),
    state: state(26),
    district: null,
    city: "Lucknow",
    occupation: occupation(8),
    department: null,
    designation: "",
    organization_name: "",
    is_active: true,
    is_unsubscribed: true,
    consent_given: true,
    consent_source: "Verbal consent",
    consent_recorded_at: "2026-01-20T11:00:00Z",
    consent_email: false,
    consent_sms: true,
    consent_whatsapp: false,
    consent_push: false,
    source: "MANUAL",
    deactivated_at: null,
    unsubscribed_at: "2026-04-10T11:00:00Z",
    engagement_score: null,
    last_engaged_at: null,
    created_by: 1,
    created_at: "2026-01-20T11:00:00Z",
    updated_at: "2026-04-10T11:00:00Z",
  },
  {
    id: 5,
    full_name: "Kavya Reddy",
    email: "kavya.reddy@example.com",
    phone: "+919876543214",
    age: 27,
    date_of_birth: "1998-09-02",
    gender: "FEMALE",
    preferred_language: lang("te"),
    state: state(11),
    district: district(501),
    city: "Bengaluru",
    occupation: occupation(2),
    department: department(1),
    designation: "Staff Nurse",
    organization_name: "City Hospital",
    is_active: true,
    is_unsubscribed: false,
    consent_given: true,
    consent_source: "Community camp",
    consent_recorded_at: "2026-05-12T07:30:00Z",
    consent_email: true,
    consent_sms: true,
    consent_whatsapp: false,
    consent_push: true,
    source: "MANUAL",
    deactivated_at: null,
    unsubscribed_at: null,
    engagement_score: null,
    last_engaged_at: null,
    created_by: 1,
    created_at: "2026-05-12T07:30:00Z",
    updated_at: "2026-05-12T07:30:00Z",
  },
];

function toListItem(m: AudienceMember): AudienceMemberListItem {
  const {
    date_of_birth,
    consent_source,
    consent_recorded_at,
    deactivated_at,
    unsubscribed_at,
    engagement_score,
    last_engaged_at,
    created_by,
    ...rest
  } = m;
  void date_of_birth;
  void consent_source;
  void consent_recorded_at;
  void deactivated_at;
  void unsubscribed_at;
  void engagement_score;
  void last_engaged_at;
  void created_by;
  return rest;
}

function maskEmail(email: string | null): string | null {
  if (!email) return email;
  const [local, domain] = email.split("@");
  return local ? `${local[0]}***@${domain}` : `***@${domain}`;
}

function maskPhone(phone: string | null): string | null {
  if (!phone) return phone;
  const digits = phone.replace(/\D/g, "");
  if (digits.length === 12 && digits.startsWith("91")) {
    const national = digits.slice(2);
    return `+91 ${national.slice(0, 2)}******${national.slice(-2)}`;
  }
  return phone;
}

function isCommTeamToken(request: Request): boolean {
  const auth = request.headers.get("authorization") || "";
  return auth.includes("comm_team");
}

function mask<T extends AudienceMemberListItem>(member: T, masked: boolean): T {
  if (!masked) return member;
  return { ...member, email: maskEmail(member.email), phone: maskPhone(member.phone) };
}

function ageOf(dob: string | null): number | null {
  if (!dob) return null;
  const date = new Date(dob);
  const today = new Date();
  let age = today.getFullYear() - date.getFullYear();
  const beforeBirthday =
    today.getMonth() < date.getMonth() ||
    (today.getMonth() === date.getMonth() && today.getDate() < date.getDate());
  if (beforeBirthday) age -= 1;
  return age;
}

// ---------------------------------------------------------------------------
// MSW handlers
// ---------------------------------------------------------------------------

export const audienceHandlers = [
  // GET /api/v1/audience/stats — must be registered before /:id
  http.get("/api/v1/audience/stats", ({ request }) => {
    const url = new URL(request.url);
    let results = [...audienceDb];
    const stateFilter = url.searchParams.get("state");
    const isActiveFilter = url.searchParams.get("is_active");
    if (stateFilter) results = results.filter((m) => String(m.state?.id) === stateFilter);
    if (isActiveFilter !== null) {
      const active = isActiveFilter === "true";
      results = results.filter((m) => m.is_active === active);
    }

    const stats: AudienceStats = {
      total: results.length,
      active: results.filter((m) => m.is_active).length,
      inactive: results.filter((m) => !m.is_active).length,
      opted_out: results.filter((m) => m.is_unsubscribed).length,
      no_consent: results.filter((m) => !m.consent_given).length,
      by_language: Object.values(
        results.reduce<Record<string, { code: string; name: string; count: number }>>(
          (acc, member) => {
            if (!member.preferred_language) return acc;
            const { code, name } = member.preferred_language;
            acc[code] = acc[code] ?? { code, name, count: 0 };
            acc[code].count += 1;
            return acc;
          },
          {}
        )
      ),
      by_state: Object.values(
        results.reduce<Record<string, { id: number; name: string; count: number }>>(
          (acc, member) => {
            if (!member.state) return acc;
            const key = String(member.state.id);
            acc[key] = acc[key] ?? { id: member.state.id, name: member.state.name, count: 0 };
            acc[key].count += 1;
            return acc;
          },
          {}
        )
      ),
    };
    return HttpResponse.json(stats, { status: 200 });
  }),

  // GET /api/v1/audience — paginated list
  http.get("/api/v1/audience", ({ request }) => {
    const url = new URL(request.url);
    const search = url.searchParams.get("search")?.toLowerCase() || "";
    const stateFilter = url.searchParams.get("state");
    const districtFilter = url.searchParams.get("district");
    const languageFilter = url.searchParams.get("language");
    const genderFilter = url.searchParams.get("gender");
    const occupationFilter = url.searchParams.get("occupation");
    const departmentFilter = url.searchParams.get("department");
    const isActiveFilter = url.searchParams.get("is_active");
    const consentFilter = url.searchParams.get("consent_given");
    const isUnsubscribedFilter = url.searchParams.get("is_unsubscribed");
    const ageMin = url.searchParams.get("age_min");
    const ageMax = url.searchParams.get("age_max");
    const ordering = url.searchParams.get("ordering") || "-created_at";
    const page = parseInt(url.searchParams.get("page") || "1", 10);
    const pageSize = parseInt(url.searchParams.get("page_size") || "20", 10);
    const isCT = isCommTeamToken(request);

    let results = [...audienceDb];

    if (search) {
      const digits = search.replace(/\D/g, "");
      results = results.filter(
        (m) =>
          m.full_name.toLowerCase().includes(search) ||
          m.email?.toLowerCase().includes(search) ||
          (digits.length > 0 && m.phone?.includes(digits))
      );
    }
    if (stateFilter) results = results.filter((m) => String(m.state?.id) === stateFilter);
    if (districtFilter) results = results.filter((m) => String(m.district?.id) === districtFilter);
    if (languageFilter) results = results.filter((m) => m.preferred_language?.code === languageFilter);
    if (genderFilter) results = results.filter((m) => m.gender === genderFilter);
    if (occupationFilter) results = results.filter((m) => String(m.occupation?.id) === occupationFilter);
    if (departmentFilter) results = results.filter((m) => String(m.department?.id) === departmentFilter);
    if (isActiveFilter !== null) {
      const active = isActiveFilter === "true";
      results = results.filter((m) => m.is_active === active);
    }
    if (consentFilter !== null) {
      const consented = consentFilter === "true";
      results = results.filter((m) => m.consent_given === consented);
    }
    if (isUnsubscribedFilter !== null) {
      const unsubscribed = isUnsubscribedFilter === "true";
      results = results.filter((m) => m.is_unsubscribed === unsubscribed);
    }
    if (ageMin !== null) {
      const min = parseInt(ageMin, 10);
      results = results.filter((m) => m.age !== null && m.age >= min);
    }
    if (ageMax !== null) {
      const max = parseInt(ageMax, 10);
      results = results.filter((m) => m.age !== null && m.age <= max);
    }

    const direction = ordering.startsWith("-") ? -1 : 1;
    const field = ordering.replace(/^-/, "");
    results.sort((a, b) => {
      if (field === "full_name") return a.full_name.localeCompare(b.full_name) * direction;
      if (field === "date_of_birth") {
        return String(a.date_of_birth).localeCompare(String(b.date_of_birth)) * direction;
      }
      if (field === "state") {
        return String(a.state?.name).localeCompare(String(b.state?.name)) * direction;
      }
      return (new Date(a.created_at).getTime() - new Date(b.created_at).getTime()) * direction;
    });

    const count = results.length;
    const start = (page - 1) * pageSize;
    const sliced = results
      .slice(start, start + pageSize)
      .map((m) => mask(toListItem(m), isCT));

    const response: PaginatedAudience = {
      count,
      next: start + pageSize < count ? `?page=${page + 1}` : null,
      previous: page > 1 ? `?page=${page - 1}` : null,
      results: sliced,
    };
    return HttpResponse.json(response, { status: 200 });
  }),

  // GET /api/v1/audience/{id}
  http.get("/api/v1/audience/:id", ({ request, params }) => {
    const id = parseInt(String(params.id), 10);
    const member = audienceDb.find((m) => m.id === id);
    if (!member) {
      return HttpResponse.json(
        { error: { code: "not_found", message: "Audience member not found.", details: {} } },
        { status: 404 }
      );
    }
    return HttpResponse.json(mask(member, isCommTeamToken(request)), { status: 200 });
  }),

  // POST /api/v1/audience
  http.post("/api/v1/audience", async ({ request }) => {
    const body = (await request.json()) as Record<string, unknown>;
    const email = (body.email as string | null) || null;
    const phone = (body.phone as string | null) || null;

    if (email) {
      const dup = audienceDb.find((m) => m.email?.toLowerCase() === email.toLowerCase());
      if (dup) {
        return HttpResponse.json(
          {
            error: {
              code: "duplicate",
              message: "An audience member with this email address already exists.",
              details: { email: ["An audience member with this email address already exists."] },
            },
          },
          { status: 400 }
        );
      }
    }
    if (phone) {
      const digits = phone.replace(/\D/g, "");
      const dup = audienceDb.find((m) => m.phone?.replace(/\D/g, "").endsWith(digits));
      if (dup) {
        return HttpResponse.json(
          {
            error: {
              code: "duplicate",
              message: "An audience member with this phone number already exists.",
              details: { phone: ["An audience member with this phone number already exists."] },
            },
          },
          { status: 400 }
        );
      }
    }

    const now = new Date().toISOString();
    const stateId = Number(body.state);
    const districtId = body.district ? Number(body.district) : null;
    const langCode = body.preferred_language as string;
    const normalizedPhone = phone
      ? phone.startsWith("+")
        ? phone
        : phone.replace(/\D/g, "").length === 10
          ? `+91${phone.replace(/\D/g, "")}`
          : phone
      : null;

    const newMember: AudienceMember = {
      id: ++nextId,
      full_name: body.full_name as string,
      email,
      phone: normalizedPhone,
      age: ageOf((body.date_of_birth as string | null) ?? null),
      date_of_birth: (body.date_of_birth as string | null) ?? null,
      gender: ((body.gender as AudienceGender) ?? "") || null,
      preferred_language: lang(newMemberLang(langCode)),
      state: state(stateId),
      district: district(districtId),
      city: (body.city as string) ?? "",
      occupation: occupation(body.occupation ? Number(body.occupation) : null),
      department: department(body.department ? Number(body.department) : null),
      designation: (body.designation as string) ?? "",
      organization_name: (body.organization_name as string) ?? "",
      is_active: (body.is_active as boolean) ?? true,
      is_unsubscribed: false,
      consent_given: (body.consent_given as boolean) ?? false,
      consent_source: (body.consent_source as string) ?? "",
      consent_recorded_at: body.consent_given ? now : null,
      consent_email: (body.consent_email as boolean) ?? false,
      consent_sms: (body.consent_sms as boolean) ?? false,
      consent_whatsapp: (body.consent_whatsapp as boolean) ?? false,
      consent_push: (body.consent_push as boolean) ?? false,
      source: "MANUAL",
      deactivated_at: (body.is_active as boolean) === false ? now : null,
      unsubscribed_at: null,
      engagement_score: null,
      last_engaged_at: null,
      created_by: 1,
      created_at: now,
      updated_at: now,
    };

    function newMemberLang(code: string) {
      return MOCK_LANGUAGES.some((l) => l.code === code) ? code : "en";
    }

    audienceDb.push(newMember);
    return HttpResponse.json(newMember, { status: 201 });
  }),

  // PATCH /api/v1/audience/{id}
  http.patch("/api/v1/audience/:id", async ({ params, request }) => {
    const id = parseInt(String(params.id), 10);
    const idx = audienceDb.findIndex((m) => m.id === id);
    if (idx === -1) {
      return HttpResponse.json(
        { error: { code: "not_found", message: "Audience member not found.", details: {} } },
        { status: 404 }
      );
    }
    const body = (await request.json()) as Record<string, unknown>;
    const current = audienceDb[idx];
    const stateId = body.state ? Number(body.state) : current.state?.id;
    const districtId = body.district !== undefined ? (body.district ? Number(body.district) : null) : current.district?.id ?? null;
    const langCode = (body.preferred_language as string) ?? current.preferred_language?.code ?? "en";
    const phone = body.phone !== undefined ? ((body.phone as string) || null) : current.phone;

    const updated: AudienceMember = {
      ...current,
      full_name: (body.full_name as string) ?? current.full_name,
      email: body.email !== undefined ? ((body.email as string) || null) : current.email,
      phone,
      date_of_birth: body.date_of_birth !== undefined ? ((body.date_of_birth as string) || null) : current.date_of_birth,
      age: body.date_of_birth !== undefined ? ageOf((body.date_of_birth as string) || null) : current.age,
      gender: body.gender !== undefined ? ((body.gender as AudienceGender) || null) : current.gender,
      preferred_language: lang(langCode),
      state: state(stateId ?? current.state?.id ?? 1),
      district: district(districtId),
      city: (body.city as string) ?? current.city,
      occupation: body.occupation !== undefined ? occupation(body.occupation ? Number(body.occupation) : null) : current.occupation,
      department: body.department !== undefined ? department(body.department ? Number(body.department) : null) : current.department,
      designation: (body.designation as string) ?? current.designation,
      organization_name: (body.organization_name as string) ?? current.organization_name,
      is_active: (body.is_active as boolean) ?? current.is_active,
      consent_given: (body.consent_given as boolean) ?? current.consent_given,
      consent_source: (body.consent_source as string) ?? current.consent_source,
      consent_email: (body.consent_email as boolean) ?? current.consent_email,
      consent_sms: (body.consent_sms as boolean) ?? current.consent_sms,
      consent_whatsapp: (body.consent_whatsapp as boolean) ?? current.consent_whatsapp,
      consent_push: (body.consent_push as boolean) ?? current.consent_push,
      updated_at: new Date().toISOString(),
    };
    audienceDb[idx] = updated;
    return HttpResponse.json(updated, { status: 200 });
  }),

  // DELETE /api/v1/audience/{id}
  http.delete("/api/v1/audience/:id", ({ params }) => {
    const id = parseInt(String(params.id), 10);
    const idx = audienceDb.findIndex((m) => m.id === id);
    if (idx === -1) {
      return HttpResponse.json(
        { error: { code: "not_found", message: "Audience member not found.", details: {} } },
        { status: 404 }
      );
    }
    audienceDb.splice(idx, 1);
    return new HttpResponse(null, { status: 204 });
  }),

  // POST /api/v1/audience/{id}/activate
  http.post("/api/v1/audience/:id/activate", ({ params }) => {
    const id = parseInt(String(params.id), 10);
    const idx = audienceDb.findIndex((m) => m.id === id);
    if (idx === -1) {
      return HttpResponse.json(
        { error: { code: "not_found", message: "Audience member not found.", details: {} } },
        { status: 404 }
      );
    }
    audienceDb[idx] = {
      ...audienceDb[idx],
      is_active: true,
      deactivated_at: null,
      updated_at: new Date().toISOString(),
    };
    return HttpResponse.json(audienceDb[idx], { status: 200 });
  }),

  // POST /api/v1/audience/{id}/deactivate
  http.post("/api/v1/audience/:id/deactivate", ({ params }) => {
    const id = parseInt(String(params.id), 10);
    const idx = audienceDb.findIndex((m) => m.id === id);
    if (idx === -1) {
      return HttpResponse.json(
        { error: { code: "not_found", message: "Audience member not found.", details: {} } },
        { status: 404 }
      );
    }
    audienceDb[idx] = {
      ...audienceDb[idx],
      is_active: false,
      deactivated_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };
    return HttpResponse.json(audienceDb[idx], { status: 200 });
  }),

  // POST /api/v1/audience/{id}/opt-out
  http.post("/api/v1/audience/:id/opt-out", ({ params }) => {
    const id = parseInt(String(params.id), 10);
    const idx = audienceDb.findIndex((m) => m.id === id);
    if (idx === -1) {
      return HttpResponse.json(
        { error: { code: "not_found", message: "Audience member not found.", details: {} } },
        { status: 404 }
      );
    }
    audienceDb[idx] = {
      ...audienceDb[idx],
      is_unsubscribed: true,
      unsubscribed_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };
    return HttpResponse.json(audienceDb[idx], { status: 200 });
  }),

  // GET /api/v1/meta/languages
  http.get("/api/v1/meta/languages", () => HttpResponse.json(MOCK_LANGUAGES, { status: 200 })),

  // GET /api/v1/meta/states
  http.get("/api/v1/meta/states", () => HttpResponse.json(MOCK_STATES, { status: 200 })),

  // GET /api/v1/meta/districts
  http.get("/api/v1/meta/districts", ({ request }) => {
    const url = new URL(request.url);
    const stateId = parseInt(url.searchParams.get("state") || "0", 10);
    return HttpResponse.json(MOCK_DISTRICTS[stateId] ?? [], { status: 200 });
  }),

  // GET /api/v1/meta/occupations
  http.get("/api/v1/meta/occupations", () => HttpResponse.json(MOCK_OCCUPATIONS, { status: 200 })),

  // GET /api/v1/departments
  http.get("/api/v1/departments", () => HttpResponse.json(MOCK_DEPARTMENTS, { status: 200 })),
];

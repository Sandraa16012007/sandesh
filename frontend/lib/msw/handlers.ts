import { http, HttpResponse } from "msw";
import { UserProfile } from "@/types/auth";
import { audienceHandlers } from "@/api/mocks/audience";
import { segmentsHandlers } from "@/api/mocks/segments";

export const MOCK_ADMIN_USER: UserProfile = {
  id: 1,
  email: "admin@sandesh.gov.in",
  full_name: "Dr. Rajesh Sharma",
  role: "ADMIN",
  status: "ACTIVE",
  phone: "+91-9876543210",
  designation: "Chief Health Officer",
  department: { id: 1, name: "Public Health Directorate" },
  permissions: [
    "dashboard.view",
    "users.manage",
    "org.manage",
    "audit.view",
    "audience.view",
    "audience.write",
    "audience.delete",
    "audience.import",
    "segments.view",
    "segments.write",
    "campaigns.view",
    "campaigns.create",
    "campaigns.manage",
    "templates.view",
    "templates.write",
    "templates.manage",
  ],
};

const failedAttempts: Record<string, number> = {};

export const handlers = [
  // 1. Login
  http.post("/api/v1/auth/login", async ({ request }) => {
    const body = (await request.json()) as { email?: string; password?: string };
    const email = body.email?.toLowerCase().trim() || "";
    const password = body.password || "";

    // Specific test simulation accounts
    if (email === "pending@sandesh.gov.in") {
      return HttpResponse.json(
        {
          error: {
            code: "account_pending",
            message: "Your account is pending administrator approval.",
            details: {},
          },
        },
        { status: 403 }
      );
    }

    if (email === "deactivated@sandesh.gov.in") {
      return HttpResponse.json(
        {
          error: {
            code: "account_deactivated",
            message: "Your account has been deactivated. Please contact an administrator.",
            details: {},
          },
        },
        { status: 403 }
      );
    }

    if (email === "locked@sandesh.gov.in") {
      return HttpResponse.json(
        {
          error: {
            code: "account_locked",
            message: "Account is locked due to too many failed login attempts. Please try again later.",
            details: {},
          },
        },
        { status: 403 }
      );
    }

    // Lockout simulator on repeated wrong passwords
    if (password === "wrongpassword") {
      failedAttempts[email] = (failedAttempts[email] || 0) + 1;
      if (failedAttempts[email] >= 5) {
        return HttpResponse.json(
          {
            error: {
              code: "account_locked",
              message: "Account is locked due to too many failed login attempts. Please try again later.",
              details: {},
            },
          },
          { status: 403 }
        );
      }
      return HttpResponse.json(
        {
          error: {
            code: "invalid_credentials",
            message: "Invalid email or password.",
            details: {},
          },
        },
        { status: 401 }
      );
    }

    if (password.length < 8) {
      return HttpResponse.json(
        {
          error: {
            code: "invalid_credentials",
            message: "Invalid email or password.",
            details: {},
          },
        },
        { status: 401 }
      );
    }

    // Success
    delete failedAttempts[email];
    return HttpResponse.json(
      {
        access: "mock_jwt_access_token_" + Date.now(),
        user: {
          ...MOCK_ADMIN_USER,
          email: email || MOCK_ADMIN_USER.email,
        },
      },
      {
        status: 200,
        headers: {
          "Set-Cookie":
            "refresh_token=mock_refresh_token; Path=/api/v1/auth/; HttpOnly; SameSite=Lax",
        },
      }
    );
  }),

  // 2. Register
  http.post("/api/v1/auth/register", async ({ request }) => {
    const body = (await request.json()) as {
      email?: string;
      full_name?: string;
      password?: string;
      password_confirm?: string;
    };

    const email = body.email?.toLowerCase().trim() || "";

    if (email === "existing@sandesh.gov.in") {
      return HttpResponse.json(
        {
          error: {
            code: "validation_error",
            message: "One or more fields are invalid.",
            details: {
              email: ["A user with this email address already exists."],
            },
          },
        },
        { status: 400 }
      );
    }

    if (body.password !== body.password_confirm) {
      return HttpResponse.json(
        {
          error: {
            code: "validation_error",
            message: "One or more fields are invalid.",
            details: {
              password_confirm: ["Passwords do not match."],
            },
          },
        },
        { status: 400 }
      );
    }

    return HttpResponse.json(
      {
        message:
          "Registration successful. Your account is pending administrator approval.",
      },
      { status: 201 }
    );
  }),

  // 3. Refresh
  http.post("/api/v1/auth/refresh", () => {
    return HttpResponse.json(
      {
        access: "mock_jwt_access_token_refreshed_" + Date.now(),
      },
      { status: 200 }
    );
  }),

  // 4. Logout
  http.post("/api/v1/auth/logout", () => {
    return new HttpResponse(null, {
      status: 204,
      headers: {
        "Set-Cookie":
          "refresh_token=; Path=/api/v1/auth/; Max-Age=0; HttpOnly; SameSite=Lax",
      },
    });
  }),

  // 5. Forgot Password
  http.post("/api/v1/auth/forgot-password", () => {
    return HttpResponse.json(
      {
        message:
          "If an account exists with this email address, password reset instructions have been sent.",
      },
      { status: 200 }
    );
  }),

  // 6. Set Password
  http.post("/api/v1/auth/set-password", async ({ request }) => {
    const body = (await request.json()) as {
      token?: string;
      password?: string;
      password_confirm?: string;
    };

    if (body.token === "invalid" || body.token === "expired") {
      return HttpResponse.json(
        {
          error: {
            code: "validation_error",
            message: "The password reset or invitation link is invalid or has expired.",
            details: {},
          },
        },
        { status: 400 }
      );
    }

    if (body.password !== body.password_confirm) {
      return HttpResponse.json(
        {
          error: {
            code: "validation_error",
            message: "One or more fields are invalid.",
            details: {
              password_confirm: ["Passwords do not match."],
            },
          },
        },
        { status: 400 }
      );
    }

    return HttpResponse.json(
      {
        message:
          "Your password has been successfully set. You may now sign in.",
      },
      { status: 200 }
    );
  }),

  // GET /auth/me — returns the current user's full profile + permissions
  http.get("/api/v1/auth/me", () => {
    return HttpResponse.json(MOCK_ADMIN_USER, { status: 200 });
  }),

  // GET /api/v1/health — system health status
  http.get("/api/v1/health/", () => {
    return HttpResponse.json(
      { status: "ok", database: "ok", redis: "ok", version: "1.0.0" },
      { status: 200 }
    );
  }),

  // GET /api/v1/dashboard/summary — live dashboard metrics (empty M1 state)
  http.get("/api/v1/dashboard/summary", () => {
    return HttpResponse.json(
      {
        audience: { total: 0, active: 0, eligible: 0 },
        campaigns: {
          total: 0,
          by_status: { DRAFT: 0, PENDING_APPROVAL: 0, APPROVED: 0, CANCELLED: 0 },
        },
        templates: { total: 0, active: 0 },
        languages_covered: 0,
        audience_by_language: [],
        audience_by_state: [],
        audience_growth: [],
        recent_campaigns: [],
      },
      { status: 200 }
    );
  }),

  // PATCH /auth/me — update profile fields
  http.patch("/api/v1/auth/me", async ({ request }) => {
    const body = (await request.json()) as Partial<UserProfile>;
    return HttpResponse.json({ ...MOCK_ADMIN_USER, ...body }, { status: 200 });
  }),

  // Audience, masters and departments
  ...audienceHandlers,

  // Segments
  ...segmentsHandlers,
];

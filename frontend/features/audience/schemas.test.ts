import { describe, expect, it } from "vitest";
import { audienceFormSchema, type AudienceFormData } from "./schemas";

const VALID: AudienceFormData = {
  full_name: "Asha Verma",
  email: "asha@example.org",
  phone: "",
  date_of_birth: "1990-04-12",
  gender: "FEMALE",
  state: "1",
  district: "",
  city: "Pune",
  occupation: "",
  department: "",
  designation: "",
  organization_name: "",
  preferred_language: "hi",
  consent_given: true,
  consent_source: "Registration form 2026",
  consent_email: true,
  consent_sms: false,
  consent_whatsapp: false,
  consent_push: false,
  is_active: true,
};

function errorsFor(patch: Partial<AudienceFormData>) {
  const result = audienceFormSchema.safeParse({ ...VALID, ...patch });
  if (result.success) return {};
  return result.error.flatten().fieldErrors;
}

describe("audienceFormSchema", () => {
  it("accepts a valid audience member", () => {
    expect(audienceFormSchema.safeParse(VALID).success).toBe(true);
  });

  it("requires at least one contact method", () => {
    const errors = errorsFor({ email: "", phone: "" });
    expect(errors.email?.[0]).toMatch(/email address or a phone number/i);
  });

  it("rejects future dates of birth", () => {
    const future = new Date();
    future.setFullYear(future.getFullYear() + 1);
    const errors = errorsFor({
      date_of_birth: future.toISOString().slice(0, 10),
    });
    expect(errors.date_of_birth?.[0]).toMatch(/future/i);
  });

  it("requires a consent source when consent is given", () => {
    const errors = errorsFor({ consent_source: "" });
    expect(errors.consent_source?.[0]).toMatch(/consent source is required/i);
  });

  it("rejects channel consent without overall consent", () => {
    const errors = errorsFor({ consent_given: false, consent_email: true });
    expect(errors.consent_given?.[0]).toMatch(/without overall consent/i);
  });

  it("requires a state and preferred language", () => {
    const errors = errorsFor({ state: "", preferred_language: "" });
    expect(errors.state?.[0]).toBeTruthy();
    expect(errors.preferred_language?.[0]).toBeTruthy();
  });
});

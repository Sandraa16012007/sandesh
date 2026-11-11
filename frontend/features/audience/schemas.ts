import { z } from "zod";

const optionalEmail = z
  .string()
  .trim()
  .max(254, "Email address cannot exceed 254 characters.")
  .refine(
    (value) => value === "" || /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value),
    "Enter a valid email address."
  );

export const audienceFormSchema = z
  .object({
    full_name: z
      .string()
      .trim()
      .min(2, "Full name must be at least 2 characters.")
      .max(150, "Full name cannot exceed 150 characters."),
    email: optionalEmail,
    phone: z
      .string()
      .trim()
      .max(20, "Phone number cannot exceed 20 characters."),
    date_of_birth: z.string().trim(),
    gender: z.string(),
    state: z.string().min(1, "Select a state."),
    district: z.string(),
    city: z.string().trim().max(100, "City cannot exceed 100 characters."),
    occupation: z.string(),
    department: z.string(),
    designation: z
      .string()
      .trim()
      .max(100, "Designation cannot exceed 100 characters."),
    organization_name: z
      .string()
      .trim()
      .max(200, "Organization name cannot exceed 200 characters."),
    preferred_language: z.string().min(1, "Select a preferred language."),
    consent_given: z.boolean(),
    consent_source: z
      .string()
      .trim()
      .max(200, "Consent source cannot exceed 200 characters."),
    consent_email: z.boolean(),
    consent_sms: z.boolean(),
    consent_whatsapp: z.boolean(),
    consent_push: z.boolean(),
    is_active: z.boolean(),
  })
  .superRefine((data, ctx) => {
    if (!data.email && !data.phone) {
      ctx.addIssue({
        code: "custom",
        path: ["email"],
        message: "Enter an email address or a phone number.",
      });
    }
    if (data.date_of_birth) {
      const dob = new Date(`${data.date_of_birth}T00:00:00`);
      if (Number.isNaN(dob.getTime())) {
        ctx.addIssue({
          code: "custom",
          path: ["date_of_birth"],
          message: "Enter a valid date of birth.",
        });
      } else {
        const today = new Date();
        today.setHours(0, 0, 0, 0);
        if (dob > today) {
          ctx.addIssue({
            code: "custom",
            path: ["date_of_birth"],
            message: "Date of birth cannot be in the future.",
          });
        }
      }
    }
    if (data.consent_given && !data.consent_source) {
      ctx.addIssue({
        code: "custom",
        path: ["consent_source"],
        message: "Consent source is required when consent is given.",
      });
    }
    if (
      !data.consent_given &&
      (data.consent_email ||
        data.consent_sms ||
        data.consent_whatsapp ||
        data.consent_push)
    ) {
      ctx.addIssue({
        code: "custom",
        path: ["consent_given"],
        message: "Channel consent cannot be granted without overall consent.",
      });
    }
  });

export type AudienceFormData = z.infer<typeof audienceFormSchema>;

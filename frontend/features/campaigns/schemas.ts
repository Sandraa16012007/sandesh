import { z } from "zod";

/**
 * Campaign create/edit form schema.
 *
 * Form controls work with strings (HTML inputs), so `segment` is validated as a
 * numeric string and converted to a number when the payload is built.
 */
export const campaignFormSchema = z
  .object({
    title: z
      .string()
      .trim()
      .min(1, "Campaign title is required.")
      .max(200, "Title cannot exceed 200 characters."),
    description: z
      .string()
      .trim()
      .max(1000, "Description cannot exceed 1,000 characters.")
      .default(""),
    category: z.enum(
      [
        "PUBLIC_AWARENESS",
        "HEALTH_AWARENESS",
        "EMERGENCY_ALERT",
        "EDUCATIONAL_NOTIFICATION",
        "ORGANIZATIONAL_ANNOUNCEMENT",
      ],
      { message: "Category is required." }
    ),
    objectives: z
      .string()
      .trim()
      .max(2000, "Objectives cannot exceed 2,000 characters.")
      .default(""),
    segment: z
      .string()
      .min(1, "Select a target segment.")
      .regex(/^\d+$/, "Select a valid target segment."),
    start_at: z.string().optional().default(""),
    end_at: z.string().optional().default(""),
  })
  .refine(
    (data) => {
      if (!data.start_at || !data.end_at) return true;
      return new Date(data.end_at) > new Date(data.start_at);
    },
    {
      message: "End date/time must be after start date/time.",
      path: ["end_at"],
    }
  );

export type CampaignFormData = z.infer<typeof campaignFormSchema>;

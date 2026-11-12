import { z } from "zod";

export const segmentFormSchema = z
  .object({
    name: z
      .string()
      .trim()
      .min(1, "Name is required.")
      .max(150, "Name cannot exceed 150 characters."),
    description: z
      .string()
      .trim()
      .max(1000, "Description cannot exceed 1,000 characters.")
      .optional()
      .default(""),
    rules: z
      .object({
        version: z.number().default(1),
        filters: z
          .object({
            age_min: z.number().int().nonnegative().optional(),
            age_max: z.number().int().nonnegative().optional(),
            genders: z.array(z.string()).optional(),
            languages: z.array(z.string()).optional(),
            state_ids: z.array(z.number()).optional(),
            district_ids: z.array(z.number()).optional(),
            cities: z.array(z.string()).optional(),
            occupation_ids: z.array(z.number()).optional(),
            department_ids: z.array(z.number()).optional(),
            include_sub_departments: z.boolean().optional(),
            engagement: z
              .object({
                min_score: z.number().int().min(0).max(100).optional().nullable(),
                max_score: z.number().int().min(0).max(100).optional().nullable(),
                engaged_within_days: z.number().int().nonnegative().optional().nullable(),
                never_engaged: z.boolean().optional().nullable(),
              })
              .optional(),
          })
          .optional(),
      })
      .default({ version: 1, filters: {} }),
  })
  .refine(
    (data) => {
      const { age_min, age_max } = data.rules.filters ?? {};
      if (age_min != null && age_max != null && age_min > age_max) {
        return false;
      }
      return true;
    },
    {
      message: "age_min cannot be greater than age_max.",
      path: ["rules", "filters", "age_min"],
    }
  );

export type SegmentFormData = z.infer<typeof segmentFormSchema>;

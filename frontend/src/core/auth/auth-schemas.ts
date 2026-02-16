import { z } from "zod";

export const loginSchema = z.object({
  email: z.string().email("validation.emailInvalid"),
  password: z.string().min(1, "validation.passwordRequired"),
});

export type LoginFormData = z.infer<typeof loginSchema>;

export const registerSchema = z
  .object({
    email: z.string().email("validation.emailInvalid"),
    password: z.string().min(8, "validation.passwordMin"),
    confirmPassword: z.string(),
    consent: z.boolean().refine((v) => v === true, {
      message: "validation.consentRequired",
    }),
    newsletterOptIn: z.boolean().default(false),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: "validation.passwordMismatch",
    path: ["confirmPassword"],
  });

export type RegisterFormData = z.infer<typeof registerSchema>;

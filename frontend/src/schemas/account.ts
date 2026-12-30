import { z } from "zod";

export const email = z.email("Enter a valid email address");
export const password = z
  .string()
  .min(10, "Use at least 10 characters")
  .max(128, "Use at most 128 characters");

export const registerSchema = z.object({
  display_name: z.string().trim().min(1, "Enter your name").max(80, "Use at most 80 characters"),
  email,
  password,
  age_confirmed: z.boolean().refine(Boolean, "You must be 18 or older"),
  privacy_accepted: z.boolean().refine(Boolean, "You must accept the privacy notice"),
  reward_reminders: z.boolean(),
});

export const loginSchema = z.object({ email, password: z.string().min(1, "Enter your password") });
export const emailSchema = z.object({ email });
export const newPasswordSchema = z.object({ password });
export const changePasswordSchema = z.object({
  current_password: z.string().min(1, "Enter your current password"),
  new_password: password,
});

/** Only same-site paths are accepted as a place to return to after login. */
export function safeNext(next: string | null, fallback: string): string {
  return next && /^\/(?![/\\])[^\\]*$/.test(next) ? next : fallback;
}

import { z } from "zod";

// The messages are locale keys: the form translates them, so they follow the language switch.
const email = z
  .string()
  .trim()
  .regex(/^[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+$/, "auth.eem");
const newPassword = z.string().min(8, "auth.eps");
const typedPassword = z.string().min(1, "auth.epw");

/** The sign-in form. */
export const signInSchema = z.object({ email, password: typedPassword });

/** The admin sign-in form. */
export const adminSignInSchema = signInSchema.extend({ secretWord: z.string().min(1, "auth.admin.needSecret") });

/** The sign-up form. The server also refuses common passwords and addresses that cannot get mail. */
export const signUpSchema = z.object({
  email,
  password: newPassword,
  terms: z.boolean().refine((agreed) => agreed, "auth.etm"),
  /** The person was asked "Did you mean ...?" and keeps the address as typed. */
  keepDomain: z.boolean(),
});

/** The six digits from an email. */
export const codeSchema = z.object({ code: z.string().regex(/^\d{6}$/, "auth.cdbad") });

/** The form that asks for a reset link. */
export const forgotSchema = z.object({ email });

/** The form with the new password. */
export const resetSchema = z.object({ password: newPassword });

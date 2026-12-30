import { z } from "zod";

import type { User } from "@/features/auth";

/** The most letters of the fields, as in the API's UserUpdate; the boxes take no more. */
export const LONGEST = { display_name: 100, business_name: 200, phone: 30 };

// The messages are locale keys: the form translates them, so they follow the language switch.
/** The details of the person. */
export const profileSchema = z.object({
  display_name: z.string().trim().min(1, "profile.needName").max(LONGEST.display_name),
  business_name: z.string().trim().max(LONGEST.business_name),
  phone: z.string().trim().max(LONGEST.phone),
  language: z.enum(["en", "bn"]),
});

/** What the form of the details holds. */
export type ProfileForm = z.infer<typeof profileSchema>;

/** The form of the person signed in. */
export const profileForm = (user: User): ProfileForm => ({
  display_name: user.display_name,
  business_name: user.business_name ?? "",
  phone: user.phone ?? "",
  language: user.language === "bn" ? "bn" : "en",
});

/** The password form. The server also refuses common passwords. */
export const passwordSchema = z.object({
  current: z.string().min(1, "auth.epw"),
  next: z.string().min(8, "profile.password.short"),
});

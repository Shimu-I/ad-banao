import { z } from "zod";

/**
 * The form of a message to users, with the limits of the API's NotificationSend. The errors are locale keys: the form
 * translates them, so they follow the language switch.
 */
export const messageSchema = z
  .object({
    audience: z.enum(["everyone", "one"]),
    email: z.string().trim(),
    title: z.string().trim().min(1, "admin.message.needSubject").max(160, "admin.message.longSubject"),
    body: z.string().trim().max(5000, "admin.message.longBody"),
  })
  .refine(({ audience, email }) => audience === "everyone" || email, {
    path: ["email"],
    error: "admin.message.needEmail",
  });

/** What the message form holds. */
export type MessageForm = z.infer<typeof messageSchema>;

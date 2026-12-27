import { client, unwrap } from "@/shared/api/client";
import type { components } from "@/shared/api/schema";
import { updateUser, type User } from "@/features/auth";

type Schemas = components["schemas"];

/** Change the name, business, phone or language of the person signed in. */
export async function updateProfile(body: Schemas["UserUpdate"]): Promise<User> {
  const user = await unwrap(client.PATCH("/api/v1/users/me", { body }));
  updateUser(user);
  return user;
}

/** Change the password; every other browser is signed out. */
export async function changePassword(current: string, next: string): Promise<void> {
  await client.POST("/api/v1/users/me/password", { body: { current_password: current, new_password: next } });
}

/** Delete the account and all it holds, for good. */
export async function deleteAccount(password: string): Promise<void> {
  await client.POST("/api/v1/users/me/delete", { body: { password } });
}

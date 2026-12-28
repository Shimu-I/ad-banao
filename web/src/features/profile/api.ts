import { updateUser, type User } from "@/features/auth";
import { client, unwrap } from "@/shared/api/client";
import { fileBody } from "@/shared/api/fileBody";
import type { components } from "@/shared/api/schema";

type Schemas = components["schemas"];

/** The answer of a call that changes the account: every part of the app shows the new state at once. */
async function changed(call: Promise<{ data?: User }>): Promise<User> {
  const user = await unwrap(call);
  updateUser(user);
  return user;
}

/** Change the name, business, phone or language of the person signed in. */
export const updateProfile = (body: Schemas["UserUpdate"]): Promise<User> =>
  changed(client.PATCH("/api/v1/users/me", { body }));

/** Save a new profile photo. */
export const savePhoto = (photo: Blob): Promise<User> =>
  changed(client.POST("/api/v1/users/me/avatar", fileBody(new File([photo], "profile.jpg", { type: photo.type }))));

/** Go back to the first letter of the name instead of a photo. */
export const removePhoto = (): Promise<User> => changed(client.DELETE("/api/v1/users/me/avatar"));

/** Change the password; every other browser is signed out. */
export async function changePassword(current: string, next: string): Promise<void> {
  await client.POST("/api/v1/users/me/password", { body: { current_password: current, new_password: next } });
}

/** Delete the account and all it holds, for good. */
export async function deleteAccount(password: string): Promise<void> {
  await client.POST("/api/v1/users/me/delete", { body: { password } });
}

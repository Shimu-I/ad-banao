import { useMutation } from "@tanstack/react-query";

import { client, unwrap } from "@/shared/api/client";
import type { components } from "@/shared/api/schema";

import { startSession, updateUser } from "./session";

type Schemas = components["schemas"];

/** A sign-up that waits for the emailed code: no account exists yet. */
export type PendingSignup = Schemas["PendingSignupRead"];

/** Sign in with email and password. */
export const useSignIn = () =>
  useMutation({
    mutationFn: (body: Schemas["LoginRequest"]) => unwrap(client.POST("/api/v1/auth/login", { body })),
    onSuccess: startSession,
  });

/** Sign in as an admin, with the secret word too. */
export const useAdminSignIn = () =>
  useMutation({
    mutationFn: (body: Schemas["AdminLoginRequest"]) => unwrap(client.POST("/api/v1/auth/admin-login", { body })),
    onSuccess: startSession,
  });

/** Ask for an account: the new person when the server has no email set up, else the sign-up that waits for its code. */
export const useSignUp = () =>
  useMutation({
    mutationFn: (body: Schemas["SignupRequest"]) => unwrap(client.POST("/api/v1/auth/signup", { body })),
    onSuccess: (answer) => {
      if (!("signup_token" in answer)) startSession(answer);
    },
  });

/** Send the emailed code of a sign-up; the right one creates the account and signs in. */
export const useConfirmSignUp = (signupToken: string) =>
  useMutation({
    mutationFn: (code: string) =>
      unwrap(client.POST("/api/v1/auth/signup/verify", { body: { signup_token: signupToken, code } })),
    onSuccess: startSession,
  });

/** Email a new code for a sign-up. */
export const useResendSignUpCode = (signupToken: string) =>
  useMutation({
    mutationFn: () => unwrap(client.POST("/api/v1/auth/signup/resend", { body: { signup_token: signupToken } })),
  });

/** Send the code that confirms the address of the person signed in. */
export const useConfirmEmail = () =>
  useMutation({
    mutationFn: (code: string) => unwrap(client.POST("/api/v1/auth/email/verify", { body: { code } })),
    onSuccess: updateUser,
  });

/** Email a new code to the person signed in. */
export const useResendEmailCode = () =>
  useMutation({ mutationFn: () => unwrap(client.POST("/api/v1/auth/email/send")) });

/** Ask for an email with a link to set a new password. */
export const useForgotPassword = () =>
  useMutation({
    mutationFn: (email: string) => unwrap(client.POST("/api/v1/auth/password/forgot", { body: { email } })),
  });

/** Set a new password with the token of the emailed link; it signs every browser out. */
export const useResetPassword = () =>
  useMutation({
    mutationFn: (body: Schemas["ResetPasswordRequest"]) => unwrap(client.POST("/api/v1/auth/password/reset", { body })),
    onSuccess: () => {
      startSession(null);
    },
  });

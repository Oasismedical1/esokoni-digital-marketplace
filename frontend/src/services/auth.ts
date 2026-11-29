import type { AccountType, User } from "@/types/api";

import { api } from "./api";

export type RegisterInput = {
  email: string;
  first_name: string;
  last_name: string;
  phone_number: string;
  account_type: AccountType;
  password: string;
  password_confirm: string;
  accepted_terms: boolean;
};

/** The tokens go into HttpOnly cookies on the way back (see the /api/backend proxy). */
export const authService = {
  login: (email: string, password: string) => api.post<{ user: User; signed_in: boolean }>("auth/login/", { email, password }),
  register: (data: RegisterInput) => api.post<{ user?: User; signed_in?: boolean }>("auth/register/", data),
  me: async (): Promise<User | null> => {
    const res = await fetch("/api/session/me", { credentials: "same-origin", cache: "no-store" });
    if (!res.ok) return null;
    return ((await res.json()) as { user: User | null }).user;
  },
  logout: async (deviceToken?: string) => {
    await fetch("/api/session/logout", {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(deviceToken ? { device_token: deviceToken } : {}),
    });
  },
  changePassword: (old_password: string, new_password: string, new_password_confirm: string) =>
    api.post("auth/change-password/", { old_password, new_password, new_password_confirm }),
  requestPasswordReset: (emailOrPhone: { email?: string; phone_number?: string }) =>
    api.post<{ detail: string }>("auth/password-reset/request/", emailOrPhone),
  confirmPasswordReset: (data: { email?: string; phone_number?: string; code: string; new_password: string; new_password_confirm: string }) =>
    api.post<{ detail: string }>("auth/password-reset/confirm/", data),
  requestEmailCode: () => api.post<{ detail: string }>("auth/verify-email/request/"),
  confirmEmailCode: (code: string) => api.post<{ detail: string }>("auth/verify-email/confirm/", { code }),
  requestPhoneCode: (phone_number?: string) => api.post<{ detail: string }>("auth/verify-phone/request/", { phone_number }),
  confirmPhoneCode: (code: string, phone_number?: string) =>
    api.post<{ detail: string }>("auth/verify-phone/confirm/", { code, phone_number }),
};

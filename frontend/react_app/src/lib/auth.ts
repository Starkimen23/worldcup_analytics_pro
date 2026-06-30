"use client";

import { API_BASE_URL } from "@/lib/constants";
import { logApiDiagnostic } from "@/lib/apiConfig";

export type BetaUser = {
  user_id?: string | null;
  username: string;
  email?: string | null;
  display_name: string;
  role: "admin" | "beta" | string;
  plan?: "free" | "premium" | "pro" | "pro_world_cup_pass" | "admin" | string;
  plan_status?: "active" | "trialing" | "inactive" | "expired" | string;
  access_expires_at?: string | null;
};

export type BetaStatus = {
  enabled: boolean;
  mode: string;
};

const TOKEN_KEY = "wc2026_beta_token";
const USER_KEY = "wc2026_beta_user";

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser(): BetaUser | null {
  if (typeof window === "undefined") return null;
  const raw = window.localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as BetaUser;
  } catch {
    return null;
  }
}

export function storeSession(token: string, user: BetaUser) {
  window.localStorage.setItem(TOKEN_KEY, token);
  window.localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearSession() {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(TOKEN_KEY);
  window.localStorage.removeItem(USER_KEY);
}

export async function getBetaStatus(): Promise<BetaStatus> {
  const url = `${API_BASE_URL}/auth/beta-status`;
  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) {
      logApiDiagnostic("beta_status_http_error", { path: "/auth/beta-status", url, status: response.status });
      return { enabled: true, mode: "api_unavailable" };
    }
    return response.json();
  } catch (error) {
    logApiDiagnostic("beta_status_fetch_error", { path: "/auth/beta-status", url, error });
    return { enabled: true, mode: "api_unavailable" };
  }
}

export async function loginBeta(identifier: string, password: string): Promise<BetaUser> {
  const url = `${API_BASE_URL}/auth/login`;
  let response: Response;
  try {
    response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: identifier, password })
    });
  } catch (error) {
    logApiDiagnostic("login_fetch_error", { path: "/auth/login", url, error });
    throw new Error(`No se pudo conectar con FastAPI en ${API_BASE_URL}.`);
  }
  if (!response.ok) {
    let detail = "No se pudo iniciar sesion.";
    try {
      const payload = await response.json();
      detail = payload.detail || detail;
    } catch {
      // Keep fallback.
    }
    throw new Error(detail);
  }
  const payload = await response.json();
  storeSession(payload.access_token, payload.user);
  return payload.user;
}


export async function requestPasswordReset(identifier: string): Promise<{ message: string; expires_minutes: number }> {
  const url = `${API_BASE_URL}/auth/password-reset/request`;
  let response: Response;
  try {
    response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ identifier })
    });
  } catch (error) {
    logApiDiagnostic("password_reset_request_fetch_error", { path: "/auth/password-reset/request", url, error });
    throw new Error(`No se pudo conectar con FastAPI en ${API_BASE_URL}.`);
  }
  if (!response.ok) {
    let detail = "No se pudo solicitar la recuperacion.";
    try {
      const payload = await response.json();
      detail = payload.detail || detail;
    } catch {
      // Keep fallback.
    }
    throw new Error(detail);
  }
  return response.json();
}


export async function confirmPasswordReset(token: string, newPassword: string): Promise<{ message: string; user: BetaUser }> {
  const url = `${API_BASE_URL}/auth/password-reset/confirm`;
  let response: Response;
  try {
    response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token, new_password: newPassword })
    });
  } catch (error) {
    logApiDiagnostic("password_reset_confirm_fetch_error", { path: "/auth/password-reset/confirm", url, error });
    throw new Error(`No se pudo conectar con FastAPI en ${API_BASE_URL}.`);
  }
  if (!response.ok) {
    let detail = "No se pudo actualizar la contrasena.";
    try {
      const payload = await response.json();
      detail = payload.detail || detail;
    } catch {
      // Keep fallback.
    }
    throw new Error(detail);
  }
  return response.json();
}


export async function registerBeta(
  username: string,
  email: string,
  password: string,
  displayName?: string
): Promise<BetaUser> {
  const url = `${API_BASE_URL}/auth/register`;
  let response: Response;

  try {
    response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username,
        email,
        password,
        display_name: displayName || username
      })
    });
  } catch (error) {
    logApiDiagnostic("register_fetch_error", { path: "/auth/register", url, error });
    throw new Error(`No se pudo conectar con FastAPI en ${API_BASE_URL}.`);
  }

  if (!response.ok) {
    let detail = "No se pudo crear la cuenta.";
    try {
      const payload = await response.json();
      detail = payload.detail || detail;
    } catch {
      // Keep fallback.
    }
    throw new Error(detail);
  }

  const payload = await response.json();
  storeSession(payload.access_token, payload.user);
  return payload.user;
}


export async function fetchCurrentUser(): Promise<BetaUser | null> {
  const token = getStoredToken();
  if (!token) {
    clearSession();
    return null;
  }
  const url = `${API_BASE_URL}/auth/me`;
  let response: Response;
  try {
    response = await fetch(url, {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store"
    });
  } catch (error) {
    logApiDiagnostic("me_fetch_error", { path: "/auth/me", url, error });
    clearSession();
    return null;
  }
  if (!response.ok) {
    logApiDiagnostic("me_http_error", { path: "/auth/me", url, status: response.status });
    clearSession();
    return null;
  }
  const user = await response.json();
  window.localStorage.setItem(USER_KEY, JSON.stringify(user));
  return user;
}

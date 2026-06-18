// Thin typed fetch wrapper around the backend API.
//
// Auth is cookie-based: every request sends credentials (the session cookie set
// at login), and the browser handles it transparently. No auth header to manage.

import type { Criterion, GithubRepo, ListParams, Startup, User } from "../types";

const BASE = import.meta.env.VITE_API_BASE ?? "";

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const resp = await fetch(`${BASE}/api${path}`, {
    ...init,
    credentials: "include", // send/receive the session cookie
    headers: {
      "Content-Type": "application/json",
      ...(init.headers ?? {}),
    },
  });
  if (!resp.ok) {
    let message = `${resp.status}`;
    try {
      const body = await resp.json();
      message = body.error ?? message;
    } catch {
      /* non-JSON error body */
    }
    throw new Error(message);
  }
  if (resp.status === 204) return undefined as T;
  return resp.json() as Promise<T>;
}

function toQuery(params: ListParams): string {
  const q = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== "") q.set(k, String(v));
  });
  const s = q.toString();
  return s ? `?${s}` : "";
}

export const api = {
  // --- auth ---
  signup: (email: string, password: string) =>
    request<{ message: string; dev_verify_url?: string }>("/auth/signup", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  // Verify logs the user in instantly (single-use link) and returns the user.
  verify: (token: string) =>
    request<User>(`/auth/verify?token=${encodeURIComponent(token)}`),

  login: (email: string, password: string) =>
    request<User>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  logout: () => request<void>("/auth/logout", { method: "POST" }),

  me: () => request<User>("/auth/me"),

  // Fire-and-forget: log one site visit when the app loads.
  recordVisit: () => request<void>("/visit", { method: "POST" }),

  forgotPassword: (email: string) =>
    request<{ message: string; dev_reset_url?: string }>("/auth/forgot", {
      method: "POST",
      body: JSON.stringify({ email }),
    }),

  // Reset logs the user in with the new password and returns the user.
  resetPassword: (token: string, password: string) =>
    request<User>("/auth/reset", {
      method: "POST",
      body: JSON.stringify({ token, password }),
    }),

  // --- startups ---
  listCriteria: () => request<Criterion[]>("/startups/criteria"),

  listStartups: (params: ListParams = {}) =>
    request<Startup[]>(`/startups${toQuery(params)}`),

  getStartup: (id: number) => request<Startup>(`/startups/${id}`),

  rescore: (id: number) =>
    request<Startup>(`/startups/${id}/score`, { method: "POST" }),

  getRepos: (id: number) => request<GithubRepo[]>(`/startups/${id}/repos`),

  getSimilar: (id: number) => request<Startup[]>(`/startups/${id}/similar`),

  // --- saved ---
  listSaved: () => request<Startup[]>("/saved"),

  save: (startupId: number, notes?: string) =>
    request<{ saved_id: number }>("/saved", {
      method: "POST",
      body: JSON.stringify({ startup_id: startupId, notes }),
    }),

  unsave: (startupId: number) =>
    request<void>(`/saved/${startupId}`, { method: "DELETE" }),
};

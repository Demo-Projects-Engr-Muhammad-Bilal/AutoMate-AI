/**
 * Admin session and authenticated requests. Sign-in goes through the backend (which talks to
 * Supabase Auth), so the browser only ever holds the admin's own session tokens, kept in
 * sessionStorage (cleared when the tab closes). Every admin request is authorised again by the backend.
 */
import { ApiError, request } from "@/lib/api";
import type { AdminRole } from "@/lib/admin-types";

const SESSION_KEY = "automate-ai.admin-session";

export interface AdminSession {
  access_token: string;
  refresh_token: string;
  expires_at: number | null;
  email: string;
  /** owner > admin > agent; the backend enforces it on every request. */
  role?: AdminRole;
}

const ROLE_RANK: Record<AdminRole, number> = { agent: 0, admin: 1, owner: 2 };

/** UI convenience only (hides controls); the backend is what enforces permissions. */
export function roleAtLeast(role: AdminRole | undefined, minimum: AdminRole): boolean {
  return ROLE_RANK[role ?? "agent"] >= ROLE_RANK[minimum];
}

export function getAdminSession(): AdminSession | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = sessionStorage.getItem(SESSION_KEY);
    return raw ? (JSON.parse(raw) as AdminSession) : null;
  } catch {
    return null;
  }
}

const SESSION_EVENT = "automate-ai:admin-session";

export function storeAdminSession(session: AdminSession | null): void {
  if (session) sessionStorage.setItem(SESSION_KEY, JSON.stringify(session));
  else sessionStorage.removeItem(SESSION_KEY);
  window.dispatchEvent(new Event(SESSION_EVENT));
}

/** For useSyncExternalStore: the stored session as a string (stable between reads). */
export const adminSessionStore = {
  subscribe(onChange: () => void) {
    window.addEventListener(SESSION_EVENT, onChange);
    window.addEventListener("storage", onChange);
    return () => {
      window.removeEventListener(SESSION_EVENT, onChange);
      window.removeEventListener("storage", onChange);
    };
  },
  getSnapshot: () => sessionStorage.getItem(SESSION_KEY),
  getServerSnapshot: () => undefined,
};

export async function adminLogin(email: string, password: string): Promise<AdminSession> {
  const session = await request<AdminSession>("/api/admin/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  storeAdminSession(session);
  return session;
}

/** Emails a reset link. The answer is the same whether or not the account exists. */
export function requestPasswordReset(email: string): Promise<{ status: string }> {
  return request("/api/admin/auth/forgot-password", { method: "POST", body: JSON.stringify({ email }) });
}

/** Sets a new password with the token from the reset email. */
export function resetPassword(accessToken: string, password: string): Promise<void> {
  return request("/api/admin/auth/reset-password", {
    method: "POST",
    body: JSON.stringify({ access_token: accessToken, password }),
  });
}

/** Ends the session: the backend revokes it at Supabase (best effort), then the local copy is cleared. */
export async function adminSignOut(): Promise<void> {
  const current = getAdminSession();
  storeAdminSession(null);
  if (!current) return;
  try {
    await request<void>("/api/admin/auth/logout", { method: "POST", headers: { Authorization: `Bearer ${current.access_token}` } });
  } catch {
    // The token also expires on its own; signing out locally always succeeds.
  }
}

let refreshing: Promise<AdminSession | null> | null = null;

async function refreshSession(): Promise<AdminSession | null> {
  const current = getAdminSession();
  if (!current) return null;
  refreshing ??= request<AdminSession>("/api/admin/auth/refresh", {
    method: "POST",
    body: JSON.stringify({ refresh_token: current.refresh_token }),
  })
    .then((next) => {
      storeAdminSession(next);
      return next;
    })
    .catch(() => {
      storeAdminSession(null);
      return null;
    })
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

export class SessionExpiredError extends ApiError {
  constructor() {
    super("Your session has expired. Please sign in again.", 401, "session_expired");
  }
}

/** Authenticated request; refreshes the access token once on 401, then gives up. */
export async function adminRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const send = (session: AdminSession) =>
    request<T>(path, { ...init, headers: { ...init.headers, Authorization: `Bearer ${session.access_token}` } });

  let session = getAdminSession();
  if (!session) throw new SessionExpiredError();
  try {
    return await send(session);
  } catch (err) {
    if (!(err instanceof ApiError) || err.status !== 401) throw err;
    session = await refreshSession();
    if (!session) throw new SessionExpiredError();
    return send(session);
  }
}

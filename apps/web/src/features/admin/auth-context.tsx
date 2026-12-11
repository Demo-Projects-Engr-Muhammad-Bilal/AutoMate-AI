"use client";

import { createContext, useCallback, useContext, useMemo, useSyncExternalStore, type ReactNode } from "react";

import {
  adminLogin,
  adminSessionStore,
  adminSignOut,
  roleAtLeast,
  type AdminRole,
  type AdminSession,
} from "@/lib/admin-api";

export type AuthStatus = "loading" | "authenticated" | "unauthenticated";

interface AuthContextValue {
  status: AuthStatus;
  session: AdminSession | null;
  email: string | null;
  role: AdminRole;
  signIn: (email: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
  /** For showing or hiding controls. The backend enforces the same rules on every request. */
  can: (minimum: AdminRole) => boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

/** Admin session state shared by the shell, route guard and pages. Tokens stay in sessionStorage. */
export function AuthProvider({ children }: { children: ReactNode }) {
  // undefined on the server, null when signed out, otherwise the stored session as a string.
  const raw = useSyncExternalStore(adminSessionStore.subscribe, adminSessionStore.getSnapshot, adminSessionStore.getServerSnapshot);

  const session = useMemo<AdminSession | null>(() => {
    if (typeof raw !== "string") return null;
    try {
      return JSON.parse(raw) as AdminSession;
    } catch {
      return null;
    }
  }, [raw]);
  const status: AuthStatus = raw === undefined ? "loading" : session ? "authenticated" : "unauthenticated";
  const role: AdminRole = session?.role ?? "agent";

  const signIn = useCallback(async (email: string, password: string) => {
    await adminLogin(email, password);
  }, []);
  const signOut = useCallback(() => adminSignOut(), []);
  const can = useCallback((minimum: AdminRole) => roleAtLeast(role, minimum), [role]);

  const value = useMemo(
    () => ({ status, session, email: session?.email ?? null, role, signIn, signOut, can }),
    [status, session, role, signIn, signOut, can],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthProvider");
  return value;
}

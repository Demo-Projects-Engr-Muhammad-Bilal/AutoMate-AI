"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";

import { SessionExpiredError, errorMessage } from "@/lib/admin-api";

/**
 * Loads admin data and reloads whenever `key` changes; sends the admin back to sign-in
 * when the session can't be refreshed.
 */
export function useAdminData<T>(load: () => Promise<T>, key = "") {
  const router = useRouter();
  const loadRef = useRef(load);
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadRef.current = load;
  });

  const handleError = useCallback(
    (err: unknown) => {
      if (err instanceof SessionExpiredError) {
        router.replace("/admin/login");
        return;
      }
      setError(errorMessage(err));
    },
    [router],
  );

  const reload = useCallback(async () => {
    try {
      const result = await loadRef.current();
      setData(result);
      setError(null);
    } catch (err) {
      handleError(err);
    } finally {
      setLoading(false);
    }
  }, [handleError]);

  useEffect(() => {
    void reload();
  }, [reload, key]);

  /** Runs a mutation, shows its error, and reloads on success. */
  const mutate = useCallback(
    async (action: () => Promise<unknown>) => {
      try {
        await action();
        setError(null);
        await reload();
        return true;
      } catch (err) {
        handleError(err);
        return false;
      }
    },
    [reload, handleError],
  );

  return { data, error, loading, reload, mutate, setError };
}

/** Calls `callback` every `ms` while the tab is visible (live inbox updates without websockets). */
export function usePolling(callback: () => void, ms: number): void {
  const ref = useRef(callback);
  useEffect(() => {
    ref.current = callback;
  });
  useEffect(() => {
    const timer = setInterval(() => {
      if (document.visibilityState !== "hidden") ref.current();
    }, ms);
    return () => clearInterval(timer);
  }, [ms]);
}

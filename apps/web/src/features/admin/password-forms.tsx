"use client";

import { useState, useSyncExternalStore, type FormEvent } from "react";
import Link from "next/link";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { AuthCard } from "@/features/admin/login-form";
import { errorMessage, requestPasswordReset, resetPassword } from "@/lib/admin-api";

function Message({ tone, children }: { tone: "ok" | "error"; children: React.ReactNode }) {
  return (
    <Alert role={tone === "error" ? "alert" : "status"} className={tone === "error" ? "border-danger/30 bg-danger/10" : "border-success/30 bg-success/10"}>
      <AlertDescription className={tone === "error" ? "text-danger" : "text-success"}>{children}</AlertDescription>
    </Alert>
  );
}

export function ForgotPasswordForm() {
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await requestPasswordReset(email.trim());
      setDone(true);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthCard title="Reset your password" description="We will email a reset link if the address belongs to an admin account.">
      {done ? (
        <div className="space-y-4">
          <Message tone="ok">If that email belongs to an admin account, a reset link is on its way. Check your inbox.</Message>
          <Link href="/admin/login" className="text-sm text-primary underline-offset-4 hover:underline">Back to sign in</Link>
        </div>
      ) : (
        <form onSubmit={submit} className="space-y-4">
          <Field>
            Email
            <Input type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
          </Field>
          {error && <Message tone="error">{error}</Message>}
          <Button type="submit" size="lg" className="w-full" disabled={busy}>{busy ? "Sending…" : "Send reset link"}</Button>
          <p className="text-center text-xs"><Link href="/admin/login" className="text-primary underline-offset-4 hover:underline">Back to sign in</Link></p>
        </form>
      )}
    </AuthCard>
  );
}

/** The reset email links here with the one-time token in the URL fragment (#access_token=...). */
export function readRecoveryToken(hash: string): string | null {
  const params = new URLSearchParams(hash.replace(/^#/, ""));
  return params.get("type") === "recovery" ? params.get("access_token") : null;
}

function subscribeToHash(onChange: () => void) {
  window.addEventListener("hashchange", onChange);
  return () => window.removeEventListener("hashchange", onChange);
}

export function ResetPasswordForm({ hash }: { hash?: string }) {
  // Read after hydration (the server never sees the fragment), so there is no server/client mismatch.
  const liveHash = useSyncExternalStore(subscribeToHash, () => window.location.hash, () => "");
  const token = readRecoveryToken(hash ?? liveHash);
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!token) return;
    if (password.length < 10) return setError("Use at least 10 characters.");
    if (password !== confirm) return setError("The two passwords do not match.");
    setBusy(true);
    setError(null);
    try {
      await resetPassword(token, password);
      setDone(true);
      window.history.replaceState(null, "", window.location.pathname); // drop the token from the address bar
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthCard title="Choose a new password" description="Use at least 10 characters.">
      {done ? (
        <div className="space-y-4">
          <Message tone="ok">Your password was changed. You can sign in now.</Message>
          <Link href="/admin/login" className="text-sm text-primary underline-offset-4 hover:underline">Go to sign in</Link>
        </div>
      ) : !token ? (
        <div className="space-y-4">
          <Message tone="error">This reset link is missing or has expired.</Message>
          <Link href="/admin/forgot-password" className="text-sm text-primary underline-offset-4 hover:underline">Request a new link</Link>
        </div>
      ) : (
        <form onSubmit={submit} className="space-y-4">
          <Field>
            New password
            <Input type="password" autoComplete="new-password" required minLength={10} value={password} onChange={(e) => setPassword(e.target.value)} />
          </Field>
          <Field>
            Repeat new password
            <Input type="password" autoComplete="new-password" required minLength={10} value={confirm} onChange={(e) => setConfirm(e.target.value)} />
          </Field>
          {error && <Message tone="error">{error}</Message>}
          <Button type="submit" size="lg" className="w-full" disabled={busy}>{busy ? "Saving…" : "Change password"}</Button>
        </form>
      )}
    </AuthCard>
  );
}

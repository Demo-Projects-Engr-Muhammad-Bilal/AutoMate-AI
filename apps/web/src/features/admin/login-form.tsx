"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { PasswordField } from "@/features/admin/password-field";
import { adminLogin, errorMessage } from "@/lib/admin-api";

export function AuthCard({ title, description, children }: { title: string; description: string; children: React.ReactNode }) {
  return (
    <div className="rise-in">
      <h1 className="t-h1 text-center">{title}</h1>
      <p className="mt-2 mb-7 text-center text-[0.9375rem] text-muted-foreground">{description}</p>
      {children}
    </div>
  );
}

export function LoginForm() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await adminLogin(email.trim(), password);
      router.replace("/admin"); // stay "Signing in…" until the dashboard replaces this page
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
      setPassword("");
    }
  }

  return (
    <AuthCard title="Welcome back" description="Sign in with your staff account to manage the showroom.">
      <form onSubmit={submit} className="space-y-4">
        <Field>
          Email
          <Input type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <PasswordField label="Password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        {error && (
          <Alert role="alert" className="border-danger/30 bg-danger/10">
            <AlertDescription className="text-danger">{error}</AlertDescription>
          </Alert>
        )}
        <Button type="submit" size="lg" className="w-full" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </Button>
        {busy && (
          <p role="status" className="text-center text-xs text-muted-foreground">
            The first sign-in can take a minute while the server wakes up.
          </p>
        )}
        <p className="text-center text-xs">
          <Link href="/admin/forgot-password" className="text-primary underline-offset-4 hover:underline">
            Forgot your password?
          </Link>
        </p>
      </form>
    </AuthCard>
  );
}

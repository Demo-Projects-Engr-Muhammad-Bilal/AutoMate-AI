"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { LockKeyhole } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { adminLogin, errorMessage } from "@/lib/admin-api";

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
      router.replace("/admin");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
      setPassword("");
    }
  }

  return (
    <form onSubmit={submit} className="w-full max-w-sm space-y-4 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-stone-200">
      <div className="flex items-center gap-2">
        <span className="grid size-9 place-items-center rounded-lg bg-stone-900 text-white">
          <LockKeyhole className="size-4" aria-hidden />
        </span>
        <div>
          <h1 className="text-lg font-semibold">Showroom admin</h1>
          <p className="text-xs text-stone-500">Sign in with your staff account</p>
        </div>
      </div>
      <Label>
        Email
        <Input type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
      </Label>
      <Label>
        Password
        <Input
          type="password"
          autoComplete="current-password"
          required
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
      </Label>
      {error && (
        <p role="alert" className="text-sm text-red-700">
          {error}
        </p>
      )}
      <Button type="submit" className="h-9 w-full" disabled={busy}>
        {busy ? "Signing in… (the server may take a minute to wake up)" : "Sign in"}
      </Button>
    </form>
  );
}

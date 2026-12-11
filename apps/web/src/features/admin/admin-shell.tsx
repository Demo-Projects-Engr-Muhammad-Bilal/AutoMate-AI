"use client";

import { useEffect, useSyncExternalStore, type ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { CalendarCheck, CarFront, FileText, LayoutDashboard, LogOut, MessagesSquare } from "lucide-react";

import { Button } from "@/components/ui/button";
import { adminLogout, adminSessionStore, type AdminSession } from "@/lib/admin-api";
import { cn } from "@/lib/utils";

const NAV = [
  { href: "/admin", label: "Overview", icon: LayoutDashboard },
  { href: "/admin/vehicles", label: "Vehicles", icon: CarFront },
  { href: "/admin/test-drives", label: "Test drives", icon: CalendarCheck },
  { href: "/admin/conversations", label: "Conversations", icon: MessagesSquare },
  { href: "/admin/documents", label: "Documents", icon: FileText },
];

/**
 * Client-side shell for the admin area. The redirect to the login page is a convenience;
 * the backend rejects every admin request without a valid admin session.
 */
export function AdminShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const isLogin = pathname === "/admin/login";
  // undefined while rendering on the server, null when signed out.
  const raw = useSyncExternalStore(adminSessionStore.subscribe, adminSessionStore.getSnapshot, adminSessionStore.getServerSnapshot);
  const session: AdminSession | null | undefined = typeof raw === "string" ? (JSON.parse(raw) as AdminSession) : raw;

  useEffect(() => {
    if (session === null && !isLogin) router.replace("/admin/login");
  }, [session, isLogin, router]);

  if (isLogin) return <>{children}</>;
  if (!session) {
    return <p className="p-8 text-sm text-stone-500">Checking your session…</p>;
  }

  return (
    <div className="min-h-dvh bg-[#f5f2ec] text-stone-900">
      <header className="border-b border-stone-200/70 bg-white/60">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-6 gap-y-2 px-5 py-3">
          <Link href="/admin" className="text-lg font-semibold tracking-tight">
            AutoMate<span className="text-amber-500">.</span> <span className="text-sm font-normal text-stone-500">Admin</span>
          </Link>
          <nav className="flex flex-1 flex-wrap gap-1" aria-label="Admin">
            {NAV.map(({ href, label, icon: Icon }) => {
              const active = href === "/admin" ? pathname === href : pathname.startsWith(href);
              return (
                <Link
                  key={href}
                  href={href}
                  aria-current={active ? "page" : undefined}
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-sm text-stone-600 hover:bg-stone-100",
                    active && "bg-stone-900 text-white hover:bg-stone-800",
                  )}
                >
                  <Icon className="size-4" aria-hidden />
                  {label}
                </Link>
              );
            })}
          </nav>
          <div className="flex items-center gap-2 text-xs text-stone-500">
            <span className="hidden sm:inline">{session.email}</span>
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                adminLogout();
                router.replace("/admin/login");
              }}
            >
              <LogOut aria-hidden /> Sign out
            </Button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-5 py-6">{children}</main>
    </div>
  );
}

/** Shared page heading. */
export function PageHeader({ title, description, actions }: { title: string; description?: string; actions?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {description && <p className="mt-1 text-sm text-stone-500">{description}</p>}
      </div>
      {actions}
    </div>
  );
}

export function ErrorNote({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <p role="alert" className="mb-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 ring-1 ring-red-200">
      {message}
    </p>
  );
}

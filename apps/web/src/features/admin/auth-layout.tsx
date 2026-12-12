import type { ReactNode } from "react";

import { Wordmark } from "@/components/brand";
import { ThemeToggle } from "@/components/theme-provider";

/** Sign-in and password recovery: a plain centred form with a quiet brand side on wide screens. */
export function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="grid min-h-dvh lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <aside className="hidden flex-col items-center justify-between border-r bg-muted/50 p-12 text-center lg:flex">
        <Wordmark />
        <div className="max-w-sm">
          <p className="t-h1">Customers from the website and WhatsApp, in one inbox.</p>
          <p className="mt-4 text-muted-foreground">Step in when someone asks for a person, confirm test drives and keep stock up to date.</p>
        </div>
        <p className="text-sm text-muted-foreground">Staff area. Customers use the showroom website.</p>
      </aside>
      <main className="relative grid place-items-center px-5 py-12">
        <div className="absolute top-4 right-4"><ThemeToggle /></div>
        <div className="w-full max-w-sm">
          <div className="mb-8 flex justify-center lg:hidden"><Wordmark /></div>
          {children}
        </div>
      </main>
    </div>
  );
}

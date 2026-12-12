import type { ReactNode } from "react";
import { CalendarCheck, Inbox, MessageCircle } from "lucide-react";

import { Wordmark } from "@/components/brand";
import { ThemeToggle } from "@/components/theme-provider";

const POINTS = [
  { icon: Inbox, text: "Website and WhatsApp customers in one inbox" },
  { icon: MessageCircle, text: "Step in when a customer asks for a person" },
  { icon: CalendarCheck, text: "Test drives, stock and documents in one place" },
];

/** Split-screen frame for sign-in and password recovery: brand panel on wide screens, form always. */
export function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="grid min-h-dvh lg:grid-cols-[1.05fr_1fr]">
      <aside className="glow relative hidden flex-col justify-between overflow-hidden border-r bg-card p-12 lg:flex">
        <Wordmark />
        <div className="max-w-md">
          <p className="t-display !text-[3rem]">Every customer, one inbox.</p>
          <ul className="mt-8 space-y-4">
            {POINTS.map(({ icon: Icon, text }) => (
              <li key={text} className="flex items-center gap-3 text-[0.9375rem] text-foreground/80">
                <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-card text-primary shadow-rest"><Icon className="size-[1.125rem]" aria-hidden /></span>
                {text}
              </li>
            ))}
          </ul>
        </div>
        <p className="text-sm text-muted-foreground">Staff area. Customers use the showroom website.</p>
      </aside>
      <main className="relative grid place-items-center px-5 py-12">
        <div className="absolute top-4 right-4"><ThemeToggle /></div>
        <div className="w-full max-w-sm">
          <div className="mb-8 lg:hidden"><Wordmark /></div>
          {children}
        </div>
      </main>
    </div>
  );
}

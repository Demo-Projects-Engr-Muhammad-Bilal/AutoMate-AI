"use client";

import Link from "next/link";
import { useSyncExternalStore, type ReactNode } from "react";

import { Wordmark } from "@/components/brand";

const LINK = "rounded-sm text-sm text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring";

function Column({ title, children }: { title: string; children: ReactNode }) {
  return (
    <nav aria-label={title}>
      <h2 className="text-sm font-semibold">{title}</h2>
      <ul className="mt-4 space-y-3">{children}</ul>
    </nav>
  );
}

/**
 * Footer built only from what exists: product navigation, the assistant, the staff sign-in.
 * Contact details, social accounts, WhatsApp and legal pages are left out until the showroom supplies them.
 */
// The server snapshot keeps the prerender stable; the browser reports the real year.
const noopSubscribe = () => () => {};
const useYear = () => useSyncExternalStore(noopSubscribe, () => new Date().getFullYear(), () => 2026);

export function SiteFooter({ onAsk, onOpen }: { onAsk: (text: string) => void; onOpen: () => void }) {
  const year = useYear();
  return (
    <footer className="border-t">
      <div className="mx-auto max-w-6xl px-5 pt-14 pb-28 sm:px-8 lg:pb-16">
        <div className="grid gap-12 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:gap-16">
          <div>
            <Link href="/" aria-label="AutoMate AI home" className="inline-block rounded-sm focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring">
              <Wordmark className="h-9" />
            </Link>
            <p className="mt-4 max-w-xs text-sm text-muted-foreground">
              The showroom&apos;s assistant. It answers from live stock and real prices, on the website and on WhatsApp, and hands over to a person whenever you ask.
            </p>
          </div>

          <div className="grid grid-cols-2 gap-x-8 gap-y-10 sm:grid-cols-3">
            <Column title="Explore">
              <li><a className={LINK} href="#cars">Cars on the floor</a></li>
              <li><a className={LINK} href="#story">Our story</a></li>
              <li><a className={LINK} href="#faq">Questions</a></li>
            </Column>
            <Column title="Find a car">
              <li><button type="button" className={LINK} onClick={() => onAsk("Help me find a car that fits my budget")}>Match me to a car</button></li>
              <li><button type="button" className={LINK} onClick={() => onAsk("Compare two cars for me")}>Compare two cars</button></li>
              <li><button type="button" className={LINK} onClick={() => onAsk("I'd like to book a test drive")}>Book a test drive</button></li>
            </Column>
            <Column title="Assistant">
              <li><button type="button" className={LINK} onClick={onOpen}>Talk to AutoMate AI</button></li>
              <li><button type="button" className={LINK} onClick={() => onAsk("I'd like to speak to a team member")}>Ask for a person</button></li>
              <li><Link className={LINK} href="/admin">Staff sign-in</Link></li>
            </Column>
          </div>
        </div>

        <div className="mt-14 flex flex-col gap-2 border-t pt-6 text-sm text-muted-foreground sm:flex-row sm:items-center sm:justify-between">
          <p>&copy; {year} AutoMate AI. All rights reserved.</p>
          <p>The assistant can make mistakes. A team member confirms prices, bookings and policies.</p>
        </div>
      </div>
    </footer>
  );
}

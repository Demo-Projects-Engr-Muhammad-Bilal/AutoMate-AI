"use client";

import Link from "next/link";
import { useState } from "react";
import { CalendarCheck, MessageCircle, Search, Sparkles } from "lucide-react";

import { Wordmark } from "@/components/brand";
import { ThemeToggle } from "@/components/theme-provider";
import { Button } from "@/components/ui/button";
import { AssistantDrawer } from "@/features/site/assistant-drawer";
import { VehicleCatalogue } from "@/features/site/vehicle-catalogue";

const STEPS = [
  { icon: Search, title: "Tell us what you need", text: "Budget, body type, gearbox. Plain words are fine." },
  { icon: MessageCircle, title: "Get straight answers", text: "Prices and availability come from live stock, never guesses." },
  { icon: CalendarCheck, title: "Book a test drive", text: "Leave your details; our team confirms the slot with you." },
];

export function SiteHome() {
  const [open, setOpen] = useState(false);
  const [prefill, setPrefill] = useState<{ text: string; nonce: number }>();

  // Every entry point goes through here so there is exactly one assistant.
  const openAssistant = () => setOpen(true);
  function ask(text: string) {
    setPrefill({ text, nonce: Date.now() });
    setOpen(true);
  }

  return (
    <div className="min-h-dvh">
      <a href="#main" className="sr-only z-40 rounded-lg bg-primary px-3 py-2 text-primary-foreground focus:not-sr-only focus:fixed focus:top-3 focus:left-3">Skip to content</a>
      <header className="sticky top-0 z-30 border-b bg-background/80 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-5 sm:px-8">
          <Link href="/" aria-label="AutoMate AI home"><Wordmark /></Link>
          <nav aria-label="Main" className="flex items-center gap-1 sm:gap-2">
            <a href="#cars" className="hidden rounded-lg px-3 py-2 text-sm font-medium text-muted-foreground hover:bg-muted hover:text-foreground sm:block">Cars</a>
            <button type="button" onClick={openAssistant} className="rounded-lg px-3 py-2 text-sm font-medium text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none">Assistant</button>
            <ThemeToggle />
            <Button nativeButton={false} render={<a href="/admin" />} variant="outline" size="sm" className="hidden sm:inline-flex">Staff sign-in</Button>
          </nav>
        </div>
      </header>

      <main id="main" tabIndex={-1} className="focus:outline-none">
        <section className="glow relative overflow-hidden border-b">
          <div className="mx-auto max-w-4xl px-5 py-20 text-center sm:px-8 lg:py-32">
            <div className="rise-in flex flex-col items-center">
              <p className="t-micro inline-flex items-center gap-2 rounded-full bg-card px-3 py-1.5 font-semibold tracking-[0.14em] text-primary uppercase shadow-rest">
                <span className="size-1.5 rounded-full bg-brass" aria-hidden /> Showroom assistant, on web and WhatsApp
              </p>
              <h1 className="t-display mt-6">Your next car starts with a conversation.</h1>
              <p className="mt-5 max-w-xl text-lg text-muted-foreground">
                Ask about the cars on our floor, compare two you like, or book a test drive. Answers come from real stock and real prices.
              </p>

              <button
                type="button"
                onClick={openAssistant}
                className="cta-breathe group mt-10 inline-flex items-center gap-4 rounded-full bg-primary py-3 pr-6 pl-3 text-primary-foreground transition-colors duration-200 hover:bg-primary/90 focus-visible:ring-4 focus-visible:ring-ring/50 focus-visible:outline-none active:scale-[0.98] sm:gap-5 sm:py-3.5 sm:pr-10 sm:pl-3.5"
              >
                <span className="relative grid size-12 shrink-0 place-items-center rounded-full bg-primary-foreground/15 sm:size-14">
                  <Sparkles className="size-6 sm:size-7" aria-hidden />
                  <span className="absolute top-0.5 right-0.5 size-3 rounded-full bg-brass ring-2 ring-primary" aria-hidden />
                </span>
                <span className="text-left">
                  <span className="block font-display text-lg leading-tight font-bold whitespace-nowrap sm:text-2xl">Talk to AutoMate AI</span>
                  <span className="block text-xs text-primary-foreground/80 sm:text-sm">Replies in seconds. A person can join any time.</span>
                </span>
              </button>
              <a href="#cars" className="mt-5 text-sm font-medium text-muted-foreground underline-offset-4 hover:text-foreground hover:underline">or browse the cars below</a>

              <ol className="mt-16 grid w-full gap-8 text-left sm:grid-cols-3">
                {STEPS.map(({ icon: Icon, title, text }, i) => (
                  <li key={title}>
                    <span className="grid size-10 place-items-center rounded-xl bg-card text-primary shadow-rest"><Icon className="size-5" aria-hidden /></span>
                    <p className="mt-3 font-display text-base font-bold"><span className="sr-only">Step {i + 1}: </span>{title}</p>
                    <p className="mt-1 text-sm text-muted-foreground">{text}</p>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        </section>

        <VehicleCatalogue onAsk={ask} />
      </main>

      {/* Fixed launcher: stays put while the page scrolls. It stays mounted (the drawer covers it) so focus can return to it. */}
      {(
        <button
          type="button"
          onClick={openAssistant}
          aria-label="Talk to AutoMate AI"
          className="fixed right-[max(1.25rem,env(safe-area-inset-right))] bottom-[max(1.25rem,env(safe-area-inset-bottom))] z-40 inline-flex h-14 items-center gap-3 rounded-full bg-primary px-4 text-primary-foreground shadow-float transition-[transform,background-color] duration-200 hover:bg-primary/90 focus-visible:ring-4 focus-visible:ring-ring/50 focus-visible:outline-none active:scale-95 motion-safe:hover:-translate-y-0.5 sm:right-8 sm:bottom-8 sm:px-5"
        >
          <span className="relative grid size-6 place-items-center">
            <Sparkles className="size-6" aria-hidden />
            <span className="absolute -top-1 -right-1 size-2.5 rounded-full bg-brass ring-2 ring-primary" aria-hidden />
          </span>
          <span className="hidden font-display text-base font-bold whitespace-nowrap sm:inline">Talk to AutoMate AI</span>
        </button>
      )}

      <AssistantDrawer open={open} onOpenChange={setOpen} prefill={prefill} />

      <footer className="border-t bg-card">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-5 pt-8 pb-24 sm:px-8">
          <Wordmark />
          <p className="text-sm text-muted-foreground">The assistant can make mistakes. A team member always confirms prices, bookings and policies.</p>
          <a href="/admin" className="text-sm text-muted-foreground hover:text-foreground sm:hidden">Staff sign-in</a>
        </div>
      </footer>
    </div>
  );
}

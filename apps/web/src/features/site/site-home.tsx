"use client";

import Link from "next/link";
import { useState } from "react";
import { CalendarCheck, MessageCircle, Search } from "lucide-react";

import { Wordmark } from "@/components/brand";
import { ThemeToggle } from "@/components/theme-provider";
import { Button } from "@/components/ui/button";
import { ChatWindow } from "@/features/chat/chat-window";
import { VehicleCatalogue } from "@/features/site/vehicle-catalogue";

const STEPS = [
  { icon: Search, title: "Tell us what you need", text: "Budget, body type, gearbox. Plain words are fine." },
  { icon: MessageCircle, title: "Get straight answers", text: "Prices and availability come from live stock, never guesses." },
  { icon: CalendarCheck, title: "Book a test drive", text: "Leave your details; our team confirms the slot with you." },
];

export function SiteHome() {
  const [prefill, setPrefill] = useState<{ text: string; nonce: number }>();

  function ask(text: string) {
    setPrefill({ text, nonce: Date.now() });
    document.getElementById("assistant")?.scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "center" });
  }

  return (
    <div className="min-h-dvh">
      <a href="#main" className="sr-only z-50 rounded-lg bg-primary px-3 py-2 text-primary-foreground focus:not-sr-only focus:fixed focus:top-3 focus:left-3">Skip to content</a>
      <header className="sticky top-0 z-30 border-b bg-background/80 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-5 sm:px-8">
          <Link href="/" aria-label="AutoMate AI home"><Wordmark /></Link>
          <nav aria-label="Main" className="flex items-center gap-1 sm:gap-2">
            <a href="#cars" className="rounded-lg px-3 py-2 text-sm font-medium text-muted-foreground hover:bg-muted hover:text-foreground">Cars</a>
            <a href="#assistant" className="hidden rounded-lg px-3 py-2 text-sm font-medium text-muted-foreground hover:bg-muted hover:text-foreground sm:block">Assistant</a>
            <ThemeToggle />
            <Button nativeButton={false} render={<a href="/admin" />} variant="outline" size="sm" className="hidden sm:inline-flex">Staff sign-in</Button>
          </nav>
        </div>
      </header>

      <main id="main" tabIndex={-1} className="focus:outline-none">
        <section className="glow relative overflow-hidden border-b">
          <div className="mx-auto grid max-w-7xl gap-12 px-5 py-14 sm:px-8 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,460px)] lg:items-center lg:gap-16 lg:py-24">
            <div className="rise-in">
              <p className="t-micro inline-flex items-center gap-2 rounded-full bg-card px-3 py-1.5 font-semibold tracking-[0.14em] text-primary uppercase shadow-rest">
                <span className="size-1.5 rounded-full bg-brass" aria-hidden /> Showroom assistant, on web and WhatsApp
              </p>
              <h1 className="t-display mt-6">Your next car starts with a conversation.</h1>
              <p className="mt-5 max-w-xl text-lg text-muted-foreground">
                Ask about the cars on our floor, compare two you like, or book a test drive. Answers come from real stock and real prices.
              </p>
              <div className="mt-8 flex flex-wrap gap-3">
                <Button nativeButton={false} render={<a href="#cars" />} size="lg">Browse the cars</Button>
                <Button nativeButton={false} render={<a href="#assistant" />} size="lg" variant="outline">Chat with us</Button>
              </div>
              <ol className="mt-12 grid gap-5 sm:grid-cols-3">
                {STEPS.map(({ icon: Icon, title, text }, i) => (
                  <li key={title}>
                    <span className="grid size-10 place-items-center rounded-xl bg-card text-primary shadow-rest"><Icon className="size-5" aria-hidden /></span>
                    <p className="mt-3 font-display text-base font-bold"><span className="sr-only">Step {i + 1}: </span>{title}</p>
                    <p className="mt-1 text-sm text-muted-foreground">{text}</p>
                  </li>
                ))}
              </ol>
            </div>
            <div id="assistant" className="scroll-mt-24"><ChatWindow prefill={prefill} /></div>
          </div>
        </section>

        <VehicleCatalogue onAsk={ask} />
      </main>

      <footer className="border-t bg-card">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-5 py-8 sm:px-8">
          <Wordmark />
          <p className="text-sm text-muted-foreground">The assistant can make mistakes. A team member always confirms prices, bookings and policies.</p>
          <a href="/admin" className="text-sm text-muted-foreground hover:text-foreground sm:hidden">Staff sign-in</a>
        </div>
      </footer>
    </div>
  );
}

"use client";

import Link from "next/link";
import { useState } from "react";
import { CalendarCheck, ChevronDown, Database, HeartHandshake, MessageCircle, Search, ShieldCheck, Sparkles, Users } from "lucide-react";

import { Wordmark } from "@/components/brand";
import { HeroCar } from "@/components/hero-car";
import { ThemeToggle } from "@/components/theme-provider";
import { Button } from "@/components/ui/button";
import { AssistantDrawer } from "@/features/site/assistant-drawer";
import { VehicleCatalogue } from "@/features/site/vehicle-catalogue";

const STEPS = [
  { icon: Search, title: "Tell us what you need", text: "Budget, body type, gearbox. Plain words are fine." },
  { icon: MessageCircle, title: "Get straight answers", text: "Prices and availability come from live stock, never guesses." },
  { icon: CalendarCheck, title: "Book a test drive", text: "Leave your details; our team confirms the slot with you." },
];

const PRINCIPLES = [
  { icon: Database, title: "Only real stock", text: "Every price and every availability you see comes from the showroom's own list, so there is nothing to second-guess." },
  { icon: ShieldCheck, title: "No made-up answers", text: "If the assistant doesn't know, it says so and offers a person, instead of guessing." },
  { icon: Users, title: "People stay in charge", text: "Ask for a team member at any point and they take over the same conversation. Bookings are only confirmed by them." },
  { icon: MessageCircle, title: "The same on web and WhatsApp", text: "Start on the website and continue in WhatsApp, with the same stock, the same answers and the same team behind it." },
];

const FAQ = [
  { q: "Are the prices and cars shown here real?", a: "Yes. The catalogue and the assistant read from the showroom's live inventory. If a car is reserved or sold, it says so." },
  { q: "Can I talk to a real person?", a: "Any time. Ask the assistant for a team member and the conversation is passed to them. You can keep writing in the same chat." },
  { q: "How does a test drive work?", a: "Tell the assistant which car and when. It records your name, number and preferred time as a request. The team contacts you to confirm, and it is only confirmed once they do." },
  { q: "Can I use WhatsApp instead?", a: "Yes. The same assistant answers on WhatsApp with the same stock and the same team behind it." },
  { q: "Does the assistant ever get things wrong?", a: "It can make mistakes, which is why prices, bookings and policies are always confirmed by a team member." },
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
            <a href="#story" className="hidden rounded-lg px-3 py-2 text-sm font-medium text-muted-foreground hover:bg-muted hover:text-foreground md:block">Our story</a>
            <a href="#faq" className="hidden rounded-lg px-3 py-2 text-sm font-medium text-muted-foreground hover:bg-muted hover:text-foreground md:block">FAQ</a>
            <button type="button" onClick={openAssistant} className="rounded-lg px-3 py-2 text-sm font-medium text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none">Assistant</button>
            <ThemeToggle />
            <Button nativeButton={false} render={<a href="/admin" />} variant="outline" size="sm" className="hidden sm:inline-flex">Staff sign-in</Button>
          </nav>
        </div>
      </header>

      <main id="main" tabIndex={-1} className="focus:outline-none">
        <section className="glow relative overflow-hidden border-b">
          <div className="mx-auto grid max-w-7xl items-center gap-6 px-5 pt-12 pb-10 sm:px-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)] lg:gap-4 lg:pt-16 lg:pb-16">
            <div className="rise-in flex flex-col items-start">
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
                className="cta-breathe group mt-9 inline-flex max-w-full items-center gap-4 rounded-full bg-primary py-3 pr-6 pl-3 text-primary-foreground transition-colors duration-200 hover:bg-primary/90 focus-visible:ring-4 focus-visible:ring-ring/50 focus-visible:outline-none active:scale-[0.98] sm:gap-5 sm:py-3.5 sm:pr-10 sm:pl-3.5"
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
            </div>

            <div className="relative">
              <div className="absolute inset-x-[8%] bottom-[8%] h-[46%] rounded-[50%] bg-primary/20 blur-3xl" aria-hidden />
              <HeroCar className="aspect-[5/4] w-full sm:aspect-[16/10] lg:aspect-[5/4]" />
              <p className="t-small pointer-events-none absolute right-0 bottom-0 left-0 text-center text-muted-foreground">Drag to turn the car</p>
              <div className="pointer-events-none absolute bottom-[18%] left-0 hidden rounded-2xl bg-card/90 px-4 py-3 shadow-raised backdrop-blur sm:block">
                <p className="t-micro text-muted-foreground">Prices and stock</p>
                <p className="font-display text-base font-bold">Always live</p>
              </div>
              <div className="pointer-events-none absolute top-[8%] right-0 hidden rounded-2xl bg-card/90 px-4 py-3 shadow-raised backdrop-blur sm:block">
                <p className="t-micro text-muted-foreground">Also on</p>
                <p className="font-display flex items-center gap-1.5 text-base font-bold"><MessageCircle className="size-4 text-success" aria-hidden /> WhatsApp</p>
              </div>
            </div>
          </div>
        </section>

        <section aria-labelledby="how-title" className="border-b bg-card/50">
          <div className="mx-auto max-w-7xl px-5 py-14 sm:px-8 lg:py-20">
            <p className="t-micro font-semibold tracking-[0.18em] text-primary uppercase">How it works</p>
            <h2 id="how-title" className="t-h1 mt-2">From hello to test drive in three steps</h2>
            <ol className="mt-10 grid gap-6 md:grid-cols-3">
              {STEPS.map(({ icon: Icon, title, text }, i) => (
                <li key={title} className="surface relative p-6">
                  <span className="font-display absolute top-5 right-6 text-5xl font-bold text-muted-foreground/25 tabular" aria-hidden>{i + 1}</span>
                  <span className="grid size-11 place-items-center rounded-xl bg-accent text-accent-foreground"><Icon className="size-5" aria-hidden /></span>
                  <p className="t-h3 mt-5"><span className="sr-only">Step {i + 1}: </span>{title}</p>
                  <p className="mt-1.5 text-muted-foreground">{text}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <VehicleCatalogue onAsk={ask} />

        <section id="story" aria-labelledby="story-title" className="scroll-mt-20 border-y bg-card/50">
          <div className="mx-auto grid max-w-7xl gap-12 px-5 py-16 sm:px-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)] lg:gap-16 lg:py-24">
            <div>
              <p className="t-micro font-semibold tracking-[0.18em] text-primary uppercase">Our story</p>
              <h2 id="story-title" className="t-h1 mt-2">Buying a car shouldn&apos;t mean waiting until morning for an answer.</h2>
              <p className="mt-5 flex items-center gap-2 text-sm font-medium text-muted-foreground"><HeartHandshake className="size-4 text-primary" aria-hidden /> A showroom with a helper that never sleeps</p>
            </div>
            <div className="space-y-5 text-[1.0625rem] leading-relaxed text-muted-foreground">
              <p>
                People look at cars late at night and between meetings. They have the same few questions: what is available, what does it cost,
                can I see it. Too often those questions wait for opening hours.
              </p>
              <p>
                AutoMate AI is the showroom&apos;s answer. An assistant that knows exactly what is on the floor, answers in seconds on the website
                or on WhatsApp, and never invents a price. When a person is needed, a team member steps into the same conversation.
              </p>
              <p>
                It does the waiting so the people in the showroom can do what they are good at: helping you choose the right car.
              </p>
            </div>
          </div>
        </section>

        <section aria-labelledby="why-title" className="mx-auto max-w-7xl px-5 py-16 sm:px-8 lg:py-24">
          <p className="t-micro font-semibold tracking-[0.18em] text-primary uppercase">Why AutoMate</p>
          <h2 id="why-title" className="t-h1 mt-2">Helpful, and honest about what it knows</h2>
          <ul className="mt-10 grid gap-6 sm:grid-cols-2">
            {PRINCIPLES.map(({ icon: Icon, title, text }) => (
              <li key={title} className="surface surface-raised flex gap-5 p-6">
                <span className="grid size-12 shrink-0 place-items-center rounded-2xl bg-accent text-accent-foreground"><Icon className="size-6" aria-hidden /></span>
                <div>
                  <h3 className="t-h3">{title}</h3>
                  <p className="mt-1.5 text-muted-foreground">{text}</p>
                </div>
              </li>
            ))}
          </ul>
        </section>

        <section id="faq" aria-labelledby="faq-title" className="scroll-mt-20 border-t bg-card/50">
          <div className="mx-auto grid max-w-7xl gap-10 px-5 py-16 sm:px-8 lg:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)] lg:py-24">
            <div>
              <p className="t-micro font-semibold tracking-[0.18em] text-primary uppercase">Questions</p>
              <h2 id="faq-title" className="t-h1 mt-2">Good things to know</h2>
              <p className="mt-3 text-muted-foreground">Still unsure? Ask the assistant. It answers from the showroom&apos;s own information.</p>
              <Button size="lg" className="mt-6" onClick={openAssistant}><Sparkles aria-hidden /> Ask the assistant</Button>
            </div>
            <div className="divide-y divide-border/70 rounded-2xl border bg-card">
              {FAQ.map(({ q, a }) => (
                <details key={q} className="group px-5 py-4 open:bg-muted/30 first:rounded-t-2xl last:rounded-b-2xl">
                  <summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-display text-base font-bold focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none [&::-webkit-details-marker]:hidden">
                    {q}
                    <ChevronDown className="size-5 shrink-0 text-muted-foreground transition-transform group-open:rotate-180" aria-hidden />
                  </summary>
                  <p className="mt-3 text-muted-foreground">{a}</p>
                </details>
              ))}
            </div>
          </div>
        </section>

        <section aria-labelledby="cta-title" className="px-5 py-16 sm:px-8 lg:py-20">
          <div className="glow surface-raised mx-auto flex max-w-5xl flex-col items-center gap-5 rounded-3xl border bg-card px-6 py-14 text-center">
            <h2 id="cta-title" className="t-h1">Ready when you are.</h2>
            <p className="max-w-lg text-muted-foreground">Tell the assistant what you&apos;re looking for. It&apos;ll find the cars that fit and set up a test drive.</p>
            <Button size="lg" className="h-12 px-6 text-base" onClick={openAssistant}><Sparkles aria-hidden /> Talk to AutoMate AI</Button>
          </div>
        </section>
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

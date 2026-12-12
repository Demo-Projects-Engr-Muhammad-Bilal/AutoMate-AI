"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { ChevronDown, MessageCircle } from "lucide-react";

import { Wordmark } from "@/components/brand";
import { ThemeToggle } from "@/components/theme-provider";
import { VehicleImage } from "@/components/vehicle-image";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { formatPrice } from "@/features/admin/format";
import { AssistantDrawer } from "@/features/site/assistant-drawer";
import { useShowroomCars } from "@/features/site/use-showroom-cars";
import { VehicleCatalogue, VehicleDialog, titleOf } from "@/features/site/vehicle-catalogue";
import type { PublicVehicle } from "@/lib/api";

const STEPS = [
  { title: "Tell us what you need", text: "Budget, body type, gearbox. Plain words are fine." },
  { title: "Get straight answers", text: "Prices and availability come from live stock, never guesses." },
  { title: "Book a test drive", text: "Leave your details and our team confirms the slot with you." },
];

const PRINCIPLES = [
  { title: "Only real stock", text: "Every price and every availability you see comes from the showroom's own list, so there is nothing to second-guess." },
  { title: "No made-up answers", text: "If the assistant doesn't know, it says so and offers a person instead of guessing." },
  { title: "People stay in charge", text: "Ask for a team member at any point and they take over the same conversation. Bookings are only confirmed by them." },
  { title: "The same on web and WhatsApp", text: "Start on the website and continue in WhatsApp, with the same stock, the same answers and the same team behind it." },
];

const FAQ = [
  { q: "Are the prices and cars shown here real?", a: "Yes. The catalogue and the assistant read from the showroom's live inventory. If a car is reserved or sold, it says so." },
  { q: "Can I talk to a real person?", a: "Any time. Ask the assistant for a team member and the conversation is passed to them. You can keep writing in the same chat." },
  { q: "How does a test drive work?", a: "Tell the assistant which car and when. It records your name, number and preferred time as a request. The team contacts you to confirm, and it is only confirmed once they do." },
  { q: "Can I use WhatsApp instead?", a: "Yes. The same assistant answers on WhatsApp with the same stock and the same team behind it." },
  { q: "Does the assistant ever get things wrong?", a: "It can make mistakes, which is why prices, bookings and policies are always confirmed by a team member." },
];

const NAV_LINK = "rounded-md px-3 py-2 text-sm text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring";

export function SiteHome() {
  const [open, setOpen] = useState(false);
  const [prefill, setPrefill] = useState<{ text: string; nonce: number }>();
  const [selected, setSelected] = useState<PublicVehicle | null>(null);
  const { cars, error, retry } = useShowroomCars();

  // The hero shows a real car from stock; the story shows two more.
  const withPhotos = useMemo(() => (cars ?? []).filter((c) => c.images.length > 0), [cars]);
  const featured = withPhotos[0];
  const storyPhotos = withPhotos.slice(1, 3);

  // Every entry point goes through here so there is exactly one assistant.
  const openAssistant = () => setOpen(true);
  function ask(text: string) {
    setPrefill({ text, nonce: Date.now() });
    setOpen(true);
  }

  return (
    <div className="min-h-dvh">
      <a href="#main" className="sr-only z-40 rounded-md bg-primary px-3 py-2 text-primary-foreground focus:not-sr-only focus:fixed focus:top-3 focus:left-3">Skip to content</a>
      <header className="sticky top-0 z-30 border-b bg-background">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-5 sm:px-8">
          <Link href="/" aria-label="AutoMate AI home"><Wordmark /></Link>
          <nav aria-label="Main" className="flex items-center">
            <a href="#cars" className={`${NAV_LINK} hidden sm:block`}>Cars</a>
            <a href="#story" className={`${NAV_LINK} hidden md:block`}>Our story</a>
            <a href="#faq" className={`${NAV_LINK} hidden md:block`}>FAQ</a>
            <button type="button" onClick={openAssistant} className={NAV_LINK}>Assistant</button>
            <ThemeToggle />
            <a href="/admin" className={`${NAV_LINK} hidden lg:block`}>Staff sign-in</a>
          </nav>
        </div>
      </header>

      <main id="main" tabIndex={-1} className="focus:outline-none">
        <section className="border-b">
          <div className="mx-auto grid max-w-6xl gap-10 px-5 py-12 sm:px-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:items-center lg:gap-14 lg:py-20">
            <div>
              <h1 className="t-display">Your next car starts with a conversation.</h1>
              <p className="mt-5 max-w-md text-lg text-muted-foreground">
                Ask about the cars on our floor, compare two you like, or book a test drive. Every answer comes from real stock and real prices.
              </p>
              <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-3">
                <Button size="lg" className="h-12 px-6 text-base" onClick={openAssistant}>
                  <MessageCircle aria-hidden /> Talk to AutoMate AI
                </Button>
                <a href="#cars" className="text-sm font-medium underline-offset-4 hover:underline">Browse the cars</a>
              </div>
              <p className="mt-4 text-sm text-muted-foreground">Also answers on WhatsApp. A team member can join any time.</p>
            </div>

            <div>
              {featured ? (
                <button type="button" onClick={() => setSelected(featured)} className="group block w-full text-left focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring" aria-label={`View details for ${titleOf(featured)}`}>
                  <VehicleImage src={featured.images[0]} alt={titleOf(featured)} className="aspect-[4/3] w-full rounded-md transition-opacity group-hover:opacity-95" />
                  <div className="mt-3 flex items-baseline justify-between gap-4">
                    <p className="font-medium">{titleOf(featured)}</p>
                    <p className="shrink-0 text-sm text-muted-foreground tabular">{formatPrice(featured.price, featured.currency)}</p>
                  </div>
                </button>
              ) : (
                <Skeleton className="aspect-[4/3] w-full rounded-md" aria-hidden={!error} />
              )}
            </div>
          </div>
        </section>

        <section aria-labelledby="how-title" className="border-b">
          <div className="mx-auto max-w-6xl px-5 py-14 sm:px-8 lg:py-20">
            <h2 id="how-title" className="t-h1">How it works</h2>
            <ol className="mt-8 grid gap-x-10 gap-y-8 md:grid-cols-3">
              {STEPS.map(({ title, text }, i) => (
                <li key={title} className="border-t pt-4">
                  <p className="t-small text-muted-foreground tabular">Step {i + 1}</p>
                  <h3 className="t-h3 mt-1">{title}</h3>
                  <p className="mt-1.5 text-muted-foreground">{text}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <VehicleCatalogue cars={cars} error={error} onRetry={retry} onOpen={setSelected} />

        <section id="story" aria-labelledby="story-title" className="scroll-mt-16 border-t">
          <div className="mx-auto max-w-6xl px-5 py-16 sm:px-8 lg:py-24">
            <div className="grid gap-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:gap-14">
              <h2 id="story-title" className="t-h1 max-w-md">Buying a car shouldn&apos;t mean waiting until morning for an answer.</h2>
              <div className="max-w-xl space-y-4 text-[1.0625rem] leading-relaxed text-muted-foreground">
                <p>
                  People look at cars late at night and between meetings. They have the same few questions: what is available, what does it cost,
                  can I see it. Too often those questions wait for opening hours.
                </p>
                <p>
                  AutoMate AI is the showroom&apos;s answer. An assistant that knows exactly what is on the floor, answers in seconds on the website
                  or on WhatsApp, and never invents a price. When a person is needed, a team member steps into the same conversation.
                </p>
                <p>It does the waiting so the people in the showroom can do what they are good at: helping you choose the right car.</p>
              </div>
            </div>
            {storyPhotos.length === 2 && (
              <div className="mt-12 grid gap-4 sm:grid-cols-2">
                {storyPhotos.map((c) => (
                  <VehicleImage key={c.id} src={c.images[0]} alt={titleOf(c)} className="aspect-[16/10] w-full rounded-md" />
                ))}
              </div>
            )}
          </div>
        </section>

        <section aria-labelledby="why-title" className="border-t">
          <div className="mx-auto max-w-6xl px-5 py-16 sm:px-8 lg:py-24">
            <h2 id="why-title" className="t-h1">Helpful, and honest about what it knows</h2>
            <dl className="mt-10 grid gap-x-12 gap-y-8 sm:grid-cols-2">
              {PRINCIPLES.map(({ title, text }) => (
                <div key={title} className="border-t pt-4">
                  <dt className="t-h3">{title}</dt>
                  <dd className="mt-1.5 text-muted-foreground">{text}</dd>
                </div>
              ))}
            </dl>
          </div>
        </section>

        <section id="faq" aria-labelledby="faq-title" className="scroll-mt-16 border-t">
          <div className="mx-auto grid max-w-6xl gap-8 px-5 py-16 sm:px-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:gap-14 lg:py-24">
            <div>
              <h2 id="faq-title" className="t-h1">Questions</h2>
              <p className="mt-3 max-w-sm text-muted-foreground">Still unsure? Ask the assistant. It answers from the showroom&apos;s own information.</p>
            </div>
            <div className="divide-y border-y">
              {FAQ.map(({ q, a }) => (
                <details key={q} className="group py-4">
                  <summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-medium focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring [&::-webkit-details-marker]:hidden">
                    {q}
                    <ChevronDown className="size-4 shrink-0 text-muted-foreground transition-transform group-open:rotate-180" aria-hidden />
                  </summary>
                  <p className="mt-3 max-w-xl text-muted-foreground">{a}</p>
                </details>
              ))}
            </div>
          </div>
        </section>

        <section aria-labelledby="cta-title" className="border-t bg-muted/50">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-6 px-5 py-14 sm:px-8">
            <div>
              <h2 id="cta-title" className="t-h2">Ready when you are.</h2>
              <p className="mt-1 text-muted-foreground">Tell the assistant what you&apos;re looking for and it will find the cars that fit.</p>
            </div>
            <Button size="lg" onClick={openAssistant}><MessageCircle aria-hidden /> Talk to AutoMate AI</Button>
          </div>
        </section>
      </main>

      <footer className="border-t">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 pt-8 pb-24 sm:px-8">
          <Wordmark />
          <p className="text-sm text-muted-foreground">The assistant can make mistakes. A team member always confirms prices, bookings and policies.</p>
        </div>
      </footer>

      {/* Fixed launcher: stays put while the page scrolls. It stays mounted (the drawer covers it) so focus can return to it. */}
      <button
        type="button"
        onClick={openAssistant}
        aria-label="Talk to AutoMate AI"
        className="fixed right-[max(1.25rem,env(safe-area-inset-right))] bottom-[max(1.25rem,env(safe-area-inset-bottom))] z-40 inline-flex h-12 items-center gap-2.5 rounded-lg bg-primary px-4 text-sm font-medium text-primary-foreground shadow-float transition-colors hover:bg-[color-mix(in_oklch,var(--primary),var(--foreground)_12%)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring sm:right-8 sm:bottom-8"
      >
        <MessageCircle className="size-5" aria-hidden />
        <span className="hidden sm:inline">Talk to AutoMate AI</span>
      </button>

      <AssistantDrawer open={open} onOpenChange={setOpen} prefill={prefill} />
      <VehicleDialog
        v={selected}
        onClose={() => setSelected(null)}
        onAsk={(v) => {
          setSelected(null);
          ask(`Tell me more about the ${titleOf(v)}`);
        }}
      />
    </div>
  );
}

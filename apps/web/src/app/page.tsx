import { CalendarCheck, MessageCircle, Search } from "lucide-react";

import { ChatWindow } from "@/features/chat/chat-window";

const FEATURES = [
  { icon: Search, title: "Find the right car", text: "Describe what you need in plain words." },
  { icon: MessageCircle, title: "Get straight answers", text: "Ask about the showroom any time of day." },
  { icon: CalendarCheck, title: "Request a test drive", text: "Leave your details and our team follows up." },
];

export default function Home() {
  return (
    <div className="min-h-dvh bg-[#f5f2ec] text-stone-900">
      <header className="border-b border-stone-200/70">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-4">
          <p className="text-lg font-semibold tracking-tight">
            AutoMate<span className="text-amber-500">.</span>
          </p>
          <a href="/admin" className="text-xs text-stone-500 hover:text-stone-800">Staff sign-in</a>
        </div>
      </header>

      <main className="mx-auto grid max-w-6xl gap-10 px-5 py-10 lg:grid-cols-[1fr_minmax(0,460px)] lg:items-center lg:py-14">
        <div className="max-w-xl">
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-amber-600">Talk to the showroom</p>
          <h1 className="mt-3 text-4xl font-semibold leading-[1.1] tracking-tight sm:text-5xl">
            Your next car starts with a conversation.
          </h1>
          <p className="mt-4 text-base text-stone-600">
            Ask our assistant about the showroom, the cars you&apos;re weighing up, or arranging a test drive.
            The same assistant also answers on WhatsApp.
          </p>
          <ul className="mt-8 space-y-4">
            {FEATURES.map(({ icon: Icon, title, text }) => (
              <li key={title} className="flex gap-3">
                <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-white text-stone-800 ring-1 ring-stone-200">
                  <Icon className="size-4" aria-hidden />
                </span>
                <div>
                  <p className="text-sm font-medium">{title}</p>
                  <p className="text-sm text-stone-500">{text}</p>
                </div>
              </li>
            ))}
          </ul>
        </div>

        <ChatWindow />
      </main>
    </div>
  );
}

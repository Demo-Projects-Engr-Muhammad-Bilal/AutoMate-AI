import { ThemeProvider } from "@/components/theme-provider";
import type { Metadata } from "next";
import { Corben, Figtree } from "next/font/google";
import type { ReactNode } from "react";

import { THEME_INIT_SCRIPT } from "@/components/theme-provider";
import "./globals.css";

// Corben is the brand/display face (headings, wordmark, big figures). Figtree carries all dense,
// operational text. Both are self-hosted by next/font with size-adjusted fallbacks: no layout shift.
const corben = Corben({ subsets: ["latin"], weight: ["400", "700"], variable: "--font-corben", display: "swap" });
const figtree = Figtree({ subsets: ["latin"], variable: "--font-figtree", display: "swap" });

export const metadata: Metadata = {
  title: "AutoMate AI | Car Showroom Assistant",
  description: "Browse the showroom, ask about cars and book a test drive.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={`${corben.variable} ${figtree.variable} h-full antialiased`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body className="flex min-h-full flex-col"><ThemeProvider>{children}</ThemeProvider></body>
    </html>
  );
}

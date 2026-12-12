import type { BadgeTone } from "@/components/ui/badge";

export function formatPrice(price: string | number, currency: string): string {
  const amount = typeof price === "string" ? Number(price) : price;
  return `${currency} ${amount.toLocaleString("en-US", { maximumFractionDigits: 2 })}`;
}

export function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" });
}

export function formatDate(iso: string): string {
  return new Date(`${iso}T00:00:00`).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", year: "numeric" });
}

export function label(value: string): string {
  if (value.toLowerCase() === "whatsapp") return "WhatsApp";
  if (["cvt", "dct", "cng", "lpg", "suv"].includes(value.toLowerCase())) return value.toUpperCase();
  return value.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());
}

export const STATUS_TONE: Record<string, BadgeTone> = {
  available: "green",
  reserved: "amber",
  sold: "neutral",
  new: "blue",
  contacted: "amber",
  confirmed: "green",
  completed: "neutral",
  cancelled: "red",
  active: "green",
  handover: "brass",
  human: "blue",
  closed: "neutral",
  uploaded: "blue",
  processing: "amber",
  ready: "green",
  failed: "red",
};

/** "just now", "5 min ago", "3 h ago", or a short date. */
export function timeAgo(iso: string, now: number = Date.now()): string {
  const seconds = Math.max(0, Math.round((now - new Date(iso).getTime()) / 1000));
  if (seconds < 45) return "just now";
  if (seconds < 3600) return `${Math.max(1, Math.round(seconds / 60))} min ago`;
  if (seconds < 86400) return `${Math.round(seconds / 3600)} h ago`;
  return new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short" });
}

/** WhatsApp ids are bare numbers; website visitors are anonymous random ids. */
export function customerName(channel: string, ref: string | null): string {
  if (channel === "whatsapp") return ref ? `+${ref}` : "WhatsApp customer";
  return ref ? `Visitor ${ref.slice(-4)}` : "Website visitor";
}

export const CONVERSATION_STATUS_LABEL: Record<string, string> = {
  active: "AI replying",
  handover: "Needs a person",
  human: "With a person",
  closed: "Resolved",
};

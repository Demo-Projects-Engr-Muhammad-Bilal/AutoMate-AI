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
  handover: "red",
  closed: "neutral",
  uploaded: "blue",
  processing: "amber",
  ready: "green",
  failed: "red",
};

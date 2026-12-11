"use client";

import { MessageCircle, Globe, Search } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { EmptyState, LoadingRows } from "@/features/admin/admin-shell";
import { CONVERSATION_STATUS_LABEL, STATUS_TONE, customerName, timeAgo } from "@/features/admin/format";
import type { ConversationSummary } from "@/lib/admin-api";
import { cn } from "@/lib/utils";

export type InboxView = "queue" | "mine" | "all" | "resolved";

export const VIEWS: { id: InboxView; label: string }[] = [
  { id: "queue", label: "Needs a person" },
  { id: "mine", label: "Mine" },
  { id: "all", label: "All" },
  { id: "resolved", label: "Resolved" },
];

export function ChannelIcon({ channel, className }: { channel: string; className?: string }) {
  const Icon = channel === "whatsapp" ? MessageCircle : Globe;
  return <Icon className={cn("size-4", channel === "whatsapp" ? "text-success" : "text-info", className)} aria-label={channel === "whatsapp" ? "WhatsApp" : "Website"} role="img" />;
}

interface Props {
  items: ConversationSummary[] | null;
  loading: boolean;
  selectedId: string | null;
  onSelect: (id: string) => void;
  view: InboxView;
  onView: (view: InboxView) => void;
  channel: string;
  onChannel: (channel: string) => void;
  query: string;
  onQuery: (query: string) => void;
}

export function ConversationList({ items, loading, selectedId, onSelect, view, onView, channel, onChannel, query, onQuery }: Props) {
  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="space-y-2 border-b p-3">
        <div role="tablist" aria-label="Inbox view" className="flex flex-wrap gap-1">
          {VIEWS.map((v) => (
            <button
              key={v.id}
              role="tab"
              aria-selected={view === v.id}
              onClick={() => onView(v.id)}
              className={cn(
                "rounded-md px-2.5 py-1 text-sm text-muted-foreground transition-colors hover:bg-accent focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none",
                view === v.id && "bg-primary text-primary-foreground hover:bg-primary/90",
              )}
            >
              {v.label}
            </button>
          ))}
        </div>
        <div className="flex gap-2">
          <div className="relative min-w-0 flex-1">
            <Search className="pointer-events-none absolute top-1/2 left-2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
            <Input aria-label="Search by number or admin" placeholder="Search number…" value={query} onChange={(e) => onQuery(e.target.value)} className="pl-8" />
          </div>
          <NativeSelect aria-label="Channel" value={channel} onChange={(e) => onChannel(e.target.value)} className="w-32 shrink-0">
            <option value="">All channels</option>
            <option value="website">Website</option>
            <option value="whatsapp">WhatsApp</option>
          </NativeSelect>
        </div>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto">
        {loading && !items ? (
          <LoadingRows rows={5} />
        ) : items?.length === 0 ? (
          <EmptyState title={view === "queue" ? "Nobody is waiting" : "No conversations here"} description={view === "queue" ? "Customers who ask for a person appear here." : "Try another view or clear the search."} />
        ) : (
          <ul aria-label="Conversations">
            {items?.map((c) => (
              <li key={c.id}>
                <button
                  onClick={() => onSelect(c.id)}
                  aria-current={selectedId === c.id ? "true" : undefined}
                  className={cn(
                    "flex w-full flex-col gap-1 border-b px-3 py-2.5 text-left transition-colors hover:bg-accent focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none",
                    selectedId === c.id && "bg-accent",
                  )}
                >
                  <span className="flex items-center gap-2">
                    <ChannelIcon channel={c.channel} />
                    <span className="flex-1 truncate text-sm font-medium">{customerName(c.channel, c.customer_ref)}</span>
                    {c.awaiting_reply && <span className="size-2 rounded-full bg-danger" role="img" aria-label="Customer is waiting for a reply" />}
                    <span className="text-xs text-muted-foreground">{timeAgo(c.updated_at)}</span>
                  </span>
                  <span className="truncate text-xs text-muted-foreground">
                    {c.last_message_role === "assistant" ? "Reply: " : ""}
                    {c.last_message ?? "No messages"}
                  </span>
                  <span className="flex flex-wrap items-center gap-1.5">
                    <Badge tone={STATUS_TONE[c.status]}>{CONVERSATION_STATUS_LABEL[c.status] ?? c.status}</Badge>
                    {c.assigned_email && <span className="truncate text-xs text-muted-foreground">{c.assigned_email}</span>}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

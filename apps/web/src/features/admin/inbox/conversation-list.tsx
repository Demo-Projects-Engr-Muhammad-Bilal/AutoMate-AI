"use client";

import { MessageCircle, Globe } from "lucide-react";

import { FilterTabs } from "@/components/filter-tabs";
import { SearchInput } from "@/components/search-input";
import { Badge } from "@/components/ui/badge";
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
  return <Icon className={cn("size-4 text-muted-foreground", className)} aria-label={channel === "whatsapp" ? "WhatsApp" : "Website"} role="img" />;
}

/** Round avatar: the customer's initial for WhatsApp numbers is meaningless, so the channel icon is the identity. */
export function CustomerAvatar({ channel, className }: { channel: string; className?: string }) {
  return (
    <span className={cn("grid size-9 shrink-0 place-items-center rounded-md bg-muted", className)}>
      <ChannelIcon channel={channel} className="size-4" />
    </span>
  );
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
      <div className="space-y-3 border-b px-4 pt-2 pb-4">
        <FilterTabs ariaLabel="Inbox view" className="gap-4 border-b" value={view} onChange={onView} tabs={VIEWS} />
        <div className="flex gap-2">
          <SearchInput className="min-w-0 flex-1" aria-label="Search by number or admin" placeholder="Search number…" value={query} onChange={(e) => onQuery(e.target.value)} />
          <NativeSelect aria-label="Channel" value={channel} onChange={(e) => onChannel(e.target.value)} className="w-36 shrink-0">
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
          <ul aria-label="Conversations" className="p-2">
            {items?.map((c) => (
              <li key={c.id}>
                <button
                  onClick={() => onSelect(c.id)}
                  aria-current={selectedId === c.id ? "true" : undefined}
                  className={cn(
                    "flex w-full items-start gap-3 rounded-md px-3 py-3 text-left transition-colors hover:bg-muted/60 focus-visible:outline-2 focus-visible:outline-ring",
                    selectedId === c.id && "bg-muted hover:bg-muted",
                  )}
                >
                  <CustomerAvatar channel={c.channel} />
                  <span className="min-w-0 flex-1">
                    <span className="flex items-center gap-2">
                      <span className={cn("flex-1 truncate text-sm", c.awaiting_reply ? "font-semibold" : "font-medium")}>{customerName(c.channel, c.customer_ref)}</span>
                      {c.awaiting_reply && <span className="size-2 shrink-0 rounded-full bg-brass" role="img" aria-label="Customer is waiting for a reply" />}
                      <span className="t-micro shrink-0 text-muted-foreground">{timeAgo(c.updated_at)}</span>
                    </span>
                    <span className="mt-0.5 block truncate text-sm text-muted-foreground">
                      {c.last_message_role === "assistant" ? "Reply: " : ""}
                      {c.last_message ?? "No messages"}
                    </span>
                    <span className="mt-2 flex flex-wrap items-center gap-2">
                      <Badge tone={STATUS_TONE[c.status]}>{CONVERSATION_STATUS_LABEL[c.status] ?? c.status}</Badge>
                      {c.assigned_email && <span className="t-micro truncate text-muted-foreground">{c.assigned_email.split("@")[0]}</span>}
                    </span>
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

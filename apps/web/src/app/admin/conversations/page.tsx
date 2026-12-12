"use client";

import { useMemo, useState } from "react";
import { Inbox } from "lucide-react";

import { EmptyState, ErrorNote, PageHeader } from "@/features/admin/admin-shell";
import { ConversationList, type InboxView } from "@/features/admin/inbox/conversation-list";
import { ThreadPanel } from "@/features/admin/inbox/thread-panel";
import { useAdminData, usePolling } from "@/features/admin/use-admin-data";
import { adminApi, type ConversationFilters } from "@/lib/admin-api";
import { cn } from "@/lib/utils";

const VIEW_FILTERS: Record<InboxView, ConversationFilters> = {
  queue: { status: "handover" },
  mine: { status: "human", assigned: "me" },
  all: {},
  resolved: { status: "closed" },
};

export default function InboxPage() {
  const [view, setView] = useState<InboxView>("queue");
  const [channel, setChannel] = useState("");
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<string | null>(null);

  const filters = useMemo<ConversationFilters>(() => ({ ...VIEW_FILTERS[view], channel, q: query.trim() }), [view, channel, query]);
  const { data, error, loading, reload } = useAdminData(() => adminApi.listConversations(filters), JSON.stringify(filters));
  usePolling(reload, 8000);

  return (
    <>
      <PageHeader compact title="Inbox" description="Website and WhatsApp customers in one place. Claiming a conversation pauses the AI until you hand it back." />
      <ErrorNote message={error} />
      <div className="surface grid h-[calc(100dvh-11.5rem)] min-h-[30rem] grid-cols-[minmax(0,1fr)] overflow-hidden lg:grid-cols-[21rem_minmax(0,1fr)] xl:grid-cols-[22rem_minmax(0,1fr)]">
        <div className={cn("min-h-0 min-w-0 border-r", selected && "hidden lg:block")}>
          <ConversationList
            items={data}
            loading={loading}
            selectedId={selected}
            onSelect={setSelected}
            view={view}
            onView={setView}
            channel={channel}
            onChannel={setChannel}
            query={query}
            onQuery={setQuery}
          />
        </div>
        <div className={cn("min-h-0 min-w-0", !selected && "hidden lg:block")}>
          {selected ? (
            <ThreadPanel key={selected} id={selected} onBack={() => setSelected(null)} onChanged={reload} />
          ) : (
            <EmptyState icon={Inbox} title="Select a conversation" description="Pick a customer from the list to read the conversation and reply." />
          )}
        </div>
      </div>
    </>
  );
}

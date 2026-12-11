"use client";

import { useState } from "react";
import { Globe, MessageCircle } from "lucide-react";

import { MessageMarkdown } from "@/components/chat/message-markdown";
import { MessageAttachments } from "@/components/chat/vehicle-gallery";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/input";
import { ErrorNote, PageHeader } from "@/features/admin/admin-shell";
import { STATUS_TONE, formatDateTime, label } from "@/features/admin/format";
import { useAdminData } from "@/features/admin/use-admin-data";
import { adminApi, type ConversationStatus } from "@/lib/admin-api";
import { cn } from "@/lib/utils";

function ChannelIcon({ channel }: { channel: string }) {
  const Icon = channel === "whatsapp" ? MessageCircle : Globe;
  return <Icon className="size-3.5" aria-label={label(channel)} />;
}

function ConversationPanel({ id, onChanged }: { id: string; onChanged: () => void }) {
  const { data, error, loading, mutate } = useAdminData(() => adminApi.getConversation(id), id);
  const setStatus = async (status: ConversationStatus) => {
    if (await mutate(() => adminApi.setConversationStatus(id, status))) onChanged();
  };

  if (loading && !data) return <p className="p-4 text-sm text-stone-500">Loading conversation…</p>;
  if (!data) return <ErrorNote message={error} />;
  return (
    <div className="flex h-full flex-col">
      <div className="space-y-2 border-b border-stone-200 p-4">
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone={STATUS_TONE[data.status]}>{data.status === "handover" ? "Needs a human" : label(data.status)}</Badge>
          <span className="inline-flex items-center gap-1 text-xs text-stone-500">
            <ChannelIcon channel={data.channel} /> {label(data.channel)}
            {data.channel === "whatsapp" && data.customer_ref ? ` +${data.customer_ref}` : ""} · started {formatDateTime(data.created_at)}
          </span>
        </div>
        {data.handover_reason && (
          <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800">
            <span className="font-medium">Handover reason:</span> {data.handover_reason}
          </p>
        )}
        <div className="flex flex-wrap gap-2">
          {data.status === "handover" && (
            <Button size="sm" onClick={() => setStatus("active")}>Mark as handled</Button>
          )}
          {data.status !== "handover" && (
            <Button size="sm" variant="outline" onClick={() => setStatus("handover")}>Flag for a human</Button>
          )}
          {data.status !== "closed" && (
            <Button size="sm" variant="outline" onClick={() => setStatus("closed")}>Close conversation</Button>
          )}
        </div>
        <ErrorNote message={error} />
      </div>
      <ol className="flex-1 space-y-3 overflow-y-auto p-4">
        {data.messages.map((m) => (
          <li key={m.id} className={cn("max-w-[85%]", m.role === "user" ? "ml-auto text-right" : "")}>
            <div
              className={cn(
                "inline-block rounded-2xl px-3 py-2 text-left text-sm",
                m.role === "user" ? "bg-stone-900 whitespace-pre-wrap text-white" : "bg-stone-100 text-stone-800",
              )}
            >
              {m.role === "assistant" ? (
                <>
                  <MessageMarkdown content={m.content} />
                  <MessageAttachments attachments={m.attachments} />
                </>
              ) : (
                m.content
              )}
            </div>
            <p className="mt-0.5 text-[11px] text-stone-400">
              {m.role === "user" ? "Customer" : "Assistant"} · {formatDateTime(m.created_at)}
              {m.metadata.tools?.length ? ` · tools: ${m.metadata.tools.map((t) => t.tool + (t.ok ? "" : " (failed)")).join(", ")}` : ""}
              {m.metadata.whatsapp_delivery ? ` · WhatsApp: ${m.metadata.whatsapp_delivery}` : ""}
            </p>
          </li>
        ))}
      </ol>
    </div>
  );
}

export default function ConversationsPage() {
  const [channel, setChannel] = useState("");
  const [status, setStatus] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const { data, error, loading, reload } = useAdminData(
    () => adminApi.listConversations({ channel, status }),
    `${channel}|${status}`,
  );

  return (
    <>
      <PageHeader title="Conversations" description="Website and WhatsApp conversations with the assistant." />
      <ErrorNote message={error} />
      <div className="mb-3 flex flex-wrap gap-2">
        <Select aria-label="Channel" value={channel} onChange={(e) => setChannel(e.target.value)} className="w-40">
          <option value="">All channels</option>
          <option value="website">Website</option>
          <option value="whatsapp">WhatsApp</option>
        </Select>
        <Select aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)} className="w-48">
          <option value="">All statuses</option>
          <option value="handover">Needs a human</option>
          <option value="active">Active</option>
          <option value="closed">Closed</option>
        </Select>
      </div>
      <div className="grid gap-4 lg:grid-cols-[minmax(0,380px)_1fr]">
        <ul className="max-h-[70vh] divide-y divide-stone-100 overflow-y-auto rounded-xl bg-white ring-1 ring-stone-200">
          {loading && !data && <li className="p-4 text-sm text-stone-500">Loading…</li>}
          {data?.length === 0 && <li className="p-4 text-sm text-stone-500">No conversations match.</li>}
          {data?.map((c) => (
            <li key={c.id}>
              <button
                onClick={() => setSelected(c.id)}
                aria-current={selected === c.id}
                className={cn("w-full p-3 text-left hover:bg-stone-50", selected === c.id && "bg-amber-50")}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1 text-xs text-stone-500">
                    <ChannelIcon channel={c.channel} />
                    {c.channel === "whatsapp" && c.customer_ref ? ` +${c.customer_ref} ·` : ""} {formatDateTime(c.updated_at)} · {c.message_count} messages
                  </span>
                  {c.status !== "active" && (
                    <Badge tone={STATUS_TONE[c.status]}>{c.status === "handover" ? "Needs a human" : label(c.status)}</Badge>
                  )}
                </div>
                <p className="mt-1 line-clamp-2 text-sm text-stone-700">{c.last_message ?? "No messages yet"}</p>
              </button>
            </li>
          ))}
        </ul>
        <div className="min-h-[50vh] rounded-xl bg-white ring-1 ring-stone-200">
          {selected ? (
            <ConversationPanel key={selected} id={selected} onChanged={() => void reload()} />
          ) : (
            <p className="p-4 text-sm text-stone-500">Select a conversation to read it.</p>
          )}
        </div>
      </div>
    </>
  );
}

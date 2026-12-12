"use client";

import { useEffect, useMemo, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { ArrowLeft, Bot, Send, UserCheck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { ErrorNote, LoadingRows } from "@/features/admin/admin-shell";
import { useAuth } from "@/features/admin/auth-context";
import { CONVERSATION_STATUS_LABEL, STATUS_TONE, customerName, formatDateTime, label } from "@/features/admin/format";
import { ChannelIcon, CustomerAvatar } from "@/features/admin/inbox/conversation-list";
import { useAdminData, usePolling } from "@/features/admin/use-admin-data";
import { adminApi, type ConversationDetail } from "@/lib/admin-api";
import { DetailsAside, EVENT_LABEL, HandlingBand } from "@/features/admin/inbox/thread-details";
import { Bubble } from "@/features/admin/inbox/thread-messages";

export function ThreadPanel({ id, onBack, onChanged }: { id: string; onBack: () => void; onChanged: () => void }) {
  const { session, can } = useAuth();
  const { data, error, loading, reload, mutate, setError } = useAdminData(() => adminApi.getConversation(id), id);
  const team = useAdminData(adminApi.team);
  usePolling(reload, 4000);

  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [retrying, setRetrying] = useState<string | null>(null);
  const pendingId = useRef<string | null>(null);
  const bottom = useRef<HTMLDivElement>(null);

  const conv: ConversationDetail | null = data && data.id === id ? data : null;
  const lastMessageId = conv?.messages.at(-1)?.id;
  useEffect(() => {
    bottom.current?.scrollIntoView?.({ block: "end" });
  }, [lastMessageId, id]);

  const mine = conv?.assigned_email != null && conv.assigned_email === session?.email;
  const heldByOther = conv?.status === "human" && !mine;
  const isManager = can("admin");

  const events = useMemo(() => conv?.events ?? [], [conv]);

  async function act(name: string, fn: () => Promise<unknown>, done: string) {
    setBusy(name);
    setNotice(null);
    const ok = await mutate(fn);
    setBusy(null);
    if (ok) {
      setNotice(done);
      onChanged();
    }
  }

  async function send(event?: FormEvent) {
    event?.preventDefault();
    const text = draft.trim();
    if (!text || sending || !conv) return;
    setSending(true);
    setNotice(null);
    // The same id is reused if this send has to be repeated, so the customer can never get it twice.
    pendingId.current ??= crypto.randomUUID();
    const ok = await mutate(() => adminApi.sendReply(conv.id, text, pendingId.current as string));
    setSending(false);
    if (ok) {
      pendingId.current = null;
      setDraft("");
      onChanged();
    }
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void send();
    }
  }

  if (!conv) {
    return (
      <div className="flex h-full flex-col">
        <div className="border-b p-3 lg:hidden">
          <Button variant="ghost" size="sm" onClick={onBack}><ArrowLeft aria-hidden /> Inbox</Button>
        </div>
        {loading ? <LoadingRows rows={4} /> : <div className="p-4"><ErrorNote message={error ?? "Conversation not found."} /></div>}
      </div>
    );
  }

  const closed = conv.status === "closed";
  const canWrite = !closed && !heldByOther;
  const placeholder = closed
    ? "This conversation is resolved."
    : heldByOther
      ? `Being handled by ${conv.assigned_email}. Take it over to reply.`
      : conv.status === "active"
        ? "Replying here pauses the AI for this customer…"
        : "Write a reply to the customer…";

  return (
    <div className="grid h-full min-h-0 grid-cols-[minmax(0,1fr)] min-[1500px]:grid-cols-[minmax(0,1fr)_17.5rem]">
    <div className="flex h-full min-h-0 min-w-0 flex-col">
      <div className="space-y-3 border-b p-4 sm:px-5">
        <div className="flex items-center gap-3">
          <Button variant="ghost" size="icon" onClick={onBack} aria-label="Back to inbox" className="lg:hidden"><ArrowLeft aria-hidden /></Button>
          <CustomerAvatar channel={conv.channel} className="size-9" />
          <div className="min-w-0 flex-1">
            <h2 className="t-h3 truncate">{customerName(conv.channel, conv.customer_ref)}</h2>
            <p className="t-small flex items-center gap-1.5 text-muted-foreground">
              <ChannelIcon channel={conv.channel} className="size-3.5" /> {conv.channel === "whatsapp" ? "WhatsApp" : "Website chat"}
              {conv.handover_reason && conv.status !== "active" && <span className="truncate">, {conv.handover_reason}</span>}
            </p>
          </div>
          <Badge tone={STATUS_TONE[conv.status]} className="hidden sm:inline-flex">{CONVERSATION_STATUS_LABEL[conv.status]}</Badge>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {conv.status !== "human" && !closed && (
            <Button size="sm" disabled={busy !== null} onClick={() => act("claim", () => adminApi.claimConversation(conv.id), "You are handling this conversation. The AI is paused.")}>
              <UserCheck aria-hidden /> {busy === "claim" ? "Claiming…" : "Claim"}
            </Button>
          )}
          {heldByOther && isManager && (
            <Button size="sm" variant="outline" disabled={busy !== null} onClick={() => window.confirm(`Take this conversation over from ${conv.assigned_email}?`) && void act("takeover", () => adminApi.claimConversation(conv.id, true), "You took this conversation over.")}>
              Take over
            </Button>
          )}
          {conv.status === "human" && (mine || isManager) && (
            <Button size="sm" variant="outline" disabled={busy !== null} onClick={() => act("release", () => adminApi.releaseConversation(conv.id), "Released back to the queue.")}>
              Release
            </Button>
          )}
          {!closed && (mine || isManager || conv.assigned_to === null) && (team.data?.length ?? 0) > 1 && (
            <NativeSelect
              aria-label="Assign to"
              className="h-8 w-44 text-sm"
              value=""
              disabled={busy !== null}
              onChange={(e) => e.target.value && void act("assign", () => adminApi.assignConversation(conv.id, e.target.value), "Assigned.")}
            >
              <option value="">Assign to…</option>
              {team.data?.map((m) => <option key={m.user_id} value={m.user_id}>{m.email}</option>)}
            </NativeSelect>
          )}
          {!closed && (mine || isManager || conv.assigned_to === null) && (
            <Button size="sm" variant="outline" disabled={busy !== null} onClick={() => act("resolve", () => adminApi.resolveConversation(conv.id), "Marked as resolved.")}>
              Resolve
            </Button>
          )}
          {conv.status !== "active" && (mine || isManager || conv.assigned_to === null) && (
            <Button size="sm" variant="outline" disabled={busy !== null} onClick={() => act("resume", () => adminApi.resumeAi(conv.id), "The AI will answer this customer again.")}>
              <Bot aria-hidden /> Resume AI
            </Button>
          )}
        </div>
        <p role="status" aria-live="polite" className="text-sm text-success empty:hidden">{notice}</p>
      </div>
      <HandlingBand conv={conv} mine={mine} />

      <div className="min-h-0 flex-1 space-y-4 overflow-y-auto p-4 sm:p-5" role="log" aria-label="Messages">
        {conv.messages.map((m) => (
          <Bubble
            key={m.id}
            message={m}
            retrying={retrying === m.id}
            onRetry={async () => {
              setRetrying(m.id);
              await mutate(() => adminApi.retryReply(conv.id, m.id));
              setRetrying(null);
            }}
          />
        ))}
        {events.length > 0 && (
          <details className="rounded-md border p-3 text-xs text-muted-foreground min-[1500px]:hidden">
            <summary className="cursor-pointer select-none">Activity ({events.length})</summary>
            <ul className="mt-2 space-y-1">
              {events.map((e) => (
                <li key={e.id}>
                  {formatDateTime(e.created_at)}, {EVENT_LABEL[e.type] ?? label(e.type)}
                  {e.actor_email ? ` by ${e.actor_email}` : ""}
                  {e.detail ? ` (${e.detail})` : ""}
                </li>
              ))}
            </ul>
          </details>
        )}
        <div ref={bottom} />
      </div>

      <div className="border-t bg-card p-3 sm:p-4">
        <ErrorNote message={error} />
        {conv.channel === "whatsapp" && canWrite && (
          <p className="mb-2 text-xs text-muted-foreground">WhatsApp only allows free-form replies within 24 hours of the customer&apos;s last message.</p>
        )}
        <form onSubmit={send} className="flex items-end gap-2">
          <label htmlFor="reply" className="sr-only">Reply to customer</label>
          <Textarea
            id="reply"
            value={draft}
            onChange={(e) => { setDraft(e.target.value.slice(0, 2000)); if (error) setError(null); }}
            onKeyDown={onKeyDown}
            placeholder={placeholder}
            rows={2}
            disabled={!canWrite || sending}
            className="max-h-40 min-h-12 resize-none rounded-md px-3 py-3"
          />
          <Button type="submit" disabled={!canWrite || sending || !draft.trim()} aria-label="Send reply" className="h-12 px-5">
            <Send aria-hidden /> {sending ? "Sending…" : "Send"}
          </Button>
        </form>
      </div>
    </div>
    <DetailsAside conv={conv} events={events} />
    </div>
  );
}

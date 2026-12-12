"use client";

import { useEffect, useMemo, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { ArrowLeft, Bot, CheckCheck, Check, CircleAlert, Clock, RotateCcw, Send, ShieldCheck, User, UserCheck } from "lucide-react";

import { MessageMarkdown } from "@/components/chat/message-markdown";
import { MessageAttachments } from "@/components/chat/vehicle-gallery";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { ErrorNote, LoadingRows } from "@/features/admin/admin-shell";
import { useAuth } from "@/features/admin/auth-context";
import { CONVERSATION_STATUS_LABEL, STATUS_TONE, customerName, formatDateTime, label } from "@/features/admin/format";
import { ChannelIcon, CustomerAvatar } from "@/features/admin/inbox/conversation-list";
import { useAdminData, usePolling } from "@/features/admin/use-admin-data";
import { adminApi, type AdminMessage, type ConversationDetail } from "@/lib/admin-api";
import { cn } from "@/lib/utils";

const EVENT_LABEL: Record<string, string> = {
  handover_requested: "Customer asked for a person",
  claimed: "Claimed",
  taken_over: "Taken over",
  assigned: "Assigned",
  released: "Released to the queue",
  resolved: "Resolved",
  ai_resumed: "AI resumed",
  reopened_by_customer: "Customer wrote again; AI resumed",
};

/** One-line delivery state for an admin message. */
function Delivery({ message, onRetry, retrying }: { message: AdminMessage; onRetry: () => void; retrying: boolean }) {
  const m = message.metadata;
  if (m.sender !== "human") return null;
  const failed = m.delivery === "failed" || m.whatsapp_delivery === "failed";
  if (failed) {
    return (
      <span className="mt-1 flex flex-wrap items-center gap-2 text-xs text-danger" role="alert">
        <CircleAlert className="size-3.5" aria-hidden /> Not delivered{m.whatsapp_error ?? m.delivery_error ? `: ${m.whatsapp_error ?? m.delivery_error}` : ""}
        <button onClick={onRetry} disabled={retrying} className="inline-flex items-center gap-1 font-medium underline underline-offset-2 disabled:opacity-50">
          <RotateCcw className="size-3" aria-hidden /> {retrying ? "Sending…" : "Send again"}
        </button>
      </span>
    );
  }
  const state = m.whatsapp_delivery ?? m.delivery ?? "sent";
  const Icon = state === "read" || state === "delivered" ? CheckCheck : Check;
  return (
    <span className="mt-1 flex items-center gap-1 text-xs text-muted-foreground">
      <Icon className={cn("size-3.5", state === "read" && "text-info")} aria-hidden /> {label(state)}
    </span>
  );
}

function Bubble({ message, onRetry, retrying }: { message: AdminMessage; onRetry: () => void; retrying: boolean }) {
  const customer = message.sender === "customer";
  const human = message.sender === "human";
  return (
    <div className={cn("flex", customer ? "justify-start" : "justify-end")}>
      <div className={cn("max-w-[88%] min-w-0 sm:max-w-[78%]", !customer && "text-right")}>
        <p className={cn("mb-1 flex items-center gap-1.5 text-xs text-muted-foreground", customer ? "justify-start" : "justify-end")}>
          {customer ? <User className="size-3" aria-hidden /> : human ? <UserCheck className="size-3" aria-hidden /> : <Bot className="size-3" aria-hidden />}
          <span className="font-medium text-foreground/80">{customer ? "Customer" : human ? (message.metadata.admin_email ?? "Team") : "AI assistant"}</span>
          <span>{formatDateTime(message.created_at)}</span>
        </p>
        <div
          className={cn(
            "inline-block rounded-2xl px-4 py-2.5 text-left text-[0.9375rem] leading-relaxed break-words",
            customer
              ? "rounded-tl-md bg-muted"
              : human
                ? "rounded-tr-md bg-primary text-primary-foreground shadow-rest"
                : "rounded-tr-md bg-accent text-accent-foreground ring-1 ring-primary/15",
          )}
        >
          {customer || human ? <span className="whitespace-pre-wrap">{message.content}</span> : <MessageMarkdown content={message.content} />}
          {!customer && !human && <MessageAttachments attachments={message.attachments} />}
        </div>
        <Delivery message={message} onRetry={onRetry} retrying={retrying} />
      </div>
    </div>
  );
}

/** Who is answering this customer right now. The most important fact in the inbox, so it gets its own band. */
function HandlingBand({ conv, mine }: { conv: ConversationDetail; mine: boolean }) {
  const map = {
    active: { icon: Bot, text: "The AI is answering this customer.", cls: "bg-success/10 text-success" },
    handover: { icon: Clock, text: "This customer is waiting for a person. The AI is paused.", cls: "bg-brass/25 text-brass-foreground dark:bg-brass/15 dark:text-brass" },
    human: {
      icon: ShieldCheck,
      text: mine ? "You are handling this conversation. The AI is paused." : `${conv.assigned_email ?? "A team member"} is handling this conversation. The AI is paused.`,
      cls: "bg-info/10 text-info",
    },
    closed: { icon: Check, text: "Resolved. If the customer writes again, the AI picks it up.", cls: "bg-muted text-muted-foreground" },
  } as const;
  const m = map[conv.status as keyof typeof map] ?? map.active;
  const Icon = m.icon;
  return (
    <p className={cn("flex items-center gap-2 px-4 py-2 text-sm font-medium sm:px-5", m.cls)}>
      <Icon className="size-4 shrink-0" aria-hidden /> {m.text}
    </p>
  );
}

function Detail({ term, children }: { term: string; children: React.ReactNode }) {
  return (
    <div className="grid gap-0.5">
      <dt className="text-xs text-muted-foreground">{term}</dt>
      <dd className="text-sm font-medium break-words">{children}</dd>
    </div>
  );
}

/** Right-hand customer and activity panel (wide screens). */
function DetailsAside({ conv, events }: { conv: ConversationDetail; events: ConversationDetail["events"] }) {
  return (
    <aside aria-label="Customer details" className="hidden min-h-0 overflow-y-auto border-l bg-muted/30 p-5 min-[1500px]:block">
      <div className="flex flex-col items-center gap-2 text-center">
        <CustomerAvatar channel={conv.channel} className="size-14" />
        <p className="t-h3">{customerName(conv.channel, conv.customer_ref)}</p>
        <Badge tone={STATUS_TONE[conv.status]} dot>{CONVERSATION_STATUS_LABEL[conv.status]}</Badge>
      </div>
      <dl className="mt-6 space-y-4">
        <Detail term="Channel">{conv.channel === "whatsapp" ? "WhatsApp" : "Website chat"}</Detail>
        <Detail term="Contact">{conv.channel === "whatsapp" && conv.customer_ref ? `+${conv.customer_ref}` : "Not shared"}</Detail>
        <Detail term="First message">{formatDateTime(conv.created_at)}</Detail>
        <Detail term="Handled by">{conv.status === "human" ? (conv.assigned_email ?? "Unassigned") : conv.status === "active" ? "AI assistant" : conv.assigned_email ?? "Nobody yet"}</Detail>
        {conv.handover_reason && conv.status !== "active" && <Detail term="Reason for handover">{conv.handover_reason}</Detail>}
      </dl>
      <h3 className="t-h3 mt-8 mb-3">Activity</h3>
      {events.length === 0 ? (
        <p className="text-sm text-muted-foreground">Nothing yet.</p>
      ) : (
        <ol className="relative space-y-4 border-l border-border pl-4">
          {events.map((e) => (
            <li key={e.id} className="relative text-sm">
              <span className="absolute top-1.5 -left-[1.3125rem] size-2 rounded-full bg-primary" aria-hidden />
              <p className="font-medium">{EVENT_LABEL[e.type] ?? label(e.type)}</p>
              <p className="text-xs text-muted-foreground">
                {formatDateTime(e.created_at)}
                {e.actor_email ? ` by ${e.actor_email}` : ""}
              </p>
            </li>
          ))}
        </ol>
      )}
    </aside>
  );
}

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
              {conv.handover_reason && conv.status !== "active" && <span className="truncate">· {conv.handover_reason}</span>}
            </p>
          </div>
          <Badge tone={STATUS_TONE[conv.status]} dot className="hidden sm:inline-flex">{CONVERSATION_STATUS_LABEL[conv.status]}</Badge>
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
          <details className="rounded-xl border p-3 text-xs text-muted-foreground min-[1500px]:hidden">
            <summary className="cursor-pointer select-none">Activity ({events.length})</summary>
            <ul className="mt-2 space-y-1">
              {events.map((e) => (
                <li key={e.id}>
                  {formatDateTime(e.created_at)} · {EVENT_LABEL[e.type] ?? label(e.type)}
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
            className="max-h-40 min-h-12 resize-none rounded-2xl px-4 py-3"
          />
          <Button type="submit" disabled={!canWrite || sending || !draft.trim()} aria-label="Send reply" className="h-12 rounded-2xl px-5">
            <Send aria-hidden /> {sending ? "Sending…" : "Send"}
          </Button>
        </form>
      </div>
    </div>
    <DetailsAside conv={conv} events={events} />
    </div>
  );
}

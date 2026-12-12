import { Bot, Check, Clock, ShieldCheck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { CONVERSATION_STATUS_LABEL, STATUS_TONE, customerName, formatDateTime, label } from "@/features/admin/format";
import { CustomerAvatar } from "@/features/admin/inbox/conversation-list";
import type { ConversationDetail } from "@/lib/admin-api";
import { cn } from "@/lib/utils";

export const EVENT_LABEL: Record<string, string> = {
  handover_requested: "Customer asked for a person",
  claimed: "Claimed",
  taken_over: "Taken over",
  assigned: "Assigned",
  released: "Released to the queue",
  resolved: "Resolved",
  ai_resumed: "AI resumed",
  deleted_by_customer: "Customer deleted this chat",
  reopened_by_customer: "Customer wrote again; AI resumed",
};

/** Who is answering this customer right now. The most important fact in the inbox, so it gets its own band. */
export function HandlingBand({ conv, mine }: { conv: ConversationDetail; mine: boolean }) {
  const map = {
    active: { icon: Bot, text: "The AI is answering this customer.", cls: "text-muted-foreground" },
    handover: { icon: Clock, text: "This customer is waiting for a person. The AI is paused.", cls: "text-brass-foreground" },
    human: {
      icon: ShieldCheck,
      text: mine ? "You are handling this conversation. The AI is paused." : `${conv.assigned_email ?? "A team member"} is handling this conversation. The AI is paused.`,
      cls: "text-foreground",
    },
    closed: { icon: Check, text: "Resolved. If the customer writes again, the AI picks it up.", cls: "text-muted-foreground" },
  } as const;
  const m = map[conv.status as keyof typeof map] ?? map.active;
  const Icon = m.icon;
  return (
    <p className={cn("flex items-center gap-2 border-b px-4 py-2 text-sm font-medium sm:px-5", m.cls)}>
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
export function DetailsAside({ conv, events }: { conv: ConversationDetail; events: ConversationDetail["events"] }) {
  return (
    <aside aria-label="Customer details" className="hidden min-h-0 overflow-y-auto border-l p-5 min-[1500px]:block">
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

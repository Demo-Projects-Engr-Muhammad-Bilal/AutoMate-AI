import { Bot, Check, CheckCheck, CircleAlert, RotateCcw, User, UserCheck } from "lucide-react";

import { MessageMarkdown } from "@/components/chat/message-markdown";
import { MessageAttachments } from "@/components/chat/vehicle-gallery";
import { formatDateTime, label } from "@/features/admin/format";
import type { AdminMessage } from "@/lib/admin-api";
import { cn } from "@/lib/utils";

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

export function Bubble({ message, onRetry, retrying }: { message: AdminMessage; onRetry: () => void; retrying: boolean }) {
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
            "inline-block rounded-lg px-3.5 py-2.5 text-left text-[0.9375rem] leading-relaxed break-words",
            customer
              ? "bg-muted"
              : human
                ? "bg-primary text-primary-foreground"
                : "border bg-card",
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

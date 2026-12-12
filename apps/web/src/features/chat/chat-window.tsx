"use client";

import { useCallback, useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { ArrowUp, CarFront, Plus, RotateCcw, TriangleAlert, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { MessageMarkdown } from "@/components/chat/message-markdown";
import { MessageAttachments } from "@/components/chat/vehicle-gallery";
import { Textarea } from "@/components/ui/textarea";
import { ApiError, getConversation, sendChatMessage, warmUpBackend, type ChatMessage, type ConversationStatus } from "@/lib/api";
import { getSessionId, getStoredConversationId, storeConversationId } from "@/lib/chat-session";
import { cn } from "@/lib/utils";

const SUGGESTIONS = [
  "What can you help me with?",
  "I'm looking for an automatic SUV",
  "How do I book a test drive?",
];

const MAX_LENGTH = 2000;
const SLOW_HINT_MS = 8_000;
const POLL_MS = 5_000;

type PendingMessage = ChatMessage & { failed?: boolean };

/** `prefill.nonce` changes each time a caller wants to drop new text into the composer. */
export function ChatWindow({ prefill, className, variant = "card", onClose }: { prefill?: { text: string; nonce: number }; className?: string; variant?: "card" | "drawer"; onClose?: () => void }) {
  const [messages, setMessages] = useState<PendingMessage[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastFailed, setLastFailed] = useState<string | null>(null);
  const [slow, setSlow] = useState(false);
  const [status, setStatus] = useState<ConversationStatus>("active");
  const conversationId = useRef<string | null>(null);
  const sessionId = useRef<string | null>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  // Drop externally supplied text into the composer (adjusting state during render, keyed on the nonce).
  const [seenNonce, setSeenNonce] = useState<number>();
  if (prefill && prefill.nonce !== seenNonce) {
    setSeenNonce(prefill.nonce);
    setInput(prefill.text.slice(0, MAX_LENGTH));
  }
  useEffect(() => {
    if (prefill) inputRef.current?.focus();
  }, [prefill]);

  // Restore this browser's conversation, if any.
  useEffect(() => {
    sessionId.current = getSessionId();
    const stored = getStoredConversationId();
    if (!stored) {
      warmUpBackend(); // nothing to restore: still wake the backend before the first message
      return;
    }
    conversationId.current = stored;
    getConversation(stored, sessionId.current)
      .then((conv) => {
        setMessages(conv.messages);
        setStatus(conv.status ?? "active");
      })
      .catch((err) => {
        // Only forget the conversation if the backend says it doesn't exist;
        // a temporary outage must not lose the customer's history.
        if (err instanceof ApiError && err.status === 404) {
          conversationId.current = null;
          storeConversationId(null);
        }
      });
  }, []);

  // Keep the latest message in view, but never yank someone who has scrolled up to read.
  const logRef = useRef<HTMLDivElement>(null);
  const stickToBottom = useRef(true);
  const autoScrollUntil = useRef(0); // scroll events during our own smooth scroll are not the reader's choice
  function onLogScroll() {
    const el = logRef.current;
    if (el && el.clientHeight > 0 && Date.now() > autoScrollUntil.current) stickToBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 96;
  }
  // The drawer keeps this mounted while closed (hidden elements lose their scroll position),
  // so jump to the latest message whenever the log becomes visible again.
  useEffect(() => {
    const el = logRef.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    let wasHidden = el.clientHeight === 0;
    const observer = new ResizeObserver(() => {
      const hidden = el.clientHeight === 0;
      if (wasHidden && !hidden) {
        el.scrollTop = el.scrollHeight;
        stickToBottom.current = true;
      }
      wasHidden = hidden;
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  useEffect(() => {
    const el = logRef.current;
    if (!el) return;
    const last = messages[messages.length - 1];
    if (stickToBottom.current || last?.role === "user") {
      const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
      autoScrollUntil.current = Date.now() + (reduce ? 0 : 800);
      el.scrollTo?.({ top: el.scrollHeight, behavior: reduce ? "auto" : "smooth" });
      stickToBottom.current = true;
    }
  }, [messages, sending]);

  // While the showroom team is involved, pick up their replies (the AI is silent then).
  const awaitingTeam = status === "handover" || status === "human";
  useEffect(() => {
    if (!awaitingTeam || sending) return;
    const timer = setInterval(() => {
      if (document.visibilityState === "hidden" || !conversationId.current || !sessionId.current) return;
      getConversation(conversationId.current, sessionId.current)
        .then((conv) => {
          setStatus(conv.status ?? "active");
          setMessages((prev) => [...conv.messages, ...prev.filter((m) => m.failed)]);
        })
        .catch(() => undefined); // a missed poll is retried on the next tick
    }, POLL_MS);
    return () => clearInterval(timer);
  }, [awaitingTeam, sending]);

  // Explain long waits (backend waking up after being idle).
  useEffect(() => {
    if (!sending) return;
    const timer = setTimeout(() => setSlow(true), SLOW_HINT_MS);
    return () => clearTimeout(timer);
  }, [sending]);

  const send = useCallback(
    async (text: string, retrying = false) => {
      const message = text.trim();
      if (!message || sending) return;
      setError(null);
      setLastFailed(null);
      setSlow(false);
      setSending(true);
      if (!retrying) {
        setMessages((prev) => [
          ...prev,
          { id: `local-${Date.now()}`, role: "user", content: message, created_at: new Date().toISOString() },
        ]);
        setInput("");
      } else {
        setMessages((prev) => prev.map((m) => (m.failed ? { ...m, failed: false } : m)));
      }

      try {
        const res = await sendChatMessage({
          message,
          sessionId: sessionId.current ?? getSessionId(),
          conversationId: conversationId.current,
        });
        conversationId.current = res.conversation_id;
        storeConversationId(res.conversation_id);
        setStatus(res.status ?? "active");
        if (res.reply) setMessages((prev) => [...prev, res.reply as ChatMessage]);
      } catch (err) {
        const apiError = err instanceof ApiError ? err : null;
        if (apiError?.conversationId) {
          conversationId.current = apiError.conversationId;
          storeConversationId(apiError.conversationId);
        }
        if (apiError?.code === "not_found") {
          // Stored conversation no longer exists; start fresh on the next send.
          conversationId.current = null;
          storeConversationId(null);
        }
        setError(apiError?.message ?? "Something went wrong. Please try again.");
        setLastFailed(message);
        setMessages((prev) => {
          const copy = [...prev];
          for (let i = copy.length - 1; i >= 0; i--) {
            if (copy[i].role === "user") {
              copy[i] = { ...copy[i], failed: true };
              break;
            }
          }
          return copy;
        });
      } finally {
        setSending(false);
      }
    },
    [sending],
  );

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    void send(input);
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void send(input);
    }
  }

  function startNewChat() {
    conversationId.current = null;
    storeConversationId(null);
    setMessages([]);
    setStatus("active");
    setError(null);
    setLastFailed(null);
  }

  return (
    <section
      aria-label="Showroom assistant chat"
      className={cn(variant === "drawer" ? "flex h-full min-h-0 w-full flex-col overflow-hidden bg-card" : "surface-raised flex h-[min(680px,calc(100dvh-7rem))] w-full flex-col overflow-hidden rounded-3xl bg-card", className)}
    >
      <header className="flex shrink-0 items-center justify-between gap-3 border-b px-5 py-4">
        <div className="flex min-w-0 items-center gap-3">
          <span className="grid size-9 place-items-center rounded-xl bg-primary text-primary-foreground">
            <CarFront className="size-5" aria-hidden />
          </span>
          <div>
            <p className="font-display text-base font-bold">{awaitingTeam ? "Showroom team" : "Showroom assistant"}</p>
            <p className="text-xs text-muted-foreground">
              {status === "human"
                ? "A team member is chatting with you"
                : status === "handover"
                  ? "A team member has been notified"
                  : "Usually replies in a few seconds"}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-1">
          {messages.length > 0 && (
            <Button variant="ghost" size="sm" onClick={startNewChat} disabled={sending} aria-label="New chat">
              <Plus aria-hidden /> <span className="hidden sm:inline">New chat</span>
            </Button>
          )}
          {onClose && (
            <Button variant="ghost" size="icon" onClick={onClose} aria-label="Close assistant"><X aria-hidden /></Button>
          )}
        </div>
      </header>

      <div ref={logRef} onScroll={onLogScroll} className="scroll-quiet min-h-0 flex-1 space-y-4 overflow-x-hidden overflow-y-auto px-5 py-6" role="log" aria-live="polite" aria-label="Conversation">
        {messages.length === 0 && (
          <div className="mx-auto max-w-sm pt-6 text-center">
            <p className="t-h3">Hi, how can we help today?</p>
            <p className="mt-1 text-sm text-muted-foreground">
              Ask about the showroom, the cars you&apos;re considering, or booking a test drive.
            </p>
            <div className="mt-5 flex flex-col gap-2">
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => void send(s)}
                  className="rounded-xl border bg-card px-4 py-2.5 text-left text-sm text-foreground/80 transition-colors hover:border-primary/40 hover:bg-accent focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((m) => (
          <div key={m.id} className={cn("flex", m.role === "user" ? "justify-end" : "justify-start")}>
            <div
              data-role={m.role}
              className={cn(
                "max-w-[85%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed",
                m.role === "user"
                  ? "whitespace-pre-wrap rounded-br-md bg-primary text-primary-foreground"
                  : "rounded-bl-md bg-muted text-foreground",
                m.failed && "opacity-60",
              )}
            >
              {m.role === "assistant" ? (
                <>
                  {m.sender === "human" && <p className="mb-1 text-xs font-medium text-muted-foreground">Showroom team</p>}
                  <MessageMarkdown content={m.content} />
                  <MessageAttachments attachments={m.attachments} />
                </>
              ) : (
                m.content
              )}
            </div>
          </div>
        ))}

        {awaitingTeam && !sending && (
          <p role="status" className="rounded-xl bg-brass/20 px-3 py-2 text-center text-xs text-foreground">
            {status === "human"
              ? "You are now chatting with the showroom team. The assistant is paused."
              : "Your request was passed to the showroom team. They will reply here; you can keep writing."}
          </p>
        )}

        {sending && (
          <div className="flex flex-col items-start gap-1.5" aria-label="Assistant is typing">
            <div className="flex gap-1 rounded-2xl rounded-bl-md bg-muted px-4 py-3.5">
              {[0, 150, 300].map((delay) => (
                <span
                  key={delay}
                  className="size-1.5 animate-bounce rounded-full bg-muted-foreground/60"
                  style={{ animationDelay: `${delay}ms` }}
                />
              ))}
            </div>
            {slow && sending && (
              <p className="px-1 text-xs text-muted-foreground">
                The assistant is starting up. This can take up to a minute the first time.
              </p>
            )}
          </div>
        )}
        
      </div>

      {error && (
        <div role="alert" className="mx-5 mb-3 flex shrink-0 items-start gap-2 rounded-xl bg-danger/10 px-3 py-2.5 text-sm text-danger">
          <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
          <span className="flex-1">{error}</span>
          {lastFailed && (
            <button
              type="button"
              onClick={() => void send(lastFailed, true)}
              className="inline-flex items-center gap-1 font-medium underline-offset-2 hover:underline"
            >
              <RotateCcw className="size-3.5" aria-hidden /> Retry
            </button>
          )}
        </div>
      )}

      <form onSubmit={onSubmit} className="flex shrink-0 items-end gap-2 border-t p-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
        <label htmlFor="chat-input" className="sr-only">
          Message
        </label>
        <Textarea
          ref={inputRef}
          id="chat-input"
          value={input}
          onChange={(e) => setInput(e.target.value.slice(0, MAX_LENGTH))}
          onKeyDown={onKeyDown}
          placeholder="Type your message…"
          rows={1}
          className="max-h-32 min-h-11 resize-none rounded-xl bg-muted/50 focus-visible:bg-card"
          disabled={sending}
        />
        <Button
          type="submit"
          size="icon"
          aria-label="Send message"
          disabled={sending || !input.trim()}
          className="size-11 shrink-0 rounded-xl"
        >
          <ArrowUp className="size-5" aria-hidden />
        </Button>
      </form>
    </section>
  );
}

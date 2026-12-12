"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError, deleteChat, getConversation, sendChatMessage, warmUpBackend, type ChatMessage, type ConversationStatus } from "@/lib/api";
import { forgetVisitor, getSessionId, getStoredConversationId, hasChatHistory, storeConversationId } from "@/lib/chat-session";

const SLOW_HINT_MS = 8_000;
const POLL_MS = 5_000;

export type PendingMessage = ChatMessage & { failed?: boolean };

/**
 * This browser's conversation with the showroom: restoring it, sending and retrying messages, and
 * picking up replies from the team. `onAccepted` runs when a new (not retried) message is queued.
 */
export function useChat(onAccepted?: () => void) {
  const [messages, setMessages] = useState<PendingMessage[]>([]);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastFailed, setLastFailed] = useState<string | null>(null);
  const [slow, setSlow] = useState(false);
  const [status, setStatus] = useState<ConversationStatus>("active");
  const [remembered, setRemembered] = useState(false);
  const conversationId = useRef<string | null>(null);
  const sessionId = useRef<string | null>(null);

  // Restore this browser's conversation, if any.
  useEffect(() => {
    sessionId.current = getSessionId();
    // eslint-disable-next-line react-hooks/set-state-in-effect -- browser storage is only readable after hydration
    setRemembered(hasChatHistory());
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
        onAccepted?.();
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
        setRemembered(true);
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
    [sending, onAccepted],
  );

  function reset() {
    conversationId.current = null;
    storeConversationId(null);
    setMessages([]);
    setStatus("active");
    setError(null);
    setLastFailed(null);
  }


  /** Ask the showroom to forget this browser. Nothing is cleared here unless it did. */
  async function forget() {
    try {
      await deleteChat(sessionId.current ?? getSessionId());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "We couldn't delete your chat. Please try again.");
      return;
    }
    forgetVisitor();
    sessionId.current = getSessionId();
    reset();
    setRemembered(false);
  }

  return { messages, sending, error, lastFailed, slow, status, awaitingTeam, remembered, send, reset, forget };
}

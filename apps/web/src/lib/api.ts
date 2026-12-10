export type ChatRole = "user" | "assistant";

export interface ChatMessage {
  id: string;
  role: ChatRole;
  content: string;
  created_at: string;
}

export interface ChatResponse {
  conversation_id: string;
  reply: ChatMessage;
}

export interface ConversationResponse {
  id: string;
  channel: string;
  created_at: string;
  messages: ChatMessage[];
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string,
    readonly conversationId?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

const NETWORK_MESSAGE =
  "We couldn't reach the showroom assistant. Check your connection and try again.";

async function request<T>(path: string, init?: RequestInit, timeoutMs = 45_000): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...init?.headers },
      signal: controller.signal,
    });
  } catch {
    throw new ApiError(NETWORK_MESSAGE, 0, "network_error");
  } finally {
    clearTimeout(timer);
  }

  const body = await res.json().catch(() => null);
  if (!res.ok) {
    const err = body?.error;
    throw new ApiError(
      err?.message ?? "Something went wrong. Please try again.",
      res.status,
      err?.code ?? "unknown_error",
      err?.conversation_id,
    );
  }
  return body as T;
}

export function sendChatMessage(params: {
  message: string;
  sessionId: string;
  conversationId?: string | null;
}): Promise<ChatResponse> {
  return request<ChatResponse>("/api/chat", {
    method: "POST",
    body: JSON.stringify({
      message: params.message,
      session_id: params.sessionId,
      conversation_id: params.conversationId ?? null,
    }),
  });
}

export function getConversation(conversationId: string, sessionId: string): Promise<ConversationResponse> {
  const query = new URLSearchParams({ session_id: sessionId });
  return request<ConversationResponse>(`/api/conversations/${encodeURIComponent(conversationId)}?${query}`);
}

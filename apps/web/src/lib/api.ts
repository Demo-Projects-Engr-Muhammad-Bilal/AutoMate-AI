export type ChatRole = "user" | "assistant";

export interface GalleryImage {
  url: string;
  alt: string;
}

/** Structured content sent with a message (built by the backend from database records). */
export interface MessageAttachment {
  type: "vehicle_gallery";
  title: string;
  images: GalleryImage[];
}

export interface ChatMessage {
  id: string;
  role: ChatRole;
  content: string;
  created_at: string;
  attachments?: MessageAttachment[];
  /** customer | ai | human; human replies come from the showroom team. */
  sender?: "customer" | "ai" | "human";
}

/** active: the AI answers. handover: waiting for a person. human: a team member is replying. closed: resolved. */
export type ConversationStatus = "active" | "handover" | "human" | "closed";

export interface ChatResponse {
  conversation_id: string;
  /** null while a person handles the conversation: the AI stays silent. */
  reply: ChatMessage | null;
  status?: ConversationStatus;
}

export interface ConversationResponse {
  id: string;
  channel: string;
  status?: ConversationStatus;
  created_at: string;
  messages: ChatMessage[];
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string,
    readonly conversationId?: string,
    readonly details?: { field: string; message: string }[],
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

const NETWORK_MESSAGE =
  "We couldn't reach the showroom assistant. Check your connection and try again.";

// The backend runs on Render's free tier, which sleeps when idle; waking it can take
// about a minute, so allow 90 s before giving up.
const REQUEST_TIMEOUT_MS = 90_000;

export async function request<T>(path: string, init?: RequestInit, timeoutMs = REQUEST_TIMEOUT_MS): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      ...init,
      // FormData bodies (file uploads) must let the browser set the multipart boundary.
      headers: init?.body instanceof FormData ? init?.headers : { "Content-Type": "application/json", ...init?.headers },
      signal: controller.signal,
    });
  } catch {
    throw new ApiError(NETWORK_MESSAGE, 0, "network_error");
  } finally {
    clearTimeout(timer);
  }

  if (res.status === 204) return undefined as T;
  const body = await res.json().catch(() => null);
  if (!res.ok) {
    const err = body?.error;
    throw new ApiError(
      err?.message ?? "Something went wrong. Please try again.",
      res.status,
      err?.code ?? "unknown_error",
      err?.conversation_id,
      err?.details,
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

/** Fire-and-forget request that starts waking a sleeping backend while the visitor reads the page. */
export function warmUpBackend(): void {
  fetch(`${API_URL}/health`, { method: "GET" }).catch(() => undefined);
}

/** The showroom assistant forgets this browser: its chats and what it learned. */
export function deleteChat(sessionId: string): Promise<void> {
  const query = new URLSearchParams({ session_id: sessionId });
  return request<void>(`/api/chat?${query}`, { method: "DELETE" });
}

export function getConversation(conversationId: string, sessionId: string): Promise<ConversationResponse> {
  const query = new URLSearchParams({ session_id: sessionId });
  return request<ConversationResponse>(`/api/conversations/${encodeURIComponent(conversationId)}?${query}`);
}

export interface PublicVehicle {
  id: string;
  make: string;
  model: string;
  variant: string | null;
  model_year: number;
  price: string;
  currency: string;
  transmission: string;
  fuel_type: string;
  body_type: string | null;
  mileage_km: number;
  condition: string;
  color: string | null;
  description: string | null;
  specifications: Record<string, string | number | boolean>;
  availability: "available" | "reserved" | "sold";
  images: string[];
}

/** Active showroom stock, straight from the same inventory the assistant uses. */
export function listPublicVehicles(): Promise<PublicVehicle[]> {
  return request<PublicVehicle[]>("/api/vehicles?limit=50", undefined, 30_000);
}

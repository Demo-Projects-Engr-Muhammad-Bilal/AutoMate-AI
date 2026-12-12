const SESSION_KEY = "automate-ai.session-id";
const CONVERSATION_KEY = "automate-ai.conversation-id";
const HISTORY_KEY = "automate-ai.has-history";

function randomId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID().replace(/-/g, "");
  }
  return Array.from({ length: 32 }, () => Math.floor(Math.random() * 16).toString(16)).join("");
}

/** Anonymous id for this browser. The backend only lets this id read its own conversations. */
export function getSessionId(): string {
  let id = localStorage.getItem(SESSION_KEY);
  if (!id) {
    id = randomId();
    localStorage.setItem(SESSION_KEY, id);
  }
  return id;
}

export function getStoredConversationId(): string | null {
  return localStorage.getItem(CONVERSATION_KEY);
}

export function storeConversationId(id: string | null): void {
  if (id) {
    localStorage.setItem(CONVERSATION_KEY, id);
    localStorage.setItem(HISTORY_KEY, "1");
  } else localStorage.removeItem(CONVERSATION_KEY);
}

/** Whether this browser has chatted before, even if the screen now shows a new chat. */
export function hasChatHistory(): boolean {
  return localStorage.getItem(HISTORY_KEY) !== null || getStoredConversationId() !== null;
}

/** Drop this browser's identity, so the next message starts as a new visitor. */
export function forgetVisitor(): void {
  for (const key of [SESSION_KEY, CONVERSATION_KEY, HISTORY_KEY]) localStorage.removeItem(key);
}

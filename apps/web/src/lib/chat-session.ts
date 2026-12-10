const SESSION_KEY = "automate-ai.session-id";
const CONVERSATION_KEY = "automate-ai.conversation-id";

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
  if (id) localStorage.setItem(CONVERSATION_KEY, id);
  else localStorage.removeItem(CONVERSATION_KEY);
}

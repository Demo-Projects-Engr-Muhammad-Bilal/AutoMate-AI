/**
 * Admin API client. Sign-in goes through the backend (which talks to Supabase Auth), so the
 * browser only ever holds the admin's own session tokens, kept in sessionStorage (cleared
 * when the tab closes). Every admin request is authorised again by the backend.
 */
import { ApiError, request, type MessageAttachment } from "@/lib/api";

const SESSION_KEY = "automate-ai.admin-session";

export interface AdminSession {
  access_token: string;
  refresh_token: string;
  expires_at: number | null;
  email: string;
}

export function getAdminSession(): AdminSession | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = sessionStorage.getItem(SESSION_KEY);
    return raw ? (JSON.parse(raw) as AdminSession) : null;
  } catch {
    return null;
  }
}

const SESSION_EVENT = "automate-ai:admin-session";

export function storeAdminSession(session: AdminSession | null): void {
  if (session) sessionStorage.setItem(SESSION_KEY, JSON.stringify(session));
  else sessionStorage.removeItem(SESSION_KEY);
  window.dispatchEvent(new Event(SESSION_EVENT));
}

/** For useSyncExternalStore: the stored session as a string (stable between reads). */
export const adminSessionStore = {
  subscribe(onChange: () => void) {
    window.addEventListener(SESSION_EVENT, onChange);
    window.addEventListener("storage", onChange);
    return () => {
      window.removeEventListener(SESSION_EVENT, onChange);
      window.removeEventListener("storage", onChange);
    };
  },
  getSnapshot: () => sessionStorage.getItem(SESSION_KEY),
  getServerSnapshot: () => undefined,
};

export async function adminLogin(email: string, password: string): Promise<AdminSession> {
  const session = await request<AdminSession>("/api/admin/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  storeAdminSession(session);
  return session;
}

export function adminLogout(): void {
  storeAdminSession(null);
}

let refreshing: Promise<AdminSession | null> | null = null;

async function refreshSession(): Promise<AdminSession | null> {
  const current = getAdminSession();
  if (!current) return null;
  refreshing ??= request<AdminSession>("/api/admin/auth/refresh", {
    method: "POST",
    body: JSON.stringify({ refresh_token: current.refresh_token }),
  })
    .then((next) => {
      storeAdminSession(next);
      return next;
    })
    .catch(() => {
      storeAdminSession(null);
      return null;
    })
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

export class SessionExpiredError extends ApiError {
  constructor() {
    super("Your session has expired. Please sign in again.", 401, "session_expired");
  }
}

/** Authenticated request; refreshes the access token once on 401, then gives up. */
export async function adminRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const send = (session: AdminSession) =>
    request<T>(path, { ...init, headers: { ...init.headers, Authorization: `Bearer ${session.access_token}` } });

  let session = getAdminSession();
  if (!session) throw new SessionExpiredError();
  try {
    return await send(session);
  } catch (err) {
    if (!(err instanceof ApiError) || err.status !== 401) throw err;
    session = await refreshSession();
    if (!session) throw new SessionExpiredError();
    return send(session);
  }
}

// ---------- types matching the backend schemas ----------

export type Availability = "available" | "reserved" | "sold";
export type TestDriveStatus = "new" | "contacted" | "confirmed" | "completed" | "cancelled";
export type ConversationStatus = "active" | "handover" | "closed";

export interface Vehicle {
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
  availability: Availability;
  images: string[];
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export type VehicleInput = Omit<Vehicle, "id" | "is_active" | "created_at" | "updated_at">;

export interface TestDrive {
  id: string;
  vehicle_id: string;
  vehicle: { id: string; display_name: string; availability: string; is_active: boolean };
  conversation_id: string | null;
  channel: string;
  customer_name: string;
  contact_number: string;
  preferred_date: string;
  preferred_time: string;
  status: TestDriveStatus;
  admin_notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface ConversationSummary {
  id: string;
  channel: "website" | "whatsapp";
  customer_ref: string | null;
  status: ConversationStatus;
  handover_reason: string | null;
  handover_requested_at: string | null;
  message_count: number;
  last_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail extends Omit<ConversationSummary, "message_count" | "last_message"> {
  messages: {
    id: string;
    role: "user" | "assistant";
    content: string;
    created_at: string;
    metadata: { tools?: { tool: string; ok: boolean }[]; provider?: string; whatsapp_delivery?: string };
    attachments?: MessageAttachment[];
  }[];
}

export interface KnowledgeDocument {
  id: string;
  title: string;
  filename: string;
  size_bytes: number;
  page_count: number | null;
  chunk_count: number;
  status: "uploaded" | "processing" | "ready" | "failed";
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface Overview {
  vehicles: Record<string, number>;
  test_drives: Record<string, number>;
  conversations: Record<string, number>;
  documents: Record<string, number>;
}

// ---------- endpoints ----------

const json = (body: unknown) => JSON.stringify(body);

export const adminApi = {
  overview: () => adminRequest<Overview>("/api/admin/overview"),

  listVehicles: (query = "") =>
    adminRequest<Vehicle[]>(`/api/admin/vehicles?${new URLSearchParams(query ? { query } : {})}`),
  createVehicle: (data: VehicleInput) => adminRequest<Vehicle>("/api/admin/vehicles", { method: "POST", body: json(data) }),
  updateVehicle: (id: string, data: Partial<VehicleInput> & { is_active?: boolean }) =>
    adminRequest<Vehicle>(`/api/admin/vehicles/${id}`, { method: "PATCH", body: json(data) }),
  uploadVehicleImage: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return adminRequest<{ url: string }>("/api/admin/vehicles/images", { method: "POST", body: form });
  },
  deactivateVehicle: (id: string) => adminRequest<Vehicle>(`/api/admin/vehicles/${id}/deactivate`, { method: "POST" }),

  listTestDrives: (status?: TestDriveStatus) =>
    adminRequest<TestDrive[]>(`/api/admin/test-drives?${new URLSearchParams(status ? { status } : {})}`),
  updateTestDrive: (id: string, data: { status?: TestDriveStatus; admin_notes?: string | null }) =>
    adminRequest<TestDrive>(`/api/admin/test-drives/${id}`, { method: "PATCH", body: json(data) }),

  listConversations: (filters: { channel?: string; status?: string }) => {
    const params = new URLSearchParams(Object.entries(filters).filter(([, v]) => v) as [string, string][]);
    return adminRequest<ConversationSummary[]>(`/api/admin/conversations?${params}`);
  },
  getConversation: (id: string) => adminRequest<ConversationDetail>(`/api/admin/conversations/${id}`),
  setConversationStatus: (id: string, status: ConversationStatus) =>
    adminRequest<ConversationSummary>(`/api/admin/conversations/${id}`, { method: "PATCH", body: json({ status }) }),

  listDocuments: () => adminRequest<KnowledgeDocument[]>("/api/admin/documents"),
  uploadDocument: (file: File, title: string) => {
    const form = new FormData();
    form.append("file", file);
    if (title.trim()) form.append("title", title.trim());
    return adminRequest<KnowledgeDocument>("/api/admin/documents", { method: "POST", body: form });
  },
  reprocessDocument: (id: string) =>
    adminRequest<KnowledgeDocument>(`/api/admin/documents/${id}/reprocess`, { method: "POST" }),
  deleteDocument: (id: string) => adminRequest<void>(`/api/admin/documents/${id}`, { method: "DELETE" }),
};

export function errorMessage(err: unknown): string {
  if (err instanceof ApiError) {
    const detail = err.details?.map((d) => `${d.field}: ${d.message}`).join("; ");
    return detail ? `${err.message} ${detail}` : err.message;
  }
  return "Something went wrong. Please try again.";
}

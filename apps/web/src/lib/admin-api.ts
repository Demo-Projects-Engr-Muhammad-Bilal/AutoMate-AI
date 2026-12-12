/** Admin API client: one function per endpoint. Session handling is in admin-session, shapes in admin-types. */
import { ApiError } from "@/lib/api";
import { adminRequest } from "@/lib/admin-session";
import type {
  TestDriveStatus,
  Vehicle,
  VehicleInput,
  TestDrive,
  ConversationSummary,
  AdminMessage,
  ConversationDetail,
  TeamMember,
  ConversationFilters,
  KnowledgeDocument,
  Overview,
} from "@/lib/admin-types";

export * from "@/lib/admin-session";
export type * from "@/lib/admin-types";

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

  listConversations: (filters: ConversationFilters) => {
    const params = new URLSearchParams(Object.entries(filters).filter(([, v]) => v) as [string, string][]);
    return adminRequest<ConversationSummary[]>(`/api/admin/conversations?${params}`);
  },
  getConversation: (id: string) => adminRequest<ConversationDetail>(`/api/admin/conversations/${id}`),
  team: () => adminRequest<TeamMember[]>("/api/admin/team"),
  claimConversation: (id: string, takeover = false) =>
    adminRequest<ConversationSummary>(`/api/admin/conversations/${id}/claim`, { method: "POST", body: json({ takeover }) }),
  releaseConversation: (id: string) =>
    adminRequest<ConversationSummary>(`/api/admin/conversations/${id}/release`, { method: "POST" }),
  assignConversation: (id: string, adminId: string) =>
    adminRequest<ConversationSummary>(`/api/admin/conversations/${id}/assign`, { method: "POST", body: json({ admin_id: adminId }) }),
  resolveConversation: (id: string, note?: string) =>
    adminRequest<ConversationSummary>(`/api/admin/conversations/${id}/resolve`, { method: "POST", body: json({ note: note || null }) }),
  resumeAi: (id: string) =>
    adminRequest<ConversationSummary>(`/api/admin/conversations/${id}/resume-ai`, { method: "POST" }),
  /** `clientMessageId` makes a send idempotent: repeating it never delivers the message twice. */
  sendReply: (id: string, message: string, clientMessageId: string) =>
    adminRequest<AdminMessage>(`/api/admin/conversations/${id}/messages`, {
      method: "POST",
      body: json({ message, client_message_id: clientMessageId }),
    }),
  retryReply: (id: string, messageId: string) =>
    adminRequest<AdminMessage>(`/api/admin/conversations/${id}/messages/${messageId}/retry`, { method: "POST" }),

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

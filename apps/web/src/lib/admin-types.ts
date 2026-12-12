/** Shapes of the admin API, matching the backend schemas. */
import type { ConversationStatus, MessageAttachment, PublicVehicle } from "@/lib/api";

export type { ConversationStatus };
export type Availability = PublicVehicle["availability"];
export type AdminRole = "agent" | "admin" | "owner";

export type TestDriveStatus = "new" | "contacted" | "confirmed" | "completed" | "cancelled";

/** A listing as staff see it: the public fields plus publishing state. */
export interface Vehicle extends PublicVehicle {
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export type VehicleInput = Omit<Vehicle, "id" | "is_active" | "created_at" | "updated_at">;

export interface TestDrive {
  id: string;
  reference: string;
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
  assigned_to: string | null;
  assigned_email: string | null;
  assigned_at: string | null;
  message_count: number;
  last_message: string | null;
  last_message_role: "user" | "assistant" | null;
  /** Waiting for a person and the customer wrote last. */
  awaiting_reply: boolean;
  created_at: string;
  updated_at: string;
}

export interface AdminMessage {
  id: string;
  role: "user" | "assistant";
  sender: "customer" | "ai" | "human";
  content: string;
  created_at: string;
  metadata: {
    tools?: { tool: string; ok: boolean }[];
    provider?: string;
    sender?: "human";
    admin_email?: string;
    /** website: delivered; whatsapp: sent or failed when an admin message was handed to Meta. */
    delivery?: string;
    delivery_error?: string;
    whatsapp_delivery?: string;
    whatsapp_error?: string;
  };
  attachments?: MessageAttachment[];
}

export interface ConversationEvent {
  id: string;
  type: string;
  actor_email: string | null;
  detail: string | null;
  created_at: string;
}

export interface ConversationDetail extends Omit<ConversationSummary, "message_count" | "last_message"> {
  resolved_at: string | null;
  messages: AdminMessage[];
  events: ConversationEvent[];
}

export interface TeamMember {
  user_id: string;
  email: string;
  role: AdminRole;
}

export interface ConversationFilters {
  channel?: string;
  status?: string;
  assigned?: "me" | "unassigned";
  q?: string;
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

export interface DailyConversations {
  date: string;
  website: number;
  whatsapp: number;
}

export interface Overview {
  daily?: DailyConversations[];
  vehicles: Record<string, number>;
  test_drives: Record<string, number>;
  conversations: Record<string, number>;
  documents: Record<string, number>;
}

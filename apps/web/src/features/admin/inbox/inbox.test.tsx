import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const router = { replace: vi.fn() }; // stable identity, like the real router
vi.mock("next/navigation", () => ({ useRouter: () => router }));

import { AuthProvider } from "@/features/admin/auth-context";
import { ConversationList } from "@/features/admin/inbox/conversation-list";
import { ThreadPanel } from "@/features/admin/inbox/thread-panel";
import type { ConversationDetail, ConversationSummary } from "@/lib/admin-api";

const ME = "me@showroom.test";

function summary(over: Partial<ConversationSummary> = {}): ConversationSummary {
  return {
    id: "c1", channel: "whatsapp", customer_ref: "923001234567", status: "handover", handover_reason: "Wants a person",
    handover_requested_at: null, assigned_to: null, assigned_email: null, assigned_at: null, message_count: 2,
    last_message: "Hello?", last_message_role: "user", awaiting_reply: true,
    created_at: new Date().toISOString(), updated_at: new Date().toISOString(), ...over,
  };
}

function detail(over: Partial<ConversationDetail> = {}): ConversationDetail {
  const { message_count, last_message, ...base } = summary();
  void message_count; void last_message;
  return {
    ...base, resolved_at: null, events: [],
    messages: [{ id: "m1", role: "user", sender: "customer", content: "Hello?", created_at: new Date().toISOString(), metadata: {} }],
    ...over,
  };
}

function json(status: number, body: unknown) {
  return Promise.resolve(new Response(status === 204 ? null : JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
}

/** Routes the admin API calls the thread makes; `state.conv` is what the "server" currently holds. */
function stubServer(state: { conv: ConversationDetail }, calls: { url: string; init?: RequestInit }[]) {
  vi.stubGlobal("fetch", (url: string, init?: RequestInit) => {
    calls.push({ url, init });
    if (url.endsWith("/api/admin/team")) return json(200, [{ user_id: "u1", email: ME, role: "agent" }, { user_id: "u2", email: "other@showroom.test", role: "admin" }]);
    if (url.includes("/claim")) { state.conv = { ...state.conv, status: "human", assigned_email: ME, assigned_to: "u1" }; return json(200, state.conv); }
    if (url.endsWith("/messages") && init?.method === "POST") {
      const body = JSON.parse(String(init.body));
      state.conv = { ...state.conv, messages: [...state.conv.messages, { id: "m2", role: "assistant", sender: "human", content: body.message, created_at: new Date().toISOString(), metadata: { sender: "human", admin_email: ME, delivery: "sent", whatsapp_delivery: "accepted" } }] };
      return json(201, state.conv.messages.at(-1));
    }
    if (url.includes("/api/admin/conversations/")) return json(200, state.conv);
    return json(404, { error: { code: "not_found", message: "no" } });
  });
}

beforeEach(() => {
  sessionStorage.setItem("automate-ai.admin-session", JSON.stringify({ access_token: "t", refresh_token: "r", expires_at: null, email: ME, role: "agent" }));
});
afterEach(() => {
  vi.unstubAllGlobals();
  sessionStorage.clear();
});

function renderThread() {
  return render(<AuthProvider><ThreadPanel id="c1" onBack={() => undefined} onChanged={() => undefined} /></AuthProvider>);
}

describe("ThreadPanel", () => {
  it("claims a waiting conversation, then sends a reply with an idempotency id", async () => {
    const calls: { url: string; init?: RequestInit }[] = [];
    stubServer({ conv: detail() }, calls);
    const user = userEvent.setup();
    renderThread();

    await user.click(await screen.findByRole("button", { name: /^Claim/ }));
    expect((await screen.findAllByText(/AI is paused/i)).length).toBeGreaterThan(0);
    await user.type(screen.getByLabelText("Reply to customer"), "Hi, this is the showroom.");
    await user.click(screen.getByRole("button", { name: "Send reply" }));

    expect(await screen.findByText("Hi, this is the showroom.")).toBeInTheDocument();
    const send = calls.find((c) => c.url.endsWith("/messages") && c.init?.method === "POST");
    expect(JSON.parse(String(send?.init?.body)).client_message_id).toMatch(/^[0-9a-f-]{36}$/);
    expect(screen.getByLabelText("Reply to customer")).toHaveValue("");
  });

  it("explains why the composer is locked when another admin holds the conversation", async () => {
    stubServer({ conv: detail({ status: "human", assigned_email: "other@showroom.test", assigned_to: "u2" }) }, []);
    renderThread();
    const box = await screen.findByLabelText("Reply to customer");
    expect(box).toBeDisabled();
    expect(box).toHaveAttribute("placeholder", expect.stringContaining("other@showroom.test"));
    expect(screen.queryByRole("button", { name: /^Claim/ })).toBeNull();
  });

  it("keeps the same id when a failed send is repeated, so the customer never gets it twice", async () => {
    const ids: string[] = [];
    let attempt = 0;
    vi.stubGlobal("fetch", (url: string, init?: RequestInit) => {
      if (url.endsWith("/api/admin/team")) return json(200, []);
      if (url.endsWith("/messages") && init?.method === "POST") {
        ids.push(JSON.parse(String(init.body)).client_message_id);
        return ++attempt === 1 ? Promise.reject(new TypeError("network")) : json(201, { id: "m9" });
      }
      return json(200, detail({ status: "human", assigned_email: ME, assigned_to: "u1" }));
    });
    const user = userEvent.setup();
    renderThread();
    await user.type(await screen.findByLabelText("Reply to customer"), "Please hold");
    await user.click(screen.getByRole("button", { name: "Send reply" }));
    await screen.findByRole("alert");
    await user.click(screen.getByRole("button", { name: "Send reply" }));
    await waitFor(() => expect(ids).toHaveLength(2));
    expect(ids[0]).toBe(ids[1]);
  });

  it("shows a failed delivery with its reason and a way to send again", async () => {
    const failed = detail({
      status: "human", assigned_email: ME, assigned_to: "u1",
      messages: [{ id: "m5", role: "assistant", sender: "human", content: "Booked for Friday", created_at: new Date().toISOString(),
        metadata: { sender: "human", admin_email: ME, delivery: "failed", whatsapp_delivery: "failed", whatsapp_error: "Re-engagement message (code 131047)" } }],
    });
    stubServer({ conv: failed }, []);
    renderThread();
    expect(await screen.findByText(/Not delivered: Re-engagement message \(code 131047\)/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Send again/ })).toBeInTheDocument();
  });
});

describe("ConversationList", () => {
  const base = { loading: false, selectedId: null, onSelect: () => undefined, view: "queue" as const, onView: () => undefined, channel: "", onChannel: () => undefined, query: "", onQuery: () => undefined };

  it("shows both channels, who is waiting, and who holds each conversation", () => {
    render(<ConversationList {...base} items={[summary(), summary({ id: "c2", channel: "website", customer_ref: "abcdef123456", status: "human", assigned_email: "agent@showroom.test", awaiting_reply: false })]} />);
    expect(screen.getByText("+923001234567")).toBeInTheDocument();
    expect(screen.getByText("Visitor 3456")).toBeInTheDocument();
    expect(screen.getByLabelText("Customer is waiting for a reply")).toBeInTheDocument();
    expect(screen.getByText("agent")).toBeInTheDocument(); // assignee shown as the local part of the email
    expect(screen.getByLabelText("WhatsApp")).toBeInTheDocument();
    expect(screen.getByLabelText("Website")).toBeInTheDocument();
  });

  it("has a helpful empty state and a loading state", () => {
    const { rerender } = render(<ConversationList {...base} items={[]} />);
    expect(screen.getByText("Nobody is waiting")).toBeInTheDocument();
    rerender(<ConversationList {...base} items={null} loading />);
    expect(screen.getByRole("status", { name: "Loading" })).toBeInTheDocument();
  });
});

import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi, type Mock } from "vitest";

import { ChatWindow } from "./chat-window";

function jsonResponse(status: number, body: unknown) {
  return Promise.resolve(new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
}

function reply(content: string, conversationId = "11111111-1111-1111-1111-111111111111") {
  return {
    conversation_id: conversationId,
    reply: { id: crypto.randomUUID(), role: "assistant", content, created_at: new Date().toISOString() },
  };
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

/** Stubs fetch: /health warm-up pings succeed; every other call goes to `api` (a vi.fn). */
type FetchHandler = (url: string, init?: RequestInit) => unknown;

function stubFetch(api: Mock<FetchHandler>) {
  const health = vi.fn<FetchHandler>().mockImplementation(() => jsonResponse(200, { status: "ok" }));
  vi.stubGlobal("fetch", (url: string, init?: RequestInit) =>
    url.endsWith("/health") ? health(url, init) : api(url, init),
  );
  return { api, health };
}

describe("ChatWindow", () => {
  it("sends a message and shows the assistant reply", async () => {
    const fetchMock = vi.fn().mockImplementation(() => jsonResponse(200, reply("Hello! How can I help?")));
    stubFetch(fetchMock);
    const user = userEvent.setup();
    render(<ChatWindow />);

    await user.type(screen.getByLabelText("Message"), "Hi there");
    await user.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByText("Hello! How can I help?")).toBeInTheDocument();
    expect(screen.getByText("Hi there")).toBeInTheDocument();

    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toMatch(/\/api\/chat$/);
    const body = JSON.parse(init.body);
    expect(body.message).toBe("Hi there");
    expect(body.session_id).toMatch(/^[a-f0-9]{32}$/);
    expect(body.conversation_id).toBeNull();
    expect(localStorage.getItem("automate-ai.conversation-id")).toBe("11111111-1111-1111-1111-111111111111");
  });

  it("reuses the conversation id for follow-up messages", async () => {
    const fetchMock = vi.fn().mockImplementation(() => jsonResponse(200, reply("ok")));
    stubFetch(fetchMock);
    const user = userEvent.setup();
    render(<ChatWindow />);

    await user.type(screen.getByLabelText("Message"), "first{Enter}");
    await screen.findByText("ok");
    await user.type(screen.getByLabelText("Message"), "second{Enter}");
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));

    expect(JSON.parse(fetchMock.mock.calls[1][1].body).conversation_id).toBe("11111111-1111-1111-1111-111111111111");
  });

  it("shows a friendly error with retry when the network fails", async () => {
    const fetchMock = vi
      .fn()
      .mockImplementationOnce(() => Promise.reject(new TypeError("Failed to fetch")))
      .mockImplementationOnce(() => jsonResponse(200, reply("Back online")));
    stubFetch(fetchMock);
    const user = userEvent.setup();
    render(<ChatWindow />);

    await user.click(screen.getByRole("button", { name: "What can you help me with?" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("couldn't reach the showroom assistant");

    await user.click(screen.getByRole("button", { name: /retry/i }));
    expect(await screen.findByText("Back online")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    // The user's message is shown once, not duplicated by the retry.
    expect(screen.getAllByText("What can you help me with?")).toHaveLength(1);
  });

  it("shows the backend's error message and keeps the conversation id", async () => {
    const fetchMock = vi.fn().mockImplementation(() =>
      jsonResponse(429, {
        error: {
          code: "ai_rate_limited",
          message: "The assistant is receiving too many requests.",
          conversation_id: "22222222-2222-2222-2222-222222222222",
        },
      }),
    );
    stubFetch(fetchMock);
    const user = userEvent.setup();
    render(<ChatWindow />);

    await user.type(screen.getByLabelText("Message"), "hello{Enter}");
    expect(await screen.findByRole("alert")).toHaveTextContent("too many requests");
    expect(localStorage.getItem("automate-ai.conversation-id")).toBe("22222222-2222-2222-2222-222222222222");
  });

  it("restores a stored conversation on load", async () => {
    localStorage.setItem("automate-ai.session-id", "a".repeat(32));
    localStorage.setItem("automate-ai.conversation-id", "33333333-3333-3333-3333-333333333333");
    const fetchMock = vi.fn().mockImplementation(() =>
      jsonResponse(200, {
        id: "33333333-3333-3333-3333-333333333333",
        channel: "website",
        created_at: new Date().toISOString(),
        messages: [
          { id: "1", role: "user", content: "Earlier question", created_at: new Date().toISOString() },
          { id: "2", role: "assistant", content: "Earlier answer", created_at: new Date().toISOString() },
        ],
      }),
    );
    stubFetch(fetchMock);
    render(<ChatWindow />);

    expect(await screen.findByText("Earlier answer")).toBeInTheDocument();
    expect(fetchMock.mock.calls[0][0]).toContain("session_id=" + "a".repeat(32));
  });

  it("keeps the stored conversation when history cannot be loaded because of an outage", async () => {
    localStorage.setItem("automate-ai.conversation-id", "44444444-4444-4444-4444-444444444444");
    const fetchMock = vi.fn().mockImplementation(() => Promise.reject(new TypeError("Failed to fetch")));
    stubFetch(fetchMock);
    render(<ChatWindow />);

    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    expect(localStorage.getItem("automate-ai.conversation-id")).toBe("44444444-4444-4444-4444-444444444444");
  });

  it("forgets a stored conversation the backend no longer knows", async () => {
    localStorage.setItem("automate-ai.conversation-id", "55555555-5555-5555-5555-555555555555");
    stubFetch(
      vi.fn().mockImplementation(() => jsonResponse(404, { error: { code: "not_found", message: "Conversation not found." } }))
    );
    render(<ChatWindow />);

    await waitFor(() => expect(localStorage.getItem("automate-ai.conversation-id")).toBeNull());
  });

  it("wakes the backend on load when there is no conversation to restore", async () => {
    const { health, api } = stubFetch(vi.fn());
    render(<ChatWindow />);
    await waitFor(() => expect(health).toHaveBeenCalledTimes(1));
    expect(api).not.toHaveBeenCalled();
  });

  it("does not ping /health when restoring a conversation (the restore call wakes it)", async () => {
    localStorage.setItem("automate-ai.conversation-id", "66666666-6666-6666-6666-666666666666");
    const { health, api } = stubFetch(
      vi.fn().mockImplementation(() => jsonResponse(200, { id: "x", channel: "website", created_at: "", messages: [] })),
    );
    render(<ChatWindow />);
    await waitFor(() => expect(api).toHaveBeenCalledTimes(1));
    expect(health).not.toHaveBeenCalled();
  });

  it("explains a slow reply while the backend starts up", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let resolve!: (r: Response) => void;
    stubFetch(vi.fn().mockImplementation(() => new Promise<Response>((r) => (resolve = r))));
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    render(<ChatWindow />);

    await user.type(screen.getByLabelText("Message"), "hello{Enter}");
    expect(screen.queryByText(/starting up/)).not.toBeInTheDocument();
    await act(async () => {
      vi.advanceTimersByTime(8_100);
    });
    expect(screen.getByText(/starting up/)).toBeInTheDocument();

    await act(async () => {
      resolve(await jsonResponse(200, reply("Here now")));
    });
    expect(await screen.findByText("Here now")).toBeInTheDocument();
    expect(screen.queryByText(/starting up/)).not.toBeInTheDocument();
  });

  it("does not send blank messages", async () => {
    const fetchMock = vi.fn();
    stubFetch(fetchMock);
    const user = userEvent.setup();
    render(<ChatWindow />);

    await user.type(screen.getByLabelText("Message"), "   {Enter}");
    expect(screen.getByRole("button", { name: "Send message" })).toBeDisabled();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("renders assistant Markdown and a photo gallery from structured attachments", async () => {
    const cdn = "https://res.cloudinary.com/demo/image/upload/v1/automate-ai/vehicles/";
    const body = reply("Here are the photos of the **2018 Suzuki Alto**:");
    (body.reply as Record<string, unknown>).attachments = [
      { type: "vehicle_gallery", title: "2018 Suzuki Alto", images: [{ url: cdn + "a1.webp", alt: "2018 Suzuki Alto - Photo 1" }] },
    ];
    stubFetch(vi.fn().mockImplementation(() => jsonResponse(200, body)));
    const user = userEvent.setup();
    render(<ChatWindow />);
    await user.type(screen.getByLabelText("Message"), "Show me photos of the Alto");
    await user.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByRole("img", { name: "2018 Suzuki Alto - Photo 1" })).toHaveAttribute("src", cdn + "a1.webp");
    expect(screen.getByText("2018 Suzuki Alto", { selector: "strong" })).toBeInTheDocument();
    expect(screen.queryByText(/\*\*/)).toBeNull();
  });

  it("stays silent during a handover and shows the team's reply when it arrives", async () => {
    const convId = "11111111-1111-1111-1111-111111111111";
    let polled = false;
    const api = vi.fn().mockImplementation((url: string) => {
      if (url.includes("/api/chat")) return jsonResponse(200, { conversation_id: convId, reply: null, status: "handover" });
      polled = true;
      return jsonResponse(200, {
        id: convId, channel: "website", status: "human", created_at: new Date().toISOString(),
        messages: [
          { id: "m1", role: "user", sender: "customer", content: "Can I talk to someone?", created_at: new Date().toISOString() },
          { id: "m2", role: "assistant", sender: "human", content: "Hi, this is the showroom team.", created_at: new Date().toISOString() },
        ],
      });
    });
    stubFetch(api);
    const user = userEvent.setup();
    render(<ChatWindow />);
    await user.type(screen.getByLabelText("Message"), "Can I talk to someone?");
    await user.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByText(/passed to the showroom team/i)).toBeInTheDocument();
    expect(document.querySelectorAll('[data-role="assistant"]')).toHaveLength(0); // the AI said nothing
    await waitFor(() => expect(polled).toBe(true), { timeout: 8000 });
    expect(await screen.findByText("Hi, this is the showroom team.")).toBeInTheDocument();
    expect(screen.getAllByText("Showroom team").length).toBeGreaterThan(0);
    expect(screen.getByText(/chatting with the showroom team/i)).toBeInTheDocument();
  }, 15000);

  it("deletes the chat after confirming and starts over as a new visitor", async () => {
    localStorage.clear();
    let session = "";
    const api = vi.fn<FetchHandler>().mockImplementation((url, init) => {
      if (init?.method === "DELETE") return Promise.resolve(new Response(null, { status: 204 }));
      session = JSON.parse(String(init?.body)).session_id;
      return jsonResponse(200, reply("Hello!"));
    });
    stubFetch(api);
    const user = userEvent.setup();
    render(<ChatWindow />);
    await user.type(screen.getByLabelText("Message"), "Hi");
    await user.click(screen.getByRole("button", { name: "Send message" }));
    await screen.findByText("Hello!");
    const before = session;

    await user.click(screen.getByRole("button", { name: "Delete chat" }));
    expect(api).toHaveBeenCalledTimes(1); // nothing is deleted before confirming
    await user.click(screen.getByRole("button", { name: "Delete chat" }));

    await waitFor(() => expect(screen.queryByText("Hello!")).not.toBeInTheDocument());
    expect(api.mock.calls[1][0]).toContain(`/api/chat?session_id=${before}`);
    expect(localStorage.getItem("automate-ai.conversation-id")).toBeNull();
    expect(localStorage.getItem("automate-ai.session-id")).not.toBe(before);
  });
});

import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

import { LoginForm } from "./login-form";

afterEach(() => {
  vi.unstubAllGlobals();
  replace.mockReset();
});

function json(status: number, body: unknown) {
  return Promise.resolve(new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
}

describe("LoginForm", () => {
  it("shows the backend's error and clears the password", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => json(401, { error: { code: "unauthenticated", message: "Invalid email or password." } })));
    const user = userEvent.setup();
    render(<LoginForm />);
    await user.type(screen.getByLabelText("Email"), "a@b.co");
    await user.type(screen.getByLabelText("Password"), "nope");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid email or password.");
    expect(screen.getByLabelText("Password")).toHaveValue("");
    expect(replace).not.toHaveBeenCalled();
  });

  it("goes to the dashboard after signing in", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => json(200, { access_token: "a", refresh_token: "r", expires_at: 1, email: "a@b.co" })));
    const user = userEvent.setup();
    render(<LoginForm />);
    await user.type(screen.getByLabelText("Email"), "a@b.co");
    await user.type(screen.getByLabelText("Password"), "pw");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    await vi.waitFor(() => expect(replace).toHaveBeenCalledWith("/admin"));
    // the button keeps saying what is happening until the dashboard takes over
    expect(screen.getByRole("button", { name: "Signing in…" })).toBeDisabled();
  });
});

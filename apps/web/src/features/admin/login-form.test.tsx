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

  it("shows and hides the typed password without submitting", async () => {
    const fetch = vi.fn();
    vi.stubGlobal("fetch", fetch);
    const user = userEvent.setup();
    render(<LoginForm />);
    const input = screen.getByLabelText("Password");
    await user.type(input, "secret");
    expect(input).toHaveAttribute("type", "password");
    await user.click(screen.getByRole("button", { name: "Show password" }));
    expect(input).toHaveAttribute("type", "text");
    expect(input).toHaveValue("secret");
    await user.click(screen.getByRole("button", { name: "Hide password" }));
    expect(input).toHaveAttribute("type", "password");
    expect(fetch).not.toHaveBeenCalled();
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

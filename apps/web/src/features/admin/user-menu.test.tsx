import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeAll, describe, expect, it, vi } from "vitest";

import { SidebarProvider } from "@/components/ui/sidebar";
import { UserMenu } from "./admin-shell";

const signOut = vi.fn(async () => {});
const replace = vi.fn();

vi.mock("next/navigation", () => ({ usePathname: () => "/admin", useRouter: () => ({ replace }) }));
vi.mock("./auth-context", () => ({ useAuth: () => ({ email: "staff@example.com", role: "owner", signOut }) }));

beforeAll(() => {
  window.matchMedia ??= ((query: string) => ({
    matches: false, media: query, addEventListener() {}, removeEventListener() {},
  })) as unknown as typeof window.matchMedia;
});

describe("admin account menu", () => {
  it("opens without crashing and signs out", async () => {
    render(<SidebarProvider><UserMenu /></SidebarProvider>);
    fireEvent.click(screen.getByRole("button", { name: "Account menu" }));
    expect(await screen.findByText("Role: owner")).toBeDefined();
    fireEvent.click(screen.getByRole("menuitem", { name: /sign out/i }));
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/admin/login"));
    expect(signOut).toHaveBeenCalled();
  });
});

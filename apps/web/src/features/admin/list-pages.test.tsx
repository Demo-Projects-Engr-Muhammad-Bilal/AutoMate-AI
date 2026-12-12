import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const router = { replace: vi.fn() }; // stable identity, like the real router
vi.mock("next/navigation", () => ({ useRouter: () => router }));

import DocumentsPage from "@/app/admin/documents/page";
import TestDrivesPage from "@/app/admin/test-drives/page";
import VehiclesPage from "@/app/admin/vehicles/page";
import { AuthProvider } from "@/features/admin/auth-context";

const now = new Date().toISOString();
const car = (id: string, make: string, availability: string) => ({
  id, make, model: "X", variant: null, model_year: 2020, price: "100", currency: "PKR", transmission: "automatic",
  fuel_type: "petrol", body_type: null, mileage_km: 1000, condition: "used", color: null, description: null,
  specifications: {}, availability, images: [], is_active: true, created_at: now, updated_at: now,
});
const request = (id: string, name: string, status: string) => ({
  id, reference: `TD-${id}`, vehicle_id: "v1", vehicle: { id: "v1", display_name: "2020 Kia X", availability: "available", is_active: true },
  conversation_id: null, channel: "website", customer_name: name, contact_number: "03000000000",
  preferred_date: "2030-01-01", preferred_time: "10:00:00", status, admin_notes: null, created_at: now, updated_at: now,
});
const doc = (id: string, title: string) => ({
  id, title, filename: `${id}.pdf`, size_bytes: 100, page_count: 1, chunk_count: 1, status: "ready", error_message: null,
  created_at: now, updated_at: now,
});

beforeEach(() => {
  sessionStorage.setItem("automate-ai.admin-session", JSON.stringify({ access_token: "t", refresh_token: "r", expires_at: null, email: "a@b.test", role: "admin" }));
  vi.stubGlobal("fetch", (url: string) => {
    const body = url.includes("/vehicles") ? [car("v1", "Kia", "available"), car("v2", "Honda", "sold")]
      : url.includes("/test-drives") ? [request("1", "Sara", "new"), request("2", "Bilal", "cancelled")]
      : [doc("d1", "Warranty"), doc("d2", "Brochure")];
    return Promise.resolve(new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } }));
  });
});
afterEach(() => {
  vi.unstubAllGlobals();
  sessionStorage.clear();
});

describe("admin list pages", () => {
  it("filters vehicles by status tab and search", async () => {
    const user = userEvent.setup();
    render(<AuthProvider><VehiclesPage /></AuthProvider>);
    expect(await screen.findByText("2020 Kia X")).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: /Sold/ }));
    expect(screen.queryByText("2020 Kia X")).not.toBeInTheDocument();
    expect(screen.getByText("2020 Honda X")).toBeInTheDocument();
    await user.type(screen.getByLabelText("Search vehicles"), "zzz");
    expect(screen.getByText("No vehicles match")).toBeInTheDocument();
  });

  it("filters test drives by status tab and shows the reference", async () => {
    const user = userEvent.setup();
    render(<AuthProvider><TestDrivesPage /></AuthProvider>);
    expect(await screen.findByText(/ref TD-1/)).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: /Cancelled/ }));
    expect(screen.queryByText("Sara")).not.toBeInTheDocument();
    expect(screen.getByText("Bilal")).toBeInTheDocument();
  });

  it("searches documents", async () => {
    const user = userEvent.setup();
    render(<AuthProvider><DocumentsPage /></AuthProvider>);
    expect(await screen.findByText("Warranty")).toBeInTheDocument();
    await user.type(screen.getByLabelText("Search documents"), "broch");
    expect(screen.queryByText("Warranty")).not.toBeInTheDocument();
    expect(screen.getByText("Brochure")).toBeInTheDocument();
  });
});

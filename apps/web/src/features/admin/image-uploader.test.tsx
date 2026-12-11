import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { storeAdminSession } from "@/lib/admin-api";

import { ImageUploader } from "./image-uploader";

vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: vi.fn() }) }));

const CDN = "https://res.cloudinary.com/demo/image/upload/v1/a.png";

afterEach(() => {
  vi.unstubAllGlobals();
  sessionStorage.clear();
});

function json(status: number, body: unknown) {
  return Promise.resolve(new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
}

describe("ImageUploader", () => {
  it("uploads picked files and adds the returned URLs", async () => {
    storeAdminSession({ access_token: "a", refresh_token: "r", expires_at: 1, email: "x@y.z" });
    const fetchMock = vi.fn().mockImplementation(() => json(201, { url: CDN }));
    vi.stubGlobal("fetch", fetchMock);
    const onChange = vi.fn();
    render(<ImageUploader images={[]} onChange={onChange} />);
    await userEvent.setup().upload(screen.getByLabelText("Upload vehicle images"), new File(["x"], "car.png", { type: "image/png" }));
    await vi.waitFor(() => expect(onChange).toHaveBeenCalledWith([CDN]));
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/api\/admin\/vehicles\/images$/);
  });

  it("rejects unsupported files before uploading", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    render(<ImageUploader images={[]} onChange={vi.fn()} />);
    await userEvent.setup({ applyAccept: false }).upload(
      screen.getByLabelText("Upload vehicle images"),
      new File(["x"], "doc.pdf", { type: "application/pdf" }),
    );
    expect(await screen.findByRole("alert")).toHaveTextContent("only JPEG, PNG or WebP");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("removes an image", async () => {
    const onChange = vi.fn();
    render(<ImageUploader images={[CDN]} onChange={onChange} />);
    await userEvent.setup().click(screen.getByRole("button", { name: "Remove image 1" }));
    expect(onChange).toHaveBeenCalledWith([]);
  });
});

import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { MessageMarkdown } from "./message-markdown";
import { MessageAttachments, isSafeImageUrl } from "./vehicle-gallery";

const CDN = "https://res.cloudinary.com/demo/image/upload/v1/automate-ai/vehicles/";

describe("MessageMarkdown", () => {
  it("renders bold, italic, lists and links instead of raw syntax", () => {
    const { container } = render(
      <MessageMarkdown
        content={"**Finding a car:** search stock\n\n* **Monday to Thursday:** 10:00 – 19:00\n* *Friday:* closed\n\n1. one\n2. two\n\nSee [the guide](https://example.com/guide)."}
      />,
    );
    expect(container.textContent).not.toContain("**");
    expect(screen.getByText("Finding a car:").tagName).toBe("STRONG");
    expect(screen.getByText("Friday:").tagName).toBe("EM");
    expect(container.querySelectorAll("ul li")).toHaveLength(2);
    expect(container.querySelectorAll("ol li")).toHaveLength(2);
    const link = screen.getByRole("link", { name: "the guide" });
    expect(link).toHaveAttribute("href", "https://example.com/guide");
    expect(link).toHaveAttribute("rel", expect.stringContaining("noopener"));
  });

  it("never renders raw HTML, scripts, javascript: links or inline images", () => {
    const { container } = render(
      <MessageMarkdown content={'<img src=x onerror="alert(1)"><script>alert(1)</script> [click](javascript:alert(1)) ![p](https://res.cloudinary.com/x.jpg)'} />,
    );
    expect(container.querySelector("script")).toBeNull();
    expect(container.querySelector("img")).toBeNull();
    const link = screen.getByText("click").closest("a");
    expect(link?.getAttribute("href") ?? "").not.toContain("javascript");
  });
});

describe("Vehicle gallery", () => {
  const gallery = {
    type: "vehicle_gallery" as const,
    title: "2019 Toyota Corolla",
    images: [
      { url: CDN + "c1.webp", alt: "2019 Toyota Corolla - Photo 1" },
      { url: CDN + "c2.webp", alt: "2019 Toyota Corolla - Photo 2" },
      { url: "http://res.cloudinary.com/insecure.jpg", alt: "insecure" },
      { url: "https://evil.example/x.jpg", alt: "evil" },
    ],
  };

  it("shows the photos as images with alt text and no visible URLs", () => {
    const { container } = render(<MessageAttachments attachments={[gallery]} />);
    const imgs = screen.getAllByRole("img");
    expect(imgs.map((i) => i.getAttribute("alt"))).toEqual(["2019 Toyota Corolla - Photo 1", "2019 Toyota Corolla - Photo 2"]);
    expect(container.textContent).not.toContain("res.cloudinary.com");
  });

  it("opens a larger view and closes it with Escape", async () => {
    const user = userEvent.setup();
    render(<MessageAttachments attachments={[gallery]} />);
    await user.click(screen.getByRole("button", { name: "Open 2019 Toyota Corolla - Photo 2" }));
    const dialog = screen.getByRole("dialog", { name: "2019 Toyota Corolla - Photo 2" });
    expect(within(dialog).getByRole("img")).toHaveAttribute("src", CDN + "c2.webp");
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("accepts only HTTPS Cloudinary URLs", () => {
    expect(isSafeImageUrl(CDN + "a.jpg")).toBe(true);
    expect(isSafeImageUrl("javascript:alert(1)")).toBe(false);
    expect(isSafeImageUrl("https://res.cloudinary.com.evil.io/a.jpg")).toBe(false);
  });

  it("shows a placeholder when a photo fails to load", () => {
    render(<MessageAttachments attachments={[gallery]} />);
    fireEvent.error(screen.getByRole("img", { name: "2019 Toyota Corolla - Photo 1" }));
    expect(screen.getByRole("img", { name: "2019 Toyota Corolla - Photo 1 (could not load)" })).toBeInTheDocument();
    expect(screen.getByText("Photo unavailable")).toBeInTheDocument();
  });
});

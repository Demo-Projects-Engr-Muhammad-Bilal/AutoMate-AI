"use client";

import { useEffect, useState } from "react";
import { ImageOff, X } from "lucide-react";

import { cn } from "@/lib/utils";

import type { GalleryImage, MessageAttachment } from "@/lib/api";

/** Only HTTPS images from our Cloudinary account's CDN host are ever rendered. */
export function isSafeImageUrl(url: unknown): url is string {
  if (typeof url !== "string") return false;
  try {
    const parsed = new URL(url);
    return parsed.protocol === "https:" && parsed.hostname === "res.cloudinary.com" && !parsed.username;
  } catch {
    return false;
  }
}

function Thumbnail({ image }: { image: GalleryImage }) {
  const [state, setState] = useState<"loading" | "loaded" | "error">("loading");
  if (state === "error") {
    return (
      <span role="img" aria-label={`${image.alt} (could not load)`} className="flex aspect-[4/3] w-full flex-col items-center justify-center gap-1 text-xs text-muted-foreground">
        <ImageOff className="size-5" aria-hidden />
        Photo unavailable
      </span>
    );
  }
  return (
    // eslint-disable-next-line @next/next/no-img-element -- remote CDN images, already sized by Cloudinary
    <img
      src={image.url}
      alt={image.alt}
      loading="lazy"
      onLoad={() => setState("loaded")}
      onError={() => setState("error")}
      className={cn("aspect-[4/3] w-full object-cover transition-opacity", state === "loading" ? "animate-pulse opacity-0" : "opacity-100")}
    />
  );
}

export function VehicleGallery({ attachment }: { attachment: MessageAttachment }) {
  const images = attachment.images.filter((im) => isSafeImageUrl(im.url));
  const [open, setOpen] = useState<number | null>(null);

  useEffect(() => {
    if (open === null) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(null);
      if (e.key === "ArrowRight") setOpen((i) => (i === null ? i : (i + 1) % images.length));
      if (e.key === "ArrowLeft") setOpen((i) => (i === null ? i : (i - 1 + images.length) % images.length));
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, images.length]);

  if (images.length === 0) return null;
  const current = open === null ? null : images[open];

  return (
    <figure className="mt-2 w-72 max-w-full sm:w-96" aria-label={`Photos of ${attachment.title}`}>
      <figcaption className="mb-1.5 text-xs font-medium text-muted-foreground">{attachment.title}</figcaption>
      <ul className="grid grid-cols-2 gap-1.5 sm:grid-cols-3">
        {images.map((im, i) => (
          <li key={im.url} className={images.length === 1 ? "col-span-2 sm:col-span-3" : undefined}>
            <button
              type="button"
              onClick={() => setOpen(i)}
              className="block w-full overflow-hidden rounded-xl bg-muted ring-1 ring-border transition hover:ring-primary/50 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
              aria-label={`Open ${im.alt}`}
            >
              <Thumbnail image={im} />
            </button>
          </li>
        ))}
      </ul>

      {current && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={current.alt}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4"
          onClick={() => setOpen(null)}
        >
          <button
            type="button"
            onClick={() => setOpen(null)}
            aria-label="Close photo"
            className="absolute top-3 right-3 grid size-10 place-items-center rounded-full bg-white/10 text-white hover:bg-white/20"
          >
            <X className="size-5" aria-hidden />
          </button>
          <div className="flex max-h-full max-w-4xl flex-col items-center gap-2" onClick={(e) => e.stopPropagation()}>
            {/* eslint-disable-next-line @next/next/no-img-element -- see above */}
            <img src={current.url} alt={current.alt} className="max-h-[80dvh] w-auto max-w-full rounded-lg object-contain" />
            <p className="text-sm text-white/80">
              {current.alt} ({(open ?? 0) + 1} of {images.length})
            </p>
          </div>
        </div>
      )}
    </figure>
  );
}

export function MessageAttachments({ attachments }: { attachments?: MessageAttachment[] }) {
  if (!attachments?.length) return null;
  return (
    <>
      {attachments
        .filter((a) => a.type === "vehicle_gallery")
        .map((a, i) => (
          <VehicleGallery key={`${a.title}-${i}`} attachment={a} />
        ))}
    </>
  );
}

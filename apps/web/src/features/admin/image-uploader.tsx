"use client";

import { useRef, useState } from "react";
import { ImagePlus, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { adminApi, errorMessage } from "@/lib/admin-api";

export const MAX_IMAGES = 12;
const MAX_BYTES = 5 * 1024 * 1024;
const TYPES = ["image/jpeg", "image/png", "image/webp"];

/** Uploads picked files to Cloudinary through the backend and reports the resulting URLs. */
export function ImageUploader({
  images,
  onChange,
  onBusyChange,
}: {
  images: string[];
  onChange: (images: string[]) => void;
  onBusyChange?: (busy: boolean) => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState(0);
  const [error, setError] = useState<string | null>(null);

  async function upload(files: FileList | null) {
    if (!files?.length) return;
    const picked = Array.from(files);
    setError(null);
    const room = MAX_IMAGES - images.length;
    if (picked.length > room) {
      setError(`A vehicle can have at most ${MAX_IMAGES} images.`);
      return;
    }
    const bad = picked.find((f) => !TYPES.includes(f.type) || f.size > MAX_BYTES);
    if (bad) {
      setError(`${bad.name}: only JPEG, PNG or WebP images up to 5 MB.`);
      return;
    }
    setUploading(picked.length);
    onBusyChange?.(true);
    const added: string[] = [];
    for (const file of picked) {
      try {
        added.push((await adminApi.uploadVehicleImage(file)).url);
      } catch (err) {
        setError(`${file.name}: ${errorMessage(err)}`);
      }
      setUploading((n) => n - 1);
    }
    onBusyChange?.(false);
    if (added.length) onChange([...images, ...added]);
    if (input.current) input.current.value = "";
  }

  return (
    <div className="grid gap-2">
      <div className="flex flex-wrap gap-2">
        {images.map((url, i) => (
          <div key={url} className="relative">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={url} alt={`Vehicle image ${i + 1}`} className="size-20 rounded-lg object-cover ring-1 ring-border" />
            <button
              type="button"
              aria-label={`Remove image ${i + 1}`}
              onClick={() => onChange(images.filter((u) => u !== url))}
              className="absolute -top-1.5 -right-1.5 grid size-5 place-items-center rounded-full bg-primary text-primary-foreground"
            >
              <X className="size-3" aria-hidden />
            </button>
          </div>
        ))}
        {uploading > 0 && (
          <div className="grid size-20 place-items-center rounded-lg bg-muted text-xs text-muted-foreground">Uploading {uploading}…</div>
        )}
      </div>
      <input
        ref={input}
        type="file"
        accept="image/jpeg,image/png,image/webp"
        multiple
        className="sr-only"
        aria-label="Upload vehicle images"
        onChange={(e) => void upload(e.target.files)}
      />
      <div>
        <Button type="button" variant="outline" size="sm" disabled={uploading > 0 || images.length >= MAX_IMAGES}
          onClick={() => input.current?.click()}>
          <ImagePlus aria-hidden /> Add images
        </Button>
        <span className="ml-2 text-xs text-muted-foreground">JPEG, PNG or WebP, up to 5 MB each, max {MAX_IMAGES}.</span>
      </div>
      {error && <p role="alert" className="text-xs text-danger">{error}</p>}
    </div>
  );
}

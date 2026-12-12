import { CarFront } from "lucide-react";

import { cn } from "@/lib/utils";

/** Vehicle photo that never leaves a hole: a quiet placeholder when there is no image. */
export function VehicleImage({ src, alt, className }: { src?: string; alt: string; className?: string }) {
  if (!src) {
    return (
      <div className={cn("grid place-items-center bg-muted text-muted-foreground", className)} role="img" aria-label={`${alt}: no photo yet`}>
        <CarFront className="size-10 opacity-50" aria-hidden />
      </div>
    );
  }
  // Remote Cloudinary images; the CDN already serves sized WebP, so next/image optimisation adds nothing.
  // eslint-disable-next-line @next/next/no-img-element
  return <img src={src} alt={alt} loading="lazy" decoding="async" className={cn("object-cover", className)} />;
}

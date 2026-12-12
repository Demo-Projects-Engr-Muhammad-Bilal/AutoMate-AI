import { cn } from "@/lib/utils";
import { WORDMARK_AI, WORDMARK_AUTOMATE, WORDMARK_VIEWBOX } from "@/lib/brand-paths";

/**
 * AutoMate AI identity. The symbol is an A whose crossbar is the arc of a roofline.
 * Colours follow the theme (ink and brand blue), so one component serves light and dark.
 * Static copies for outside the app live in /public/brand (see docs/sprint-4/brand-identity.md).
 */
export function BrandMark({ className, compact = false }: { className?: string; compact?: boolean }) {
  return (
    <svg viewBox="0 0 48 48" aria-hidden className={cn("size-8 shrink-0", className)} fill="none" strokeLinejoin="miter">
      {compact ? (
        <>
          <path d="M9 36 C15 19 33 19 39 36" className="stroke-primary" strokeWidth="5" />
          <path d="M5 42 L24 6 L43 42" className="stroke-foreground" strokeWidth="6.5" />
        </>
      ) : (
        <>
          <path d="M9.2 35.2 C15 19 33 19 38.8 35.2" className="stroke-primary" strokeWidth="5.2" />
          <path d="M6 41 L24 7 L42 41" className="stroke-foreground" strokeWidth="5" />
        </>
      )}
    </svg>
  );
}

const [, , VB_W, VB_H] = WORDMARK_VIEWBOX.split(" ").map(Number);

/** Horizontal logo: symbol plus the outlined wordmark. `compact` is the symbol alone for narrow spaces. */
export function Wordmark({ className, compact = false }: { className?: string; compact?: boolean }) {
  if (compact) return <BrandMark compact className={cn("size-8", className)} />;
  return (
    <svg
      role="img"
      aria-label="AutoMate AI"
      viewBox={WORDMARK_VIEWBOX}
      width={VB_W}
      height={VB_H}
      fill="none"
      className={cn("h-8 w-auto shrink-0", className)}
    >
      <g strokeLinejoin="miter">
        <path d="M9.2 35.2 C15 19 33 19 38.8 35.2" className="stroke-primary" strokeWidth="5.2" />
        <path d="M6 41 L24 7 L42 41" className="stroke-foreground" strokeWidth="5" />
      </g>
      <path d={WORDMARK_AUTOMATE} className="fill-foreground" />
      <path d={WORDMARK_AI} className="fill-primary" />
    </svg>
  );
}

import { cn } from "cn";

/** AutoMate mark: a roofline over two wheels on enamel blue, with a brass headlight. */
export function BrandMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" aria-hidden className={cn("size-8 shrink-0", className)}>
      <rect width="32" height="32" rx="10" className="fill-primary" />
      <path d="M7 20.5c.9-4.6 3.9-8 9-8s8.1 3.4 9 8" fill="none" stroke="white" strokeWidth="2.4" strokeLinecap="round" />
      <circle cx="11.5" cy="21.5" r="2.3" fill="white" />
      <circle cx="20.5" cy="21.5" r="2.3" fill="white" />
      <circle cx="25.2" cy="15.2" r="1.6" className="fill-brass" />
    </svg>
  );
}

/** Wordmark in Corben next to the mark. */
export function Wordmark({ className, compact = false }: { className?: string; compact?: boolean }) {
  return (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      <BrandMark />
      {!compact && (
        <span className="font-display text-[1.25rem] leading-none font-bold tracking-tight whitespace-nowrap">
          AutoMate<span className="text-primary"> AI</span>
        </span>
      )}
    </span>
  );
}

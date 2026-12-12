import * as React from "react"
import { cn } from "cn"

// Status is small text with a dot: no fill, no ring. Colour is reserved for states that need a decision.
const TONES = {
  neutral: "text-muted-foreground",
  green: "text-success",
  amber: "text-warning",
  red: "text-danger",
  blue: "text-foreground",
  brass: "text-brass-foreground",
} as const

export type BadgeTone = keyof typeof TONES

const DOTS: Record<BadgeTone, string> = {
  neutral: "bg-muted-foreground/50",
  green: "bg-success",
  amber: "bg-warning",
  red: "bg-danger",
  blue: "bg-primary",
  brass: "bg-brass",
}

/** The dot plus the text label means colour is never the only signal. */
function Badge({
  tone = "neutral",
  dot = true,
  className,
  children,
  ...props
}: React.ComponentProps<"span"> & { tone?: BadgeTone; dot?: boolean }) {
  return (
    <span
      data-slot="badge"
      className={cn("inline-flex items-center gap-1.5 text-[0.8125rem] font-medium whitespace-nowrap", TONES[tone], className)}
      {...props}
    >
      {dot && <span aria-hidden className={cn("size-1.5 shrink-0 rounded-full", DOTS[tone])} />}
      {children}
    </span>
  )
}

export { Badge }

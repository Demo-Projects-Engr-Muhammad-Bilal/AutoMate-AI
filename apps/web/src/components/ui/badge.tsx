import * as React from "react"
import { cn } from "cn"

const TONES = {
  neutral: "bg-muted text-muted-foreground ring-border",
  green: "bg-success/10 text-success ring-success/25",
  amber: "bg-warning/10 text-warning ring-warning/25",
  red: "bg-danger/10 text-danger ring-danger/25",
  blue: "bg-info/10 text-info ring-info/25",
  brass: "bg-brass/25 text-brass-foreground ring-brass/50 dark:bg-brass/15 dark:text-brass dark:ring-brass/30",
} as const

export type BadgeTone = keyof typeof TONES

const DOTS: Record<BadgeTone, string> = {
  neutral: "bg-muted-foreground/60",
  green: "bg-success",
  amber: "bg-warning",
  red: "bg-danger",
  blue: "bg-info",
  brass: "bg-brass",
}

/** Status pill. The dot plus the text label means colour is never the only signal. */
function Badge({
  tone = "neutral",
  dot = false,
  className,
  children,
  ...props
}: React.ComponentProps<"span"> & { tone?: BadgeTone; dot?: boolean }) {
  return (
    <span
      data-slot="badge"
      className={cn("inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset", TONES[tone], className)}
      {...props}
    >
      {dot && <span aria-hidden className={cn("size-1.5 rounded-full", DOTS[tone])} />}
      {children}
    </span>
  )
}

export { Badge }

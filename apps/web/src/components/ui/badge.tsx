import * as React from "react"
import { cn } from "cn"

const TONES = {
  neutral: "bg-muted text-muted-foreground ring-border",
  green: "bg-success/10 text-success ring-success/25",
  amber: "bg-warning/10 text-warning ring-warning/25",
  red: "bg-danger/10 text-danger ring-danger/25",
  blue: "bg-info/10 text-info ring-info/25",
} as const

export type BadgeTone = keyof typeof TONES

function Badge({ tone = "neutral", className, ...props }: React.ComponentProps<"span"> & { tone?: BadgeTone }) {
  return (
    <span
      data-slot="badge"
      className={cn("inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset", TONES[tone], className)}
      {...props}
    />
  )
}

export { Badge }

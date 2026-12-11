import * as React from "react"
import { cn } from "cn"

/** A label that wraps its control (input, select, textarea) and stacks them. */
function Field({ className, ...props }: React.ComponentProps<"label">) {
  return <label data-slot="field" className={cn("grid gap-1.5 text-xs font-medium text-muted-foreground", className)} {...props} />
}

export { Field }

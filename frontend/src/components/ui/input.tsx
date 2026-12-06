import * as React from "react"

import { cn } from "@/lib/utils"

const FIELD =
  "h-9 w-full min-w-0 rounded-md border border-input-border bg-transparent px-3 py-1 text-sm shadow-xs transition-[color,box-shadow] outline-none placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50 aria-invalid:border-destructive aria-invalid:ring-destructive/20 dark:bg-input/30 dark:aria-invalid:ring-destructive/40"

function Input({ className, type, ...props }: React.ComponentProps<"input">) {
  return <input type={type} data-slot="input" className={cn(FIELD, className)} {...props} />
}

/** A native select, styled like Input: accessible and keyboard-friendly as is. */
function NativeSelect({ className, ...props }: React.ComponentProps<"select">) {
  return (
    <select
      data-slot="native-select"
      className={cn(FIELD, "pr-8 [&>option]:bg-popover [&>option]:text-popover-foreground", className)}
      {...props}
    />
  )
}

export { Input, NativeSelect }

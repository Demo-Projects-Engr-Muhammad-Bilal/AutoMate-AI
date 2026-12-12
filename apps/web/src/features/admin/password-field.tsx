"use client";

import { useId, useState, type ComponentProps } from "react";
import { Eye, EyeOff } from "lucide-react";

import { Input } from "@/components/ui/input";

/** A labelled password input with a button that shows or hides what was typed. */
export function PasswordField({ label, ...props }: { label: string } & Omit<ComponentProps<"input">, "type" | "id">) {
  const id = useId();
  const [visible, setVisible] = useState(false);
  const Icon = visible ? EyeOff : Eye;
  // Not wrapped in <label> like other fields: the button's name would become part of the input's name.
  return (
    <div className="grid gap-1.5 text-sm font-medium text-foreground/80">
      <label htmlFor={id}>{label}</label>
      <div className="relative">
        <Input {...props} id={id} type={visible ? "text" : "password"} className="pr-11" />
        <button
          type="button"
          onClick={() => setVisible((v) => !v)}
          aria-label={visible ? "Hide password" : "Show password"}
          aria-controls={id}
          className="absolute inset-y-0 right-0 grid w-11 place-items-center rounded-md text-muted-foreground transition-colors hover:text-primary"
        >
          <Icon className="size-4" aria-hidden />
        </button>
      </div>
    </div>
  );
}

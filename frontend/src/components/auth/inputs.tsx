"use client";

import { Eye, EyeOff } from "lucide-react";
import { useState } from "react";

import { Input } from "@/components/ui";

type Props = { id: string; value: string; onChange: (v: string) => void; autoComplete: string; error?: string; placeholder?: string };

export function PasswordInput({ id, value, onChange, autoComplete, error, placeholder }: Props) {
  const [show, setShow] = useState(false);
  return (
    <div className="relative">
      <Input
        id={id}
        type={show ? "text" : "password"}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        autoComplete={autoComplete}
        error={error}
        placeholder={placeholder}
        className="pr-11"
        required
      />
      <button suppressHydrationWarning
        type="button"
        onClick={() => setShow((v) => !v)}
        aria-label={show ? "Hide password" : "Show password"}
        className="absolute inset-y-0 right-0 grid w-11 place-items-center text-muted hover:text-navy-800"
      >
        {show ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
      </button>
    </div>
  );
}

/** One box for a 6-digit code; phones offer the code from the SMS automatically. */
export function CodeInput({ id, value, onChange, error }: Omit<Props, "autoComplete" | "placeholder">) {
  return (
    <Input
      id={id}
      value={value}
      onChange={(e) => onChange(e.target.value.replace(/\D/g, "").slice(0, 6))}
      inputMode="numeric"
      autoComplete="one-time-code"
      pattern="\d{6}"
      maxLength={6}
      placeholder="123456"
      error={error}
      className="text-center font-mono text-2xl tracking-[0.5em]"
      required
    />
  );
}

/** Errors from Django as one sentence, plus per-field messages. */
export function errorsFrom(err: unknown): { message: string; fields: Record<string, string> } {
  if (err && typeof err === "object" && "fields" in err && "message" in err) {
    const e = err as { message: string; fields: Record<string, string> };
    return { message: e.message, fields: e.fields };
  }
  return { message: "Something went wrong. Please try again.", fields: {} };
}

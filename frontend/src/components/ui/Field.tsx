import { forwardRef, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";

import { cn } from "@/lib/cn";

const control =
  "w-full rounded-control border bg-white px-3.5 text-[15px] text-ink placeholder:text-muted/70 transition-colors " +
  "focus:border-emerald-500 focus:outline-none focus:ring-2 focus:ring-emerald-100 disabled:bg-surface";

function border(error?: string) {
  return error ? "border-danger" : "border-line hover:border-navy-200";
}

type FieldProps = { label?: string; hint?: string; error?: string; required?: boolean; children: ReactNode; htmlFor?: string };

/** Label + control + hint/error, with the right ARIA links. */
export function Field({ label, hint, error, required, children, htmlFor }: FieldProps) {
  return (
    <div className="space-y-1.5">
      {label && (
        <label htmlFor={htmlFor} className="block text-sm font-medium text-navy-800">
          {label}
          {required && <span className="ml-0.5 text-danger">*</span>}
        </label>
      )}
      {children}
      {error ? (
        <p id={htmlFor ? `${htmlFor}-error` : undefined} className="text-sm text-danger" role="alert">
          {error}
        </p>
      ) : hint ? (
        <p className="text-sm text-muted">{hint}</p>
      ) : null}
    </div>
  );
}

type InputProps = InputHTMLAttributes<HTMLInputElement> & { error?: string };

export const Input = forwardRef<HTMLInputElement, InputProps>(function Input({ className, error, ...rest }, ref) {
  return (
    <input suppressHydrationWarning
      ref={ref}
      className={cn(control, "h-11", border(error), className)}
      aria-invalid={error ? true : undefined}
      aria-describedby={error && rest.id ? `${rest.id}-error` : undefined}
      {...rest}
    />
  );
});

type TextareaProps = TextareaHTMLAttributes<HTMLTextAreaElement> & { error?: string };

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaProps>(function Textarea({ className, error, ...rest }, ref) {
  return <textarea suppressHydrationWarning ref={ref} className={cn(control, "min-h-28 py-2.5", border(error), className)} aria-invalid={error ? true : undefined} {...rest} />;
});

type SelectProps = SelectHTMLAttributes<HTMLSelectElement> & { error?: string };

export const Select = forwardRef<HTMLSelectElement, SelectProps>(function Select({ className, error, children, ...rest }, ref) {
  return (
    <select suppressHydrationWarning ref={ref} className={cn(control, "h-11 pr-8", border(error), className)} aria-invalid={error ? true : undefined} {...rest}>
      {children}
    </select>
  );
});

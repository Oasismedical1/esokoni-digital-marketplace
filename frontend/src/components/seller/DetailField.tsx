"use client";

import { Field, Input, Select } from "@/components/ui";
import { useDistricts } from "@/hooks/useDistricts";
import { cn } from "@/lib/cn";

import type { FieldSchema } from "./types";

/** One category detail (make, year, plot size ...) drawn from the type the ESOKONI team set in the admin. */
export function DetailField({ f, value, onChange, error }: { f: FieldSchema; value: string | string[]; onChange: (v: string | string[]) => void; error?: string }) {
  const { data: districts } = useDistricts();
  const id = `attr-${f.key}`;
  const label = f.unit ? `${f.label} (${f.unit})` : f.label;
  const text = Array.isArray(value) ? value.join("|") : value;

  let control: React.ReactNode;
  switch (f.field_type) {
    case "choice":
      control = (
        <Select id={id} value={text} onChange={(e) => onChange(e.target.value)} error={error}>
          <option value="">Choose…</option>
          {f.options.map((o) => (
            <option key={o} value={o}>{o}</option>
          ))}
        </Select>
      );
      break;
    case "multichoice": {
      const picked = Array.isArray(value) ? value : text ? text.split("|") : [];
      control = (
        <div id={id} className="flex flex-wrap gap-2">
          {f.options.map((o) => {
            const on = picked.includes(o);
            return (
              <button
                suppressHydrationWarning
                key={o}
                type="button"
                aria-pressed={on}
                onClick={() => onChange(on ? picked.filter((x) => x !== o) : [...picked, o])}
                className={cn("rounded-full border px-3 py-1.5 text-sm font-medium", on ? "border-emerald-700 bg-emerald-700 text-white" : "border-line bg-white text-navy-800 hover:bg-navy-50")}
              >
                {o}
              </button>
            );
          })}
        </div>
      );
      break;
    }
    case "boolean":
      control = (
        <div id={id} className="flex gap-2">
          {[
            ["true", "Yes"],
            ["false", "No"],
          ].map(([v, l]) => (
            <button
              suppressHydrationWarning
              key={v}
              type="button"
              aria-pressed={text === v}
              onClick={() => onChange(text === v ? "" : v)}
              className={cn("min-w-20 rounded-control border px-4 py-2 text-sm font-semibold", text === v ? "border-emerald-700 bg-emerald-700 text-white" : "border-line bg-white text-navy-800 hover:bg-navy-50")}
            >
              {l}
            </button>
          ))}
        </div>
      );
      break;
    case "location":
      control = (
        <Select id={id} value={text} onChange={(e) => onChange(e.target.value)} error={error}>
          <option value="">Choose a district…</option>
          {districts?.map((d) => (
            <option key={d.id} value={d.slug}>{d.name}</option>
          ))}
        </Select>
      );
      break;
    case "date":
      control = <Input id={id} type="date" value={text} onChange={(e) => onChange(e.target.value)} error={error} />;
      break;
    case "number":
    case "decimal":
    case "measurement":
      control = (
        <Input
          id={id}
          inputMode={f.field_type === "number" ? "numeric" : "decimal"}
          value={text}
          onChange={(e) => onChange(e.target.value.replace(/[^\d.,]/g, ""))}
          placeholder={f.min_value && f.max_value ? `${Number(f.min_value)} - ${Number(f.max_value)}` : undefined}
          error={error}
        />
      );
      break;
    default:
      control = <Input id={id} value={text} onChange={(e) => onChange(e.target.value)} maxLength={f.max_length ?? 500} error={error} />;
  }

  return (
    <Field label={label} htmlFor={id} required={f.is_required} hint={f.help_text || undefined} error={error}>
      {control}
    </Field>
  );
}

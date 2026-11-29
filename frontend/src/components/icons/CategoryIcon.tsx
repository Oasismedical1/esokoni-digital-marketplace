import { icons, LayoutGrid, type LucideIcon } from "lucide-react";

/**
 * Category icons come from Django (Category.icon, e.g. "building-2"), so staff can change them
 * without a code change. Any Lucide icon name works: https://lucide.dev/icons
 * Use in server components only (the full icon set is not sent to the browser).
 */
function pascal(name: string) {
  return name
    .split(/[-_ ]+/)
    .filter(Boolean)
    .map((p) => p.charAt(0).toUpperCase() + p.slice(1))
    .join("");
}

/** Finds the icon even if Lucide renamed it slightly ("building-2" -> Building2, Building2Icon, Building). */
function find(name?: string | null): LucideIcon {
  if (!name) return LayoutGrid;
  const all = icons as Record<string, LucideIcon>;
  const p = pascal(name);
  const base = p.replace(/\d+$/, "");
  const first = pascal(name.split(/[-_ ]+/)[0] || "");
  return all[p] || all[`${p}Icon`] || all[base] || all[first] || LayoutGrid;
}

export function CategoryIcon({ name, className }: { name?: string | null; className?: string }) {
  const Icon = find(name);
  return <Icon className={className} aria-hidden="true" />;
}

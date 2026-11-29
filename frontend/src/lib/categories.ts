import "server-only";

import type { CategoryNode } from "@/types/api";

import { serverFetch } from "./server-api";

export async function getCategoryTree(): Promise<CategoryNode[]> {
  return serverFetch<CategoryNode[]>("/marketplace/categories/", { revalidate: 300 }).catch(() => []);
}

/** The category with this slug and the path from the top (for breadcrumbs). */
export function findCategory(tree: CategoryNode[], slug: string): { node: CategoryNode; path: CategoryNode[] } | null {
  for (const n of tree) {
    if (n.slug === slug) return { node: n, path: [n] };
    const hit = findCategory(n.children, slug);
    if (hit) return { node: hit.node, path: [n, ...hit.path] };
  }
  return null;
}

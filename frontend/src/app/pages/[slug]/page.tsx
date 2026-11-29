import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { cache } from "react";

import { Markdown } from "@/components/content/Markdown";
import { Breadcrumbs } from "@/components/search/Breadcrumbs";
import { Container } from "@/components/ui";
import { routes } from "@/lib/routes";
import { serverFetch } from "@/lib/server-api";

type Props = { params: Promise<{ slug: string }> };
type Page = { slug: string; title: string; summary: string; body: string; updated_at?: string };

const getPage = cache(async (slug: string) => (/^[\w-]{1,80}$/.test(slug) ? serverFetch<Page>(`/pages/${slug}/`, { revalidate: 600 }).catch(() => null) : null));

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const p = await getPage(slug);
  if (!p) return { title: "Page not found", robots: { index: false } };
  return { title: p.title, description: p.summary || undefined, alternates: { canonical: routes.page(p.slug) } };
}

/** About, How it works, Safety tips, Help, Contact ... written by the ESOKONI team in the admin. */
export default async function ContentPage({ params }: Props) {
  const { slug } = await params;
  const p = await getPage(slug);
  if (!p) notFound();
  return (
    <Container className="py-8 pb-28 md:pb-12">
      <div className="mx-auto max-w-3xl">
        <Breadcrumbs items={[{ name: "Home", href: "/" }, { name: p.title }]} />
        <h1 className="mt-3 text-3xl font-extrabold text-navy-800">{p.title}</h1>
        {p.summary && <p className="mt-2 text-lg text-muted">{p.summary}</p>}
        <div className="mt-6">
          <Markdown text={p.body.replace(/^#\s+.*\n/, "")} />
        </div>
        {p.updated_at && <p className="mt-8 text-xs text-muted">Last updated {new Date(p.updated_at).toLocaleDateString("en-UG", { day: "numeric", month: "long", year: "numeric" })}</p>}
      </div>
    </Container>
  );
}

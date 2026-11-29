import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { Markdown } from "@/components/content/Markdown";
import { Alert, Container } from "@/components/ui";
import { serverFetch } from "@/lib/server-api";

type Props = { params: Promise<{ kind: string }> };
type Policy = { kind: string; version: string; title: string; content: string; published_at: string | null };

const NAMES: Record<string, string> = {
  terms: "Terms and Conditions",
  privacy: "Privacy Policy",
  advertiser: "Advertiser Agreement",
};

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { kind } = await params;
  return { title: NAMES[kind] || "Policy", alternates: { canonical: `/policies/${kind}` } };
}

/** Policies are written and published by ESOKONI staff in the admin (Stage 7B). */
export default async function PolicyPage({ params }: Props) {
  const { kind } = await params;
  if (!/^[a-z_-]{2,20}$/.test(kind)) notFound();
  const doc = await serverFetch<Policy>(`/policies/${kind}/`, { revalidate: 600 }).catch(() => null);
  return (
    <Container className="py-10">
      <div className="mx-auto max-w-3xl">
      <h1 className="text-3xl font-extrabold text-navy-800">{doc?.title || NAMES[kind] || "Policy"}</h1>
      {doc ? (
        <>
          <p className="mt-1 text-sm text-muted">
            Version {doc.version}
            {doc.published_at && ` · published ${new Date(doc.published_at).toLocaleDateString("en-UG", { day: "numeric", month: "long", year: "numeric" })}`}
          </p>
          <div className="mt-6">
            <Markdown text={doc.content} />
          </div>
        </>
      ) : NAMES[kind] ? (
        <Alert className="mt-6">This document is being prepared and will be published here soon.</Alert>
      ) : (
        notFound()
      )}
      </div>
    </Container>
  );
}

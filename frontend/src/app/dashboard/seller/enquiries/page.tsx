"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Mail, MessageCircle, Phone } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { PageTitle } from "@/components/dashboard/DashboardShell";
import { rows } from "@/components/dashboard/hooks";
import { Badge, Button, Card, EmptyState, Skeleton, type BadgeTone } from "@/components/ui";
import { useSession } from "@/hooks/useSession";
import { cn } from "@/lib/cn";
import { routes } from "@/lib/routes";
import { api } from "@/services/api";
import type { Paginated } from "@/types/api";
import { timeAgo } from "@/utils/format";

type Received = {
  id: number;
  listing: { public_reference: string; title: string };
  status: string;
  status_display: string;
  message: string;
  contact_preference: string;
  buyer_display: string;
  contact: { phone: string | null; email: string | null } | null;
  unread: boolean;
  conversation_id: number | null;
  created_at: string;
};

const TONE: Record<string, BadgeTone> = { new: "gold", read: "neutral", replied: "emerald", closed: "navy", spam: "danger" };
const PREF: Record<string, string> = { in_app: "ESOKONI messages", phone: "a phone call", whatsapp: "WhatsApp" };

function wa(phone: string) {
  const digits = phone.replace(/\D/g, "");
  return `https://wa.me/${digits.startsWith("0") ? `256${digits.slice(1)}` : digits}`;
}

export default function ReceivedEnquiriesPage() {
  const { user } = useSession();
  const qc = useQueryClient();
  const [archived, setArchived] = useState(false);
  const [page, setPage] = useState(1);
  const { data, isLoading } = useQuery({
    queryKey: ["enquiries", "selling", user?.id, archived, page],
    enabled: Boolean(user),
    queryFn: () => api.get<Paginated<Received>>("inquiries/", { role: "selling", archived: archived ? 1 : undefined, page }),
  });
  const items = rows<Received>(data);
  const act = async (id: number, what: "close" | "archive" | "spam") => {
    await api.post(`inquiries/${id}/${what}/`).catch(() => undefined);
    void qc.invalidateQueries({ queryKey: ["enquiries"] });
  };

  return (
    <>
      <PageTitle title="Enquiries received" text="Buyers asking about your adverts. Reply quickly - fast replies sell faster." />
      <div className="mb-4 flex gap-1.5">
        {[false, true].map((a) => (
          <button
            suppressHydrationWarning
            key={String(a)}
            type="button"
            onClick={() => {
              setArchived(a);
              setPage(1);
            }}
            className={cn("rounded-full border px-3 py-1.5 text-sm font-semibold", archived === a ? "border-navy-800 bg-navy-800 text-white" : "border-line bg-white text-navy-800")}
          >
            {a ? "Archived" : "Inbox"}
          </button>
        ))}
      </div>
      {isLoading ? (
        <Skeleton className="h-32" />
      ) : items.length === 0 ? (
        <EmptyState title={archived ? "Nothing archived" : "No enquiries yet"} text="When a buyer contacts you from an advert, it appears here and in your notifications." />
      ) : (
        <ul className="space-y-3">
          {items.map((e) => (
            <li key={e.id}>
              <Card className={cn("p-4 sm:p-5", e.unread && "ring-2 ring-emerald-100")}>
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="font-bold text-navy-800">
                      {e.unread && <span className="mr-2 inline-block size-2 rounded-full bg-emerald-600 align-middle" aria-label="New" />}
                      {e.buyer_display || "A buyer"}
                    </p>
                    <Link href={routes.listing(e.listing.public_reference, e.listing.title)} className="text-sm text-muted hover:underline">
                      About: {e.listing.title}
                    </Link>
                  </div>
                  <Badge tone={TONE[e.status] ?? "neutral"}>{e.status_display}</Badge>
                </div>
                <p className="mt-2 whitespace-pre-line text-sm text-ink">{e.message}</p>
                <p className="mt-1 text-xs text-muted">{timeAgo(e.created_at)} · prefers {PREF[e.contact_preference] ?? "ESOKONI messages"}</p>
                {e.contact && (e.contact.phone || e.contact.email) && (
                  <div className="mt-3 flex flex-wrap gap-2">
                    {e.contact.phone && (
                      <>
                        <a href={`tel:${e.contact.phone}`} className="inline-flex h-9 items-center gap-1.5 rounded-control bg-navy-800 px-3 text-sm font-semibold text-white hover:bg-navy-700">
                          <Phone className="size-4" aria-hidden="true" /> {e.contact.phone}
                        </a>
                        <a href={wa(e.contact.phone)} target="_blank" rel="noopener noreferrer" className="inline-flex h-9 items-center gap-1.5 rounded-control bg-emerald-700 px-3 text-sm font-semibold text-white hover:bg-emerald-800">
                          <MessageCircle className="size-4" aria-hidden="true" /> WhatsApp
                        </a>
                      </>
                    )}
                    {e.contact.email && (
                      <a href={`mailto:${e.contact.email}?subject=${encodeURIComponent(`Your enquiry on ESOKONI: ${e.listing.title}`)}`} className="inline-flex h-9 items-center gap-1.5 rounded-control border border-navy-200 px-3 text-sm font-semibold text-navy-800 hover:bg-navy-50">
                        <Mail className="size-4" aria-hidden="true" /> E-mail
                      </a>
                    )}
                  </div>
                )}
                <div className="mt-3 flex flex-wrap gap-2 border-t border-line pt-3">
                  {e.conversation_id && (
                    <Link href={`/messages/${e.conversation_id}`} className="inline-flex h-8 items-center rounded-control bg-emerald-700 px-3 text-sm font-semibold text-white hover:bg-emerald-800">Reply in messages</Link>
                  )}
                  {e.status !== "closed" && <Button size="sm" variant="ghost" onClick={() => void act(e.id, "close")}>Mark as dealt with</Button>}
                  {!archived && <Button size="sm" variant="ghost" onClick={() => void act(e.id, "archive")}>Archive</Button>}
                  {e.status !== "spam" && <Button size="sm" variant="ghost" onClick={() => window.confirm("Mark as spam? The buyer will not be told.") && void act(e.id, "spam")}>Spam</Button>}
                </div>
              </Card>
            </li>
          ))}
        </ul>
      )}
      {(data?.next || page > 1) && (
        <div className="mt-6 flex justify-center gap-2">
          <Button variant="outline" size="sm" disabled={page === 1} onClick={() => setPage((p) => p - 1)}>Previous</Button>
          <Button variant="outline" size="sm" disabled={!data?.next} onClick={() => setPage((p) => p + 1)}>Next</Button>
        </div>
      )}
    </>
  );
}

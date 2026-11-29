"use client";

import { useQuery } from "@tanstack/react-query";
import { MessageSquareText } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { PageTitle } from "@/components/dashboard/DashboardShell";
import { rows } from "@/components/dashboard/hooks";
import { Badge, Button, ButtonLink, Card, EmptyState, Skeleton, type BadgeTone } from "@/components/ui";
import { useSession } from "@/hooks/useSession";
import { routes } from "@/lib/routes";
import { api } from "@/services/api";
import type { Paginated } from "@/types/api";
import { formatMoney, timeAgo } from "@/utils/format";

type Enquiry = {
  id: number;
  listing: { public_reference: string; title: string; price: string | null; currency: string; status: string };
  status: string;
  status_display: string;
  message: string;
  unread: boolean;
  conversation_id: number | null;
  responded_at: string | null;
  last_message_at: string;
  created_at: string;
};

const TONE: Record<string, BadgeTone> = { new: "gold", read: "gold", replied: "emerald", closed: "navy", spam: "neutral" };
const LABEL: Record<string, string> = { new: "Waiting for reply", read: "Seen by seller", replied: "Seller replied", closed: "Closed", spam: "Closed" };

export default function MyEnquiriesPage() {
  const { user } = useSession();
  const [page, setPage] = useState(1);
  const { data, isLoading } = useQuery({
    queryKey: ["enquiries", "buying", user?.id, page],
    enabled: Boolean(user),
    queryFn: () => api.get<Paginated<Enquiry>>("inquiries/", { role: "buying", page }),
  });
  const items = rows<Enquiry>(data);

  return (
    <>
      <PageTitle title="My enquiries" text="Messages you sent to sellers about their adverts, and whether they have replied." />
      {isLoading ? (
        <div className="space-y-3">
          <Skeleton className="h-24" />
          <Skeleton className="h-24" />
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          title="No enquiries yet"
          text="When you contact a seller from an advert, it is listed here."
          action={<ButtonLink href={routes.search()} icon={<MessageSquareText className="size-4" />}>Find something</ButtonLink>}
        />
      ) : (
        <>
          <ul className="space-y-3">
            {items.map((e) => (
              <li key={e.id}>
                <Card className="p-4 sm:p-5">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="min-w-0">
                      <Link href={routes.listing(e.listing.public_reference, e.listing.title)} className="font-bold text-navy-800 hover:underline">
                        {e.unread && <span className="mr-2 inline-block size-2 rounded-full bg-emerald-600 align-middle" aria-label="New reply" />}
                        {e.listing.title}
                      </Link>
                      <p className="text-sm font-semibold text-emerald-700">{e.listing.price ? formatMoney(e.listing.price, e.listing.currency) : ""}</p>
                    </div>
                    <Badge tone={TONE[e.status] ?? "neutral"}>{LABEL[e.status] ?? e.status_display}</Badge>
                  </div>
                  <p className="mt-2 line-clamp-2 text-sm text-ink">{e.message}</p>
                  <p className="mt-2 text-xs text-muted">
                    Sent {timeAgo(e.created_at)}
                    {e.responded_at && ` · replied ${timeAgo(e.responded_at)}`}
                    {e.listing.status !== "published" && " · this advert has ended"}
                  </p>
                  {e.conversation_id && (
                    <Link href={`/messages/${e.conversation_id}`} className="mt-2 inline-flex text-sm font-semibold text-emerald-700 hover:underline">Open the conversation</Link>
                  )}
                </Card>
              </li>
            ))}
          </ul>
          {(data?.next || page > 1) && (
            <div className="mt-6 flex justify-center gap-2">
              <Button variant="outline" size="sm" disabled={page === 1} onClick={() => setPage((p) => p - 1)}>Previous</Button>
              <Button variant="outline" size="sm" disabled={!data?.next} onClick={() => setPage((p) => p + 1)}>Next</Button>
            </div>
          )}
        </>
      )}
    </>
  );
}

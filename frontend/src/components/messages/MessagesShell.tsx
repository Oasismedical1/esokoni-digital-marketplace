"use client";

import { useQuery } from "@tanstack/react-query";
import { MessageCircle } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState, type ReactNode } from "react";

import { BrandLoader } from "@/components/brand/BrandLoader";
import { useRequireUser } from "@/components/dashboard/DashboardShell";
import { Container, Skeleton } from "@/components/ui";
import { cn } from "@/lib/cn";
import { api } from "@/services/api";
import type { Paginated } from "@/types/api";
import { timeAgo } from "@/utils/format";

import type { ConversationRow } from "./types";

/** Conversation list on the left, the open conversation on the right (one at a time on phones). */
export function MessagesShell({ children }: { children: ReactNode }) {
  const user = useRequireUser();
  const params = useParams<{ id: string }>();
  const openId: string | undefined = params?.id; // empty on /messages
  const [archived, setArchived] = useState(false);
  const { data, isLoading } = useQuery({
    queryKey: ["conversations", user?.id, archived],
    enabled: Boolean(user),
    refetchInterval: 30_000,
    queryFn: () => api.get<Paginated<ConversationRow> | ConversationRow[]>("conversations/", { archived: archived ? 1 : undefined }),
  });
  const rows: ConversationRow[] = Array.isArray(data) ? data : data?.results ?? [];

  if (!user) return <BrandLoader className="min-h-[60dvh]" showLabel={false} />;

  return (
    <Container className="py-4 pb-24 md:py-6 md:pb-8">
      <div className="grid overflow-hidden rounded-card border border-line bg-white shadow-card md:h-[calc(100dvh-10rem)] md:grid-cols-[20rem_minmax(0,1fr)]">
        <aside className={cn("flex min-h-0 flex-col border-line md:border-r", openId ? "hidden md:flex" : "flex")}>
          <div className="flex items-center justify-between gap-2 border-b border-line p-3">
            <h1 className="text-lg font-extrabold text-navy-800">Messages</h1>
            <div className="flex rounded-control bg-surface p-0.5 text-xs font-semibold">
              {[false, true].map((a) => (
                <button suppressHydrationWarning key={String(a)} type="button" onClick={() => setArchived(a)} className={cn("rounded-[6px] px-2.5 py-1", archived === a ? "bg-white text-navy-800 shadow-card" : "text-muted")}>
                  {a ? "Archived" : "Inbox"}
                </button>
              ))}
            </div>
          </div>
          <ul className="min-h-0 flex-1 divide-y divide-line overflow-y-auto">
            {isLoading &&
              Array.from({ length: 4 }).map((_, i) => (
                <li key={i} className="p-3">
                  <Skeleton className="h-12" />
                </li>
              ))}
            {!isLoading && !rows.length && (
              <li className="p-6 text-center text-sm text-muted">
                {archived ? "No archived conversations." : "No messages yet. Contact a seller from any advert to start a conversation."}
              </li>
            )}
            {rows.map((c) => (
              <li key={c.id}>
                <Link
                  href={`/messages/${c.id}`}
                  aria-current={String(c.id) === openId ? "page" : undefined}
                  className={cn("flex gap-3 p-3 hover:bg-navy-50", String(c.id) === openId && "bg-emerald-50")}
                >
                  <span className="grid size-10 shrink-0 place-items-center rounded-full bg-navy-800 font-bold text-white">{c.other_party.name.charAt(0).toUpperCase()}</span>
                  <span className="min-w-0 flex-1">
                    <span className="flex items-baseline justify-between gap-2">
                      <span className={cn("truncate text-sm", c.unread ? "font-extrabold text-navy-800" : "font-semibold text-navy-800")}>{c.other_party.name}</span>
                      <span className="shrink-0 text-[11px] text-muted">{c.last_message_at ? timeAgo(c.last_message_at) : ""}</span>
                    </span>
                    {c.listing && <span className="block truncate text-xs text-emerald-700">{c.listing.title}</span>}
                    <span className={cn("block truncate text-xs", c.unread ? "font-semibold text-ink" : "text-muted")}>
                      {c.last_message?.mine ? "You: " : ""}
                      {c.last_message?.body}
                    </span>
                  </span>
                  {c.unread && <span className="mt-2 size-2.5 shrink-0 rounded-full bg-emerald-600" aria-label="Unread" />}
                </Link>
              </li>
            ))}
          </ul>
        </aside>
        <section className={cn("min-h-[60dvh] min-w-0 md:min-h-0", openId ? "flex flex-col" : "hidden md:flex md:flex-col")}>
          {children}
        </section>
      </div>
    </Container>
  );
}

export function NoConversation() {
  return (
    <div className="m-auto flex max-w-xs flex-col items-center gap-3 p-8 text-center text-muted">
      <MessageCircle className="size-10 text-navy-200" aria-hidden="true" />
      <p>Choose a conversation. Keep your chats on ESOKONI - it protects you if something goes wrong.</p>
    </div>
  );
}

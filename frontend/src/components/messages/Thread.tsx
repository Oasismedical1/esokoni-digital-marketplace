"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Archive, ArchiveRestore, ArrowLeft, ImagePlus, Send, ShieldAlert, UserX, X } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { ReportButton } from "@/components/listing-detail/Actions";
import { OrderChatCard } from "@/components/orders/OrderChatCard";
import { Alert, Skeleton } from "@/components/ui";
import { routes } from "@/lib/routes";
import { shrinkImage } from "@/lib/shrink-image";
import { ApiError, api } from "@/services/api";
import { formatMoney } from "@/utils/format";

import type { ChatMessage, Conversation } from "./types";

function when(iso: string) {
  const d = new Date(iso);
  const today = new Date().toDateString() === d.toDateString();
  return today ? d.toLocaleTimeString("en-UG", { hour: "2-digit", minute: "2-digit" }) : d.toLocaleString("en-UG", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

/** One conversation: messages (refreshed every 10 seconds), reply box with photo, archive, block, report. */
export function Thread({ id }: { id: string }) {
  const qc = useQueryClient();
  const key = ["conversation", id];
  const { data, isLoading, error } = useQuery({ queryKey: key, refetchInterval: 10_000, queryFn: () => api.get<Conversation>(`conversations/${id}/`) });
  const [body, setBody] = useState("");
  const [photo, setPhoto] = useState<File | null>(null);
  const [sending, setSending] = useState(false);
  const [problem, setProblem] = useState("");
  const [menu, setMenu] = useState(false);
  const end = useRef<HTMLDivElement>(null);
  const file = useRef<HTMLInputElement>(null);
  const messages: ChatMessage[] = data ? [...data.messages].reverse() : [];
  const count = messages.length;

  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [count]);

  useEffect(() => {
    // opening marks it read: refresh the badges and the list
    if (data) {
      void qc.invalidateQueries({ queryKey: ["unread-messages"] });
      void qc.invalidateQueries({ queryKey: ["conversations"] });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data?.id]);

  async function send(e?: React.FormEvent) {
    e?.preventDefault();
    if (!body.trim() && !photo) return;
    setSending(true);
    setProblem("");
    try {
      if (photo) {
        const form = new FormData();
        form.append("body", body.trim());
        form.append("image", await shrinkImage(photo, 1600));
        await api.upload(`conversations/${id}/messages/`, form);
      } else {
        await api.post(`conversations/${id}/messages/`, { body: body.trim() });
      }
      setBody("");
      setPhoto(null);
      await qc.invalidateQueries({ queryKey: key });
      void qc.invalidateQueries({ queryKey: ["conversations"] });
    } catch (err) {
      setProblem(err instanceof ApiError ? Object.values(err.fields)[0] || err.message : "Not sent. Check your connection and try again.");
    } finally {
      setSending(false);
    }
  }

  async function archive(on: boolean) {
    await api.post(`conversations/${id}/${on ? "archive" : "unarchive"}/`).catch(() => undefined);
    void qc.invalidateQueries({ queryKey: ["conversations"] });
    void qc.invalidateQueries({ queryKey: key });
    setMenu(false);
  }

  async function block() {
    if (!data || !window.confirm(`Block ${data.other_party.name}? They will not be able to message you.`)) return;
    try {
      await api.post("buyers/blocked/", { user_id: data.other_party.id });
      setProblem(`${data.other_party.name} is blocked. You can unblock them in Settings > Privacy.`);
    } catch (err) {
      setProblem(err instanceof ApiError ? err.message : "Could not block.");
    }
    setMenu(false);
  }

  if (isLoading) return <Skeleton className="m-4 h-64" />;
  if (error || !data) return <Alert tone="danger" className="m-4">This conversation could not be opened.</Alert>;

  return (
    <>
      <header className="flex items-center gap-3 border-b border-line p-3">
        <Link href="/messages" className="grid size-9 place-items-center rounded-full hover:bg-navy-50 md:hidden" aria-label="Back to all messages">
          <ArrowLeft className="size-5" />
        </Link>
        <div className="min-w-0 flex-1">
          <p className="truncate font-bold text-navy-800">{data.other_party.name}</p>
          {data.listing && (
            <Link href={routes.listing(data.listing.public_reference, data.listing.title)} className="block truncate text-xs text-emerald-700 hover:underline">
              {data.listing.title}
              {data.listing.price ? ` · ${formatMoney(data.listing.price, data.listing.currency)}` : ""}
              {data.listing.status !== "published" ? " · ended" : ""}
            </Link>
          )}
        </div>
        <div className="relative">
          <button suppressHydrationWarning type="button" onClick={() => setMenu((v) => !v)} aria-expanded={menu} className="rounded-control px-3 py-1.5 text-sm font-semibold text-navy-800 hover:bg-navy-50">
            More
          </button>
          {menu && (
            <div className="absolute right-0 z-20 mt-1 w-56 rounded-card border border-line bg-white p-1 shadow-lift">
              <button suppressHydrationWarning type="button" onClick={() => void archive(!data.archived)} className="flex w-full items-center gap-2 rounded-control px-3 py-2 text-left text-sm hover:bg-navy-50">
                {data.archived ? <ArchiveRestore className="size-4" /> : <Archive className="size-4" />}
                {data.archived ? "Move back to inbox" : "Archive"}
              </button>
              <button suppressHydrationWarning type="button" onClick={() => void block()} className="flex w-full items-center gap-2 rounded-control px-3 py-2 text-left text-sm text-danger hover:bg-danger-soft">
                <UserX className="size-4" /> Block {data.other_party.name}
              </button>
              <div className="px-3 py-2">
                <ReportButton reference={String(data.id)} targetType="conversation" label="Report this conversation" />
              </div>
            </div>
          )}
        </div>
      </header>

      <div className="min-h-0 flex-1 space-y-2 overflow-y-auto bg-surface p-3 sm:p-4">
        <p className="mx-auto flex max-w-md items-start gap-2 rounded-control bg-white p-2.5 text-xs text-muted shadow-card">
          <ShieldAlert className="size-4 shrink-0 text-gold-700" aria-hidden="true" />
          Never send money before seeing the item. ESOKONI staff will never ask for your PIN or a payment in chat.
        </p>
        {messages.map((m) => (
          <div key={m.id} className={m.mine ? "flex justify-end" : "flex justify-start"}>
            {m.order ? (
              <OrderChatCard order={m.order} body={m.body} mine={m.mine} role={data?.role ?? "buyer"} time={when(m.created_at)} />
            ) : (
            <div className={`max-w-[80%] rounded-2xl px-3.5 py-2 text-sm shadow-card ${m.mine ? "rounded-br-sm bg-emerald-700 text-white" : "rounded-bl-sm bg-white text-ink"}`}>
              {m.images.map((src) => (
                <a key={src} href={src} target="_blank" rel="noopener noreferrer">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={src} alt="Photo in message" className="mb-1.5 max-h-60 rounded-control" />
                </a>
              ))}
              {m.body && <p className="whitespace-pre-line break-words">{m.body}</p>}
              <p className={`mt-0.5 text-right text-[10px] ${m.mine ? "text-white/70" : "text-muted"}`}>{when(m.created_at)}</p>
            </div>
            )}
          </div>
        ))}
        <div ref={end} />
      </div>

      <form onSubmit={send} className="border-t border-line p-2.5">
        {problem && <p className="mb-2 px-1 text-sm text-danger" role="alert">{problem}</p>}
        {photo && (
          <p className="mb-2 flex items-center gap-2 px-1 text-sm text-navy-800">
            Photo: {photo.name}
            <button suppressHydrationWarning type="button" onClick={() => setPhoto(null)} aria-label="Remove photo" className="text-muted hover:text-danger">
              <X className="size-4" />
            </button>
          </p>
        )}
        <div className="flex items-end gap-2">
          <input suppressHydrationWarning ref={file} type="file" accept="image/*" className="hidden" onChange={(e) => setPhoto(e.target.files?.[0] ?? null)} />
          <button suppressHydrationWarning type="button" onClick={() => file.current?.click()} aria-label="Attach a photo" className="grid size-11 shrink-0 place-items-center rounded-full text-navy-800 hover:bg-navy-50">
            <ImagePlus className="size-5" />
          </button>
          <label className="sr-only" htmlFor="msg-body">Message</label>
          <textarea
            suppressHydrationWarning
            id="msg-body"
            value={body}
            onChange={(e) => setBody(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey && window.matchMedia("(min-width: 768px)").matches) {
                e.preventDefault();
                void send();
              }
            }}
            rows={1}
            maxLength={2000}
            placeholder="Write a message…"
            className="max-h-32 min-h-11 flex-1 resize-none rounded-2xl border border-line px-4 py-2.5 text-[15px] focus:border-emerald-500 focus:outline-none"
          />
          <button suppressHydrationWarning type="submit" disabled={sending || (!body.trim() && !photo)} aria-label="Send" className="grid size-11 shrink-0 place-items-center rounded-full bg-emerald-700 text-white hover:bg-emerald-800 disabled:opacity-50">
            {sending ? <span className="size-4 animate-spin rounded-full border-2 border-white border-t-transparent" /> : <Send className="size-5" />}
          </button>
        </div>
      </form>
    </>
  );
}

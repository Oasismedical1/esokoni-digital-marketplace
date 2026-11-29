"use client";

import { ImagePlus, Star, Trash2 } from "lucide-react";
import { useRef, useState } from "react";

import { Alert } from "@/components/ui";
import { cn } from "@/lib/cn";
import { shrinkImage } from "@/lib/shrink-image";
import { ApiError, api } from "@/services/api";
import type { ListingPhoto } from "@/types/api";

/** Add, order and remove the advert's photos. The starred photo is the cover shown in results. */
export function PhotoManager({ reference, photos, onChange }: { reference: string; photos: ListingPhoto[]; onChange: (p: ListingPhoto[]) => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState<string>("");
  const [error, setError] = useState("");
  const base = `my/listings/${reference}/photos`;

  async function add(files: FileList) {
    setError("");
    let list = [...photos];
    const all = Array.from(files);
    for (let i = 0; i < all.length; i++) {
      setBusy(`Uploading photo ${i + 1} of ${all.length}…`);
      try {
        const body = new FormData();
        body.append("image", await shrinkImage(all[i]));
        const photo = await api.upload<ListingPhoto>(`${base}/`, body);
        list = [...list.map((p) => (photo.is_primary ? { ...p, is_primary: false } : p)), photo];
        onChange(list);
      } catch (err) {
        setError(err instanceof ApiError ? Object.values(err.fields)[0] || err.message : "A photo could not be uploaded.");
        break;
      }
    }
    setBusy("");
    if (input.current) input.current.value = "";
  }

  async function primary(id: number) {
    setBusy("Saving…");
    try {
      onChange(await api.post<ListingPhoto[]>(`${base}/${id}/primary/`));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not change the cover photo.");
    } finally {
      setBusy("");
    }
  }

  async function remove(id: number) {
    setBusy("Removing…");
    setError("");
    try {
      await api.delete(`${base}/${id}/`);
      const rest = photos.filter((p) => p.id !== id);
      if (rest.length && !rest.some((p) => p.is_primary)) rest[0] = { ...rest[0], is_primary: true };
      onChange(rest);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not remove the photo.");
    } finally {
      setBusy("");
    }
  }

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
        {photos.map((p) => (
          <figure key={p.id} className={cn("relative overflow-hidden rounded-card border-2 bg-surface", p.is_primary ? "border-emerald-600" : "border-transparent")}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={p.thumbnail || p.image} alt="" className="aspect-square w-full object-cover" />
            {p.is_primary && <span className="absolute left-2 top-2 rounded-full bg-emerald-700 px-2 py-0.5 text-xs font-semibold text-white">Cover</span>}
            <div className="absolute inset-x-2 bottom-2 flex justify-between">
              {!p.is_primary ? (
                <button suppressHydrationWarning type="button" onClick={() => void primary(p.id)} disabled={!!busy} aria-label="Make this the cover photo" className="grid size-8 place-items-center rounded-full bg-white/95 text-gold-700 shadow-card">
                  <Star className="size-4" />
                </button>
              ) : (
                <span />
              )}
              <button suppressHydrationWarning type="button" onClick={() => void remove(p.id)} disabled={!!busy} aria-label="Remove this photo" className="grid size-8 place-items-center rounded-full bg-white/95 text-danger shadow-card">
                <Trash2 className="size-4" />
              </button>
            </div>
          </figure>
        ))}
        <button
          suppressHydrationWarning
          type="button"
          onClick={() => input.current?.click()}
          disabled={!!busy}
          className="flex aspect-square flex-col items-center justify-center gap-2 rounded-card border-2 border-dashed border-navy-200 bg-white p-3 text-center text-sm font-semibold text-navy-800 hover:border-emerald-600 hover:bg-emerald-50"
        >
          <ImagePlus className="size-7 text-emerald-700" aria-hidden="true" />
          {photos.length ? "Add more photos" : "Add photos"}
        </button>
      </div>
      <input suppressHydrationWarning ref={input} type="file" accept="image/jpeg,image/png,image/webp" multiple className="hidden" onChange={(e) => e.target.files?.length && void add(e.target.files)} />
      {busy && <p className="text-sm font-semibold text-navy-800" role="status">{busy}</p>}
      {error && <Alert tone="danger">{error}</Alert>}
      <ul className="list-disc space-y-1 pl-5 text-sm text-muted">
        <li>Use daylight and show the whole item first, then close-ups and any faults.</li>
        <li>Tap the star to choose the cover photo buyers see in search results.</li>
        <li>Photos are made smaller before upload to save your data bundle.</li>
      </ul>
    </div>
  );
}

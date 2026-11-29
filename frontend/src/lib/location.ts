"use client";

import { useEffect, useState } from "react";

/** The visitor's chosen district, remembered in this browser only. */
const KEY = "esokoni:district";
const EVENT = "esokoni:district-changed";

export type Place = { slug: string; name: string } | null;

export function readPlace(): Place {
  try {
    const raw = window.localStorage.getItem(KEY);
    return raw ? (JSON.parse(raw) as Place) : null;
  } catch {
    return null;
  }
}

export function savePlace(place: Place) {
  try {
    if (place) window.localStorage.setItem(KEY, JSON.stringify(place));
    else window.localStorage.removeItem(KEY);
  } catch {
    /* private browsing: keep it for this page only */
  }
  window.dispatchEvent(new CustomEvent(EVENT, { detail: place }));
}

export function usePlace(): [Place, (p: Place) => void] {
  const [place, setPlace] = useState<Place>(null);
  useEffect(() => {
    setPlace(readPlace());
    const on = (e: Event) => setPlace((e as CustomEvent<Place>).detail);
    window.addEventListener(EVENT, on);
    return () => window.removeEventListener(EVENT, on);
  }, []);
  return [place, savePlace];
}

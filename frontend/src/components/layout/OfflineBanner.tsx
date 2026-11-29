"use client";

import { WifiOff } from "lucide-react";
import { useEffect, useState } from "react";

/** A clear note when the phone loses its connection, instead of buttons that seem to do nothing. */
export function OfflineBanner() {
  const [offline, setOffline] = useState(false);
  useEffect(() => {
    const update = () => setOffline(!navigator.onLine);
    update();
    window.addEventListener("online", update);
    window.addEventListener("offline", update);
    return () => {
      window.removeEventListener("online", update);
      window.removeEventListener("offline", update);
    };
  }, []);
  if (!offline) return null;
  return (
    <div role="status" className="sticky top-0 z-[60] flex items-center justify-center gap-2 bg-gold-500 px-4 py-2 text-sm font-semibold text-navy-900">
      <WifiOff className="size-4" aria-hidden="true" /> You are offline. We will continue when your connection returns.
    </div>
  );
}

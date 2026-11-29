"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Lock } from "lucide-react";
import { useState } from "react";

import { Alert, Card, Skeleton } from "@/components/ui";
import { useSession } from "@/hooks/useSession";
import { ApiError, api } from "@/services/api";

type Cell = { available: boolean; enabled: boolean; locked: boolean };
type Row = { category: string; label: string; channels: Record<string, Cell> };
type Prefs = { preferences: Row[]; note: string };

const CHANNELS: [string, string][] = [
  ["in_app", "On ESOKONI"],
  ["email", "E-mail"],
  ["sms", "SMS"],
  ["whatsapp", "WhatsApp"],
  ["push", "Phone app"],
];

/** Which messages arrive by which route. Security and payment messages cannot be switched off. */
export function NotificationSettings() {
  const { user } = useSession();
  const qc = useQueryClient();
  const key = ["comms-prefs", user?.id];
  const { data, isLoading } = useQuery({ queryKey: key, enabled: Boolean(user), queryFn: () => api.get<Prefs>("communications/preferences/") });
  const [error, setError] = useState("");

  if (isLoading || !data) return <Skeleton className="h-80" />;
  const shown = CHANNELS.filter(([ch]) => data.preferences.some((r) => r.channels[ch]?.available));

  async function toggle(cat: string, ch: string, on: boolean) {
    setError("");
    try {
      const fresh = await api.patch<Prefs>("communications/preferences/", { preferences: { [cat]: { [ch]: on } } });
      qc.setQueryData(key, fresh);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save that change.");
    }
  }

  return (
    <div className="space-y-4">
      <Card className="overflow-x-auto">
        <table className="w-full min-w-[34rem] text-sm">
          <thead>
            <tr className="border-b border-line bg-surface text-left">
              <th scope="col" className="px-4 py-3 font-semibold text-navy-800">Tell me about</th>
              {shown.map(([ch, label]) => (
                <th key={ch} scope="col" className="px-3 py-3 text-center font-semibold text-navy-800">{label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.preferences.map((r) => (
              <tr key={r.category} className="border-b border-line last:border-0">
                <th scope="row" className="px-4 py-3 text-left font-medium text-ink">{r.label}</th>
                {shown.map(([ch, label]) => {
                  const c = r.channels[ch];
                  return (
                    <td key={ch} className="px-3 py-3 text-center">
                      {!c?.available ? (
                        <span className="text-muted" aria-label="Not available">-</span>
                      ) : c.locked ? (
                        <span className="inline-flex items-center gap-1 text-xs font-semibold text-muted" title="Always sent">
                          <Lock className="size-3.5" aria-hidden="true" /> Always
                        </span>
                      ) : (
                        <input
                          suppressHydrationWarning
                          type="checkbox"
                          checked={c.enabled}
                          onChange={(e) => void toggle(r.category, ch, e.target.checked)}
                          aria-label={`${r.label} by ${label}`}
                          className="size-5 accent-emerald-700"
                        />
                      )}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
      {error && <Alert tone="danger">{error}</Alert>}
      <p className="text-sm text-muted">{data.note}</p>
    </div>
  );
}

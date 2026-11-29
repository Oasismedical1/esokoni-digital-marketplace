"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, UserX } from "lucide-react";
import { useState } from "react";

import { Alert, Button, Card, Field, Textarea } from "@/components/ui";
import { useSession } from "@/hooks/useSession";
import { ApiError, api } from "@/services/api";
import { timeAgo } from "@/utils/format";

type Blocked = { user_id: number; name: string; blocked_at: string };
type DataRequest = { id: number; kind: string; status: string; response: string; created_at?: string };

export function PrivacySettings() {
  const { user } = useSession();
  const qc = useQueryClient();
  const blocked = useQuery({ queryKey: ["blocked", user?.id], enabled: Boolean(user), queryFn: () => api.get<Blocked[]>("buyers/blocked/") });
  const requests = useQuery({ queryKey: ["privacy-requests", user?.id], enabled: Boolean(user), queryFn: () => api.get<DataRequest[]>("privacy/requests/") });
  const [downloading, setDownloading] = useState(false);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");
  const openDeletion = requests.data?.find((r) => r.kind === "deletion" && ["open", "in_progress"].includes(r.status));

  async function download() {
    setDownloading(true);
    try {
      const data = await api.get<unknown>("privacy/export/");
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `esokoni-my-data-${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
      URL.revokeObjectURL(a.href);
    } finally {
      setDownloading(false);
    }
  }

  async function requestDeletion(e: React.FormEvent) {
    e.preventDefault();
    if (!window.confirm("Ask ESOKONI to delete your account and personal data? Our team will contact you to confirm.")) return;
    setBusy(true);
    setError("");
    try {
      await api.post("privacy/requests/", { kind: "deletion", details: reason });
      setMsg("Request received. Our team will confirm with you within the time set by Uganda's data protection law.");
      void qc.invalidateQueries({ queryKey: ["privacy-requests"] });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not send the request.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-5">
      <Card className="p-5">
        <h2 className="font-bold text-navy-800">Your data</h2>
        <p className="mt-1 text-sm text-muted">Download a copy of everything ESOKONI holds about you: profile, adverts, enquiries, saved items and consents.</p>
        <Button type="button" variant="outline" className="mt-3" loading={downloading} onClick={() => void download()} icon={<Download className="size-4" />}>
          Download my data
        </Button>
      </Card>

      <Card className="p-5">
        <h2 className="flex items-center gap-2 font-bold text-navy-800">
          <UserX className="size-5 text-muted" aria-hidden="true" /> Blocked people
        </h2>
        {blocked.data && blocked.data.length > 0 ? (
          <ul className="mt-3 divide-y divide-line">
            {blocked.data.map((b) => (
              <li key={b.user_id} className="flex items-center justify-between py-2.5 text-sm">
                <span>
                  <span className="font-semibold text-navy-800">{b.name}</span>
                  <span className="text-muted"> · blocked {timeAgo(b.blocked_at)}</span>
                </span>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={async () => {
                    await api.delete(`buyers/blocked/${b.user_id}/`).catch(() => undefined);
                    void qc.invalidateQueries({ queryKey: ["blocked"] });
                  }}
                >
                  Unblock
                </Button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-2 text-sm text-muted">You have not blocked anyone. You can block someone from a conversation.</p>
        )}
      </Card>

      <div className="rounded-card border border-danger/30 bg-white p-5 shadow-card">
        <h2 className="font-bold text-danger">Delete my account</h2>
        {openDeletion ? (
          <Alert className="mt-3">Your deletion request is being handled ({openDeletion.status.replace("_", " ")}). Our team will contact you.</Alert>
        ) : msg ? (
          <Alert tone="success" className="mt-3">{msg}</Alert>
        ) : (
          <form onSubmit={requestDeletion} className="mt-3 space-y-3">
            <p className="text-sm text-muted">
              Your adverts are taken down and personal details removed. Records the law requires us to keep (such as payments) are kept for the legal period, then deleted.
            </p>
            <Field label="Reason (optional)" htmlFor="del-reason">
              <Textarea id="del-reason" value={reason} onChange={(e) => setReason(e.target.value)} maxLength={1000} className="min-h-20" />
            </Field>
            {error && <Alert tone="danger">{error}</Alert>}
            <Button type="submit" variant="danger" loading={busy}>Request account deletion</Button>
          </form>
        )}
      </div>
    </div>
  );
}

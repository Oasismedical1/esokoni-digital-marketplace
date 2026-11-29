"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { FileText, Trash2, Upload } from "lucide-react";
import { useRef, useState } from "react";

import { Alert, Badge, Button, Card, Select } from "@/components/ui";
import { ApiError, api } from "@/services/api";
import { timeAgo } from "@/utils/format";

import { BUSINESS_STATUS, type Business } from "./types";

type Doc = { id: number; doc_type: string; original_name: string; size: number; created_at: string; download_url: string | null };
type History = { from_status: string; to_status: string; reason: string; created_at: string };

const DOC_TYPES: [string, string][] = [
  ["registration", "Certificate of registration"],
  ["licence", "Trading licence"],
  ["tin", "TIN / tax document"],
  ["id", "Owner's ID"],
  ["authorisation", "Agency / dealership authorisation"],
  ["other", "Other"],
];

/** Upload papers and ask ESOKONI to verify the business. Documents stay private. */
export function BusinessVerification({ business, onChange }: { business: Business; onChange: () => void }) {
  const qc = useQueryClient();
  const docs = useQuery({ queryKey: ["business-docs", business.id], queryFn: () => api.get<Doc[]>(`businesses/${business.id}/documents/`) });
  const history = useQuery({ queryKey: ["business-history", business.id], queryFn: () => api.get<History[]>(`businesses/${business.id}/verification-history/`) });
  const [type, setType] = useState("registration");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const file = useRef<HTMLInputElement>(null);
  const st = BUSINESS_STATUS[business.status];
  const canSubmit = ["draft", "rejected", "needs_documents"].includes(business.status);

  async function upload(f: File) {
    setBusy("upload");
    setError("");
    try {
      const body = new FormData();
      body.append("file", f);
      body.append("doc_type", type);
      await api.upload(`businesses/${business.id}/documents/`, body);
      void qc.invalidateQueries({ queryKey: ["business-docs", business.id] });
    } catch (err) {
      setError(err instanceof ApiError ? Object.values(err.fields)[0] || err.message : "Upload failed.");
    } finally {
      setBusy("");
      if (file.current) file.current.value = "";
    }
  }

  async function submit() {
    setBusy("submit");
    setError("");
    try {
      await api.post(`businesses/${business.id}/submit-verification/`);
      onChange();
      void qc.invalidateQueries({ queryKey: ["business-history", business.id] });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not submit.");
    } finally {
      setBusy("");
    }
  }

  return (
    <div className="space-y-5">
      <Card className="p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-sm text-muted">Status</p>
            <Badge tone={st.tone}>{st.label}</Badge>
          </div>
          {canSubmit && (
            <Button onClick={() => void submit()} loading={busy === "submit"} disabled={!docs.data?.length}>
              {business.status === "draft" ? "Ask ESOKONI to verify" : "Send again for verification"}
            </Button>
          )}
        </div>
        {business.rejection_reason && ["rejected", "needs_documents"].includes(business.status) && (
          <Alert tone="warning" className="mt-3" title="Message from ESOKONI">{business.rejection_reason}</Alert>
        )}
        <p className="mt-3 text-sm text-muted">
          Verified businesses get a green badge, appear in the business directory and can buy Spotlight placement. We check your registration papers; it usually takes 1-3 working days.
        </p>
      </Card>

      <Card className="p-5">
        <h2 className="font-bold text-navy-800">Documents (private)</h2>
        <ul className="mt-3 divide-y divide-line">
          {(docs.data ?? []).map((d) => (
            <li key={d.id} className="flex items-center gap-3 py-2.5 text-sm">
              <FileText className="size-5 shrink-0 text-muted" aria-hidden="true" />
              <span className="min-w-0 flex-1">
                <span className="block truncate font-semibold text-navy-800">{DOC_TYPES.find(([v]) => v === d.doc_type)?.[1] ?? d.doc_type}</span>
                <span className="block truncate text-muted">{d.original_name} · {Math.round(d.size / 1024)} KB · {timeAgo(d.created_at)}</span>
              </span>
              <button
                suppressHydrationWarning
                type="button"
                aria-label={`Delete ${d.original_name}`}
                onClick={async () => {
                  if (!window.confirm("Delete this document?")) return;
                  await api.delete(`businesses/${business.id}/documents/${d.id}/`).catch(() => undefined);
                  void qc.invalidateQueries({ queryKey: ["business-docs", business.id] });
                }}
                className="grid size-8 place-items-center rounded-control text-muted hover:text-danger"
              >
                <Trash2 className="size-4" />
              </button>
            </li>
          ))}
          {!docs.data?.length && <li className="py-2 text-sm text-muted">No documents yet.</li>}
        </ul>
        <div className="mt-4 flex flex-wrap items-end gap-2 border-t border-line pt-4">
          <label className="text-sm">
            <span className="mb-1 block font-medium text-navy-800">Document type</span>
            <Select value={type} onChange={(e) => setType(e.target.value)}>
              {DOC_TYPES.map(([v, l]) => (
                <option key={v} value={v}>{l}</option>
              ))}
            </Select>
          </label>
          <input suppressHydrationWarning ref={file} type="file" accept="application/pdf,image/jpeg,image/png" className="hidden" onChange={(e) => e.target.files?.[0] && void upload(e.target.files[0])} />
          <Button variant="outline" onClick={() => file.current?.click()} loading={busy === "upload"} icon={<Upload className="size-4" />}>Upload (PDF or photo)</Button>
        </div>
        {error && <Alert tone="danger" className="mt-3">{error}</Alert>}
      </Card>

      {history.data && history.data.length > 0 && (
        <Card className="p-5">
          <h2 className="font-bold text-navy-800">History</h2>
          <ol className="mt-3 space-y-2 text-sm">
            {history.data.map((h, i) => (
              <li key={i}>
                <span className="font-semibold text-navy-800">{BUSINESS_STATUS[h.to_status as keyof typeof BUSINESS_STATUS]?.label ?? h.to_status}</span>
                <span className="text-muted"> · {timeAgo(h.created_at)}</span>
                {h.reason && <p className="text-ink">{h.reason}</p>}
              </li>
            ))}
          </ol>
        </Card>
      )}
    </div>
  );
}

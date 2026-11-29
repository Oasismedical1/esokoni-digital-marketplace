"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { UserPlus } from "lucide-react";
import { useState } from "react";

import { Alert, Badge, Button, Card, Field, Input, Select } from "@/components/ui";
import { useSession } from "@/hooks/useSession";
import { ApiError, api } from "@/services/api";

import { ROLES } from "./types";

type Member = { id: number; user: number; user_email: string; user_name: string; role: string; status: string; created_at: string };
const ROLE_NAME: Record<string, string> = { owner: "Owner", admin: "Business admin", manager: "Manager", listing_manager: "Listing manager", viewer: "Viewer" };

/** Staff who can work on the business, each with their own ESOKONI sign-in. */
export function BusinessTeam({ businessId, canManage, isOwner }: { businessId: number; canManage: boolean; isOwner: boolean }) {
  const { user } = useSession();
  const qc = useQueryClient();
  const key = ["business-members", businessId];
  const { data } = useQuery({ queryKey: key, queryFn: () => api.get<Member[]>(`businesses/${businessId}/members/`) });
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("listing_manager");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");
  const refresh = () => qc.invalidateQueries({ queryKey: key });
  const members = (data ?? []).filter((m) => m.status !== "removed");

  async function add(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setMsg("");
    try {
      await api.post(`businesses/${businessId}/members/`, { email: email.trim().toLowerCase(), role });
      setEmail("");
      setMsg("Added. They will see the business in their dashboard.");
      void refresh();
    } catch (err) {
      setError(err instanceof ApiError ? Object.values(err.fields)[0] || err.message : "Could not add this person.");
    } finally {
      setBusy(false);
    }
  }

  async function change(m: Member, patch: { role?: string; status?: string } | null) {
    setError("");
    try {
      if (patch) await api.patch(`businesses/${businessId}/members/${m.id}/`, patch);
      else if (window.confirm(`Remove ${m.user_name || m.user_email} from the business?`)) await api.delete(`businesses/${businessId}/members/${m.id}/`);
      void refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "That change was not allowed.");
    }
  }

  return (
    <div className="space-y-5">
      <Card className="divide-y divide-line">
        {members.map((m) => {
          const editable = canManage && m.role !== "owner" && m.user !== user?.id && (isOwner || m.role !== "admin");
          return (
            <div key={m.id} className="flex flex-wrap items-center gap-3 p-4">
              <div className="min-w-0 flex-1">
                <p className="font-semibold text-navy-800">{m.user_name || m.user_email}</p>
                <p className="truncate text-sm text-muted">{m.user_email}</p>
              </div>
              {m.status === "suspended" && <Badge tone="danger">Suspended</Badge>}
              {editable ? (
                <>
                  <select
                    suppressHydrationWarning
                    value={m.role}
                    onChange={(e) => void change(m, { role: e.target.value })}
                    aria-label={`Role of ${m.user_email}`}
                    className="h-9 rounded-control border border-line bg-white px-2 text-sm"
                  >
                    {ROLES.filter(([v]) => isOwner || v !== "admin").map(([v]) => (
                      <option key={v} value={v}>{ROLE_NAME[v]}</option>
                    ))}
                  </select>
                  <Button size="sm" variant="ghost" onClick={() => void change(m, { status: m.status === "suspended" ? "active" : "suspended" })}>
                    {m.status === "suspended" ? "Restore" : "Suspend"}
                  </Button>
                  <Button size="sm" variant="ghost" onClick={() => void change(m, null)}>Remove</Button>
                </>
              ) : (
                <Badge tone={m.role === "owner" ? "navy" : "neutral"}>{ROLE_NAME[m.role] ?? m.role}</Badge>
              )}
            </div>
          );
        })}
      </Card>
      {error && <Alert tone="danger">{error}</Alert>}

      {canManage && (
        <Card className="p-5">
          <h2 className="flex items-center gap-2 font-bold text-navy-800">
            <UserPlus className="size-5 text-emerald-700" aria-hidden="true" /> Add a staff member
          </h2>
          <p className="mt-1 text-sm text-muted">They need their own ESOKONI account first. No shared passwords.</p>
          <form onSubmit={add} className="mt-4 grid gap-3 sm:grid-cols-[1fr_16rem_auto] sm:items-end">
            <Field label="Their e-mail" htmlFor="m-email">
              <Input id="m-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
            </Field>
            <Field label="Role" htmlFor="m-role">
              <Select id="m-role" value={role} onChange={(e) => setRole(e.target.value)}>
                {ROLES.filter(([v]) => isOwner || v !== "admin").map(([v, l]) => (
                  <option key={v} value={v}>{l}</option>
                ))}
              </Select>
            </Field>
            <Button type="submit" loading={busy}>Add</Button>
          </form>
          {msg && <p className="mt-3 text-sm text-emerald-700">{msg}</p>}
        </Card>
      )}
    </div>
  );
}

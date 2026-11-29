"use client";

import { useQueryClient } from "@tanstack/react-query";
import { Clock, Printer, XCircle } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";

import { Fireworks } from "@/components/brand/Fireworks";
import { receiptUrl, type Invoice } from "@/components/billing/types";
import { BrandLoader } from "@/components/brand/BrandLoader";
import { Alert, Button, ButtonLink, Card } from "@/components/ui";
import { ApiError, api } from "@/services/api";

/**
 * Pesapal sends the customer back here. The address says nothing we trust: we ask Django,
 * which asks Pesapal directly, whether the money really arrived.
 */
function Result() {
  const params = useSearchParams();
  const qc = useQueryClient();
  const number = params.get("invoice") ?? "";
  const [inv, setInv] = useState<Invoice | null>(null);
  const [tries, setTries] = useState(0);
  const [error, setError] = useState("");
  const [checking, setChecking] = useState(true);

  const check = useCallback(async () => {
    if (!number) return;
    setChecking(true);
    setError("");
    try {
      const res = await api.post<Invoice>(`billing/invoices/${number}/check/`);
      setInv(res);
      if (res.status === "paid") {
        void qc.invalidateQueries({ queryKey: ["my-package"] });
        void qc.invalidateQueries({ queryKey: ["unread-notifications"] });
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not check the payment.");
    } finally {
      setChecking(false);
      setTries((t) => t + 1);
    }
  }, [number, qc]);

  useEffect(() => {
    void check();
  }, [check]);

  // Mobile money can take a minute: check again a few times while it is still unpaid
  useEffect(() => {
    if (!inv || inv.status !== "unpaid" || tries >= 4) return;
    const t = window.setTimeout(() => void check(), 8000);
    return () => window.clearTimeout(t);
  }, [inv, tries, check]);

  if (!number) return <Alert tone="danger">No invoice given.</Alert>;
  if (checking && !inv) return <BrandLoader label="Confirming your payment with Pesapal" className="py-16" />;

  return (
    <Card className="mx-auto max-w-lg space-y-4 p-8 text-center">
      {inv?.status === "paid" ? (
        <>
          <Fireworks />
          <p className="text-4xl" aria-hidden="true">🎉</p>
          <h1 className="text-2xl font-extrabold text-navy-800">Payment received</h1>
          <p className="text-muted">{inv.description} is now active. A receipt was sent to your notifications.</p>
          {inv.receipt && (
            <a href={receiptUrl(inv.receipt.number)} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-2 font-semibold text-emerald-700 hover:underline">
              <Printer className="size-4" aria-hidden="true" /> Print receipt
            </a>
          )}
          <div className="grid gap-2 sm:grid-cols-2">
            <ButtonLink href="/dashboard/billing">Plans & billing</ButtonLink>
            <ButtonLink href="/post-advertisement" variant="outline">Post an advert</ButtonLink>
          </div>
        </>
      ) : inv?.status === "unpaid" ? (
        <>
          <Clock className="mx-auto size-12 text-gold-600" aria-hidden="true" />
          <h1 className="text-2xl font-extrabold text-navy-800">Waiting for the payment</h1>
          <p className="text-muted">
            If you approved the mobile money prompt, it can take a minute. {tries < 4 ? "We are checking again…" : "Press Check again, or pay once more if the prompt failed."}
          </p>
          {error && <Alert tone="danger">{error}</Alert>}
          <div className="grid gap-2 sm:grid-cols-2">
            <Button onClick={() => void check()} loading={checking}>Check again</Button>
            <ButtonLink href={`/billing/checkout?invoice=${number}`} variant="outline">Try paying again</ButtonLink>
          </div>
        </>
      ) : (
        <>
          <XCircle className="mx-auto size-12 text-danger" aria-hidden="true" />
          <h1 className="text-2xl font-extrabold text-navy-800">Payment not completed</h1>
          <p className="text-muted">{error || `This invoice is ${inv?.status_display?.toLowerCase() ?? "not paid"}. No money was taken for it.`}</p>
          <Link href="/dashboard/billing" className="font-semibold text-emerald-700 hover:underline">Back to Plans & billing</Link>
        </>
      )}
    </Card>
  );
}

export default function PaymentResultPage() {
  return (
    <Suspense fallback={<BrandLoader className="py-16" showLabel={false} />}>
      <Result />
    </Suspense>
  );
}

"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";

import { InvoicePay } from "@/components/billing/InvoicePay";
import type { Invoice } from "@/components/billing/types";
import type { Business } from "@/components/business/types";
import { Alert, Button, Card, Select, Skeleton } from "@/components/ui";
import { ApiError, api } from "@/services/api";

function Checkout() {
  const params = useSearchParams();
  const router = useRouter();
  const invoice = params.get("invoice");
  const plan = params.get("plan");
  const forBusiness = params.get("for") === "business";
  const [business, setBusiness] = useState(params.get("business") ?? "");
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const started = useRef(false);
  const mine = useQuery({ queryKey: ["my-businesses"], enabled: forBusiness && !business, queryFn: () => api.get<Business[]>("businesses/my/") });
  const manageable = (mine.data ?? []).filter((b) => ["owner", "admin"].includes(b.my_role ?? "owner"));

  useEffect(() => {
    if (invoice || !plan || started.current || (forBusiness && !business)) return;
    started.current = true;
    api
      .post<Invoice & { detail?: string }>("billing/subscribe/", { plan, business: business ? business : undefined })
      .then((res) => {
        if (res.number) router.replace(`/billing/checkout?invoice=${res.number}`);
        else setNote(res.detail ?? "Done.");
      })
      .catch((err) => setError(err instanceof ApiError ? Object.values(err.fields)[0] || err.message : "Could not start the purchase."));
  }, [invoice, plan, business, forBusiness, router]);

  return (
    <>
      <h1 className="mb-6 text-center text-2xl font-extrabold text-navy-800">Checkout</h1>
      {invoice ? (
        <InvoicePay number={invoice} />
      ) : forBusiness && !business ? (
        <Card className="mx-auto max-w-md space-y-3 p-5">
          <p className="font-semibold text-navy-800">Which business is this package for?</p>
          {mine.isLoading ? (
            <Skeleton className="h-11" />
          ) : manageable.length ? (
            <BusinessPick options={manageable} onPick={setBusiness} />
          ) : (
            <Alert>
              Only the owner or a business admin can buy a business package. <Link href="/dashboard/business/new" className="font-semibold underline">Create a business</Link>
            </Alert>
          )}
        </Card>
      ) : error ? (
        <Alert tone="danger" className="mx-auto max-w-xl">{error}</Alert>
      ) : note ? (
        <Alert className="mx-auto max-w-xl">{note}</Alert>
      ) : (
        <Skeleton className="mx-auto h-64 max-w-xl" />
      )}
    </>
  );
}

function BusinessPick({ options, onPick }: { options: Business[]; onPick: (id: string) => void }) {
  const [v, setV] = useState(String(options[0].id));
  return (
    <div className="flex gap-2">
      <Select value={v} onChange={(e) => setV(e.target.value)} aria-label="Business">
        {options.map((b) => (
          <option key={b.id} value={b.id}>{b.name}</option>
        ))}
      </Select>
      <Button onClick={() => onPick(v)}>Continue</Button>
    </div>
  );
}

export default function CheckoutPage() {
  return (
    <Suspense fallback={<Skeleton className="mx-auto h-64 max-w-xl" />}>
      <Checkout />
    </Suspense>
  );
}

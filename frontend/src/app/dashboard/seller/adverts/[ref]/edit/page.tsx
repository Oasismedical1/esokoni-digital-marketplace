"use client";

import { useQuery } from "@tanstack/react-query";
import { useParams } from "next/navigation";

import { PageTitle } from "@/components/dashboard/DashboardShell";
import { OrderSettingsCard } from "@/components/orders/OrderSettingsCard";
import { AdvertForm } from "@/components/seller/AdvertForm";
import type { OwnerListing } from "@/components/seller/types";
import { Alert, Skeleton } from "@/components/ui";
import { api } from "@/services/api";

export default function EditAdvertPage() {
  const { ref } = useParams<{ ref: string }>();
  const { data, isLoading, error } = useQuery({ queryKey: ["my-listing", ref], queryFn: () => api.get<OwnerListing>(`my/listings/${ref}/`), staleTime: 0 });

  if (isLoading) return <Skeleton className="h-96" />;
  if (error || !data) return <Alert tone="danger">This advert could not be found among your adverts.</Alert>;
  if (["suspended", "sold", "archived"].includes(data.status)) {
    return <Alert>A {data.status_display.toLowerCase()} advert cannot be edited.</Alert>;
  }
  return (
    <>
      <PageTitle title="Edit advert" text={`${data.public_reference} · ${data.status_display}`} />
      <AdvertForm existing={data} />
      <OrderSettingsCard reference={data.public_reference} />
    </>
  );
}

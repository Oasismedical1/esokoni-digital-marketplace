"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";

import { BusinessForm } from "@/components/business/BusinessForm";
import { PageTitle } from "@/components/dashboard/DashboardShell";

export default function NewBusiness() {
  const router = useRouter();
  const qc = useQueryClient();
  return (
    <>
      <PageTitle title="Create a business" text="You can add the logo, banner, staff and verification papers next." />
      <BusinessForm
        onSaved={(b) => {
          void qc.invalidateQueries({ queryKey: ["my-businesses"] });
          void qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
          router.replace(`/dashboard/business/${b.id}?tab=profile&created=1`);
        }}
      />
    </>
  );
}

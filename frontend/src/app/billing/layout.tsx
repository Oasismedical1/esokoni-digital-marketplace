"use client";

import { BrandLoader } from "@/components/brand/BrandLoader";
import { useRequireUser } from "@/components/dashboard/DashboardShell";
import { Container } from "@/components/ui";

export default function BillingLayout({ children }: { children: React.ReactNode }) {
  const user = useRequireUser();
  if (!user) return <BrandLoader className="min-h-[60dvh]" showLabel={false} />;
  return <Container className="py-8 pb-28 md:pb-12">{children}</Container>;
}

"use client";

import { BrandLoader } from "@/components/brand/BrandLoader";
import { useRequireUser } from "@/components/dashboard/DashboardShell";
import { AdvertForm } from "@/components/seller/AdvertForm";
import { Container } from "@/components/ui";

export default function PostAdvertPage() {
  const user = useRequireUser();
  if (!user) return <BrandLoader className="min-h-[60dvh]" showLabel={false} />;
  return (
    <Container className="py-6 pb-28 md:pb-12">
      <div className="mx-auto mb-6 max-w-3xl">
        <h1 className="text-2xl font-extrabold text-navy-800 sm:text-3xl">Post an advert</h1>
        <p className="mt-1 text-muted">Free to post. Your advert is saved as a draft as you go, so nothing is lost.</p>
      </div>
      <AdvertForm />
    </Container>
  );
}

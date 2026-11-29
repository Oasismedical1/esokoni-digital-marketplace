import type { Metadata } from "next";
import { Suspense } from "react";

import { BrandLoader } from "@/components/brand/BrandLoader";
import { AuthShell } from "@/components/auth/AuthShell";
import { VerifyFlow } from "@/components/auth/VerifyFlow";

export const metadata: Metadata = { title: "Confirm your account" };

export default function VerifyPage() {
  return (
    <AuthShell title="Confirm your account" subtitle="Confirmed contacts build trust with buyers and protect your account.">
      <Suspense fallback={<BrandLoader className="py-10" />}>
        <VerifyFlow />
      </Suspense>
    </AuthShell>
  );
}

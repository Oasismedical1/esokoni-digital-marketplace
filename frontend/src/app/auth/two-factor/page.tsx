import type { Metadata } from "next";
import { Suspense } from "react";

import { BrandLoader } from "@/components/brand/BrandLoader";
import { AuthShell } from "@/components/auth/AuthShell";
import { TwoFactorFlow } from "@/components/auth/TwoFactorFlow";

export const metadata: Metadata = { title: "Confirm it is you" };

export default function TwoFactorPage() {
  return (
    <AuthShell title="Confirm it is you" subtitle="Staff accounts use a second step to keep ESOKONI safe.">
      <Suspense fallback={<BrandLoader className="py-10" />}>
        <TwoFactorFlow />
      </Suspense>
    </AuthShell>
  );
}

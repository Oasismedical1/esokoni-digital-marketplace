import type { Metadata } from "next";
import { Suspense } from "react";

import { BrandLoader } from "@/components/brand/BrandLoader";
import { AuthShell } from "@/components/auth/AuthShell";
import { RegisterForm } from "@/components/auth/RegisterForm";

export const metadata: Metadata = { title: "Create an account" };

export default function RegisterPage() {
  return (
    <AuthShell title="Join ESOKONI" subtitle="Free to join. It takes about a minute." wide>
      <Suspense fallback={<BrandLoader className="py-10" />}>
        <RegisterForm />
      </Suspense>
    </AuthShell>
  );
}

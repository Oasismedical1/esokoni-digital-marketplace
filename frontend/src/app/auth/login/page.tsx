import type { Metadata } from "next";
import { Suspense } from "react";

import { BrandLoader } from "@/components/brand/BrandLoader";
import { AuthShell } from "@/components/auth/AuthShell";
import { LoginForm } from "@/components/auth/LoginForm";

export const metadata: Metadata = { title: "Sign in" };

export default function LoginPage() {
  return (
    <AuthShell title="Welcome back" subtitle="Sign in to message sellers, save adverts and manage your own adverts.">
      <Suspense fallback={<BrandLoader className="py-10" />}>
        <LoginForm />
      </Suspense>
    </AuthShell>
  );
}

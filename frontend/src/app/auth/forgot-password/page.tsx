import type { Metadata } from "next";

import { AuthShell } from "@/components/auth/AuthShell";
import { ResetFlow } from "@/components/auth/ResetFlow";

export const metadata: Metadata = { title: "Reset your password" };

export default function ForgotPasswordPage() {
  return (
    <AuthShell title="Reset your password" subtitle="We send a 6-digit code to confirm it is you. You will be signed out on other devices.">
      <ResetFlow />
    </AuthShell>
  );
}

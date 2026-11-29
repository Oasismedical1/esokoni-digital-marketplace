"use client";

import { Bell, Lock, ShieldCheck, UserRound } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense } from "react";

import { PageTitle } from "@/components/dashboard/DashboardShell";
import { NotificationSettings } from "@/components/settings/NotificationSettings";
import { PrivacySettings } from "@/components/settings/PrivacySettings";
import { ProfileForm } from "@/components/settings/ProfileForm";
import { SecuritySettings } from "@/components/settings/SecuritySettings";
import { Skeleton } from "@/components/ui";
import { cn } from "@/lib/cn";

const TABS = [
  { id: "profile", label: "Profile", icon: UserRound },
  { id: "security", label: "Sign-in & security", icon: Lock },
  { id: "notifications", label: "Notifications", icon: Bell },
  { id: "privacy", label: "Privacy", icon: ShieldCheck },
] as const;

function Settings() {
  const params = useSearchParams();
  const router = useRouter();
  const tab = TABS.find((t) => t.id === params.get("tab"))?.id ?? "profile";
  return (
    <>
      <PageTitle title="Account settings" />
      <div role="tablist" className="mb-5 flex gap-1 overflow-x-auto rounded-control bg-surface p-1">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button
            suppressHydrationWarning
            key={id}
            type="button"
            role="tab"
            aria-selected={tab === id}
            onClick={() => router.replace(`/settings?tab=${id}`, { scroll: false })}
            className={cn(
              "flex shrink-0 items-center gap-2 rounded-[8px] px-3 py-2 text-sm font-semibold",
              tab === id ? "bg-white text-navy-800 shadow-card" : "text-muted hover:text-navy-800",
            )}
          >
            <Icon className="size-4" aria-hidden="true" />
            {label}
          </button>
        ))}
      </div>
      {tab === "profile" && <ProfileForm />}
      {tab === "security" && <SecuritySettings />}
      {tab === "notifications" && <NotificationSettings />}
      {tab === "privacy" && <PrivacySettings />}
    </>
  );
}

export default function SettingsPage() {
  return (
    <Suspense fallback={<Skeleton className="h-96" />}>
      <Settings />
    </Suspense>
  );
}

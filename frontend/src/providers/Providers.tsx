"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";

import type { User } from "@/types/api";

import { SessionProvider } from "./SessionProvider";

export function Providers({ children, initialUser }: { children: ReactNode; initialUser: User | null }) {
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 30_000,
            refetchOnWindowFocus: false,
            retry: (count, error: unknown) => {
              const status = (error as { status?: number })?.status ?? 0;
              return status >= 500 && count < 2; // never retry 4xx (permission, validation, not found)
            },
          },
        },
      }),
  );
  return (
    <QueryClientProvider client={client}>
      <SessionProvider initialUser={initialUser}>{children}</SessionProvider>
    </QueryClientProvider>
  );
}

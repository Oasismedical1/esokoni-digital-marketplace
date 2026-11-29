"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { authService } from "@/services/auth";
import type { User } from "@/types/api";

type SessionValue = {
  user: User | null;
  ready: boolean;
  signIn: (email: string, password: string) => Promise<User>;
  signOut: () => Promise<void>;
  reload: () => Promise<User | null>;
};

const SessionContext = createContext<SessionValue | null>(null);

/**
 * Who is signed in, asked from the browser (/api/session/me), which also renews the
 * 15-minute sign-in when needed. `ready` is false until the first answer arrives.
 */
export function SessionProvider({ initialUser, children }: { initialUser: User | null; children: ReactNode }) {
  const [user, setUser] = useState<User | null>(initialUser);
  const [ready, setReady] = useState(false);
  const router = useRouter();
  const queryClient = useQueryClient();

  const reload = useCallback(async () => {
    const me = await authService.me().catch(() => null);
    setUser(me);
    setReady(true);
    return me;
  }, []);

  useEffect(() => {
    let alive = true;
    authService
      .me()
      .then((me) => {
        if (!alive) return;
        setUser(me);
        setReady(true);
      })
      .catch(() => alive && setReady(true));
    const renew = window.setInterval(() => void authService.me(), 10 * 60 * 1000); // keep the session alive
    const onSignedOut = () => {
      void authService.me().then((me) => {
        if (!me) {
          setUser(null);
          queryClient.clear();
        }
      });
    };
    window.addEventListener("esokoni:signed-out", onSignedOut);
    return () => {
      alive = false;
      window.clearInterval(renew);
      window.removeEventListener("esokoni:signed-out", onSignedOut);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const signIn = useCallback(
    async (email: string, password: string) => {
      const res = await authService.login(email, password);
      setUser(res.user);
      queryClient.clear();
      router.refresh();
      return res.user;
    },
    [queryClient, router],
  );

  const signOut = useCallback(async () => {
    await authService.logout();
    setUser(null);
    queryClient.clear();
    router.refresh();
  }, [queryClient, router]);

  const value = useMemo(() => ({ user, ready, signIn, signOut, reload }), [user, ready, signIn, signOut, reload]);
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionValue {
  const ctx = useContext(SessionContext);
  if (!ctx) throw new Error("useSession must be used inside <Providers>");
  return ctx;
}

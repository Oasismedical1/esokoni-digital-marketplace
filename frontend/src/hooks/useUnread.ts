"use client";

import { useQuery } from "@tanstack/react-query";

import { useSession } from "@/hooks/useSession";
import { api } from "@/services/api";

/** Unread notifications and messages for the header badges (checked every minute). */
export function useUnread() {
  const { user } = useSession();
  const notes = useQuery({
    queryKey: ["unread-notifications", user?.id],
    enabled: Boolean(user),
    refetchInterval: 60_000,
    queryFn: () => api.get<{ unread: number }>("communications/notifications/unread-count/"),
  });
  const messages = useQuery({
    queryKey: ["unread-messages", user?.id],
    enabled: Boolean(user),
    refetchInterval: 60_000,
    queryFn: () => api.get<{ unread: number }>("conversations/unread-count/"),
  });
  return { notifications: notes.data?.unread ?? 0, messages: messages.data?.unread ?? 0 };
}

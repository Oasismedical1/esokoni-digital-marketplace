import type { Paginated } from "@/types/api";

import { api } from "./api";

export type NotificationItem = {
  id: number;
  kind: string;
  category: string;
  category_label: string;
  title: string;
  body: string;
  link: string;
  target: { type: string; id: string } | null;
  is_read: boolean;
  created_at: string;
};

export type UnreadCounts = { unread: number; by_category: Record<string, number>; menu: Record<string, number> };

export const notificationsService = {
  list: (params?: Record<string, string>) =>
    api.get<Paginated<NotificationItem> & { unread: number }>("communications/notifications/", params),
  unread: () => api.get<UnreadCounts>("communications/notifications/unread-count/"),
  markRead: (ids: number[]) => api.post<UnreadCounts>("communications/notifications/mark-read/", { ids }),
  markAllRead: (category?: string) => api.post<UnreadCounts>("communications/notifications/mark-all-read/", { category }),
};

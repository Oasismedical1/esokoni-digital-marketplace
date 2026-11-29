import { serverFetch } from "@/lib/server-api";
import type { Banner } from "@/types/api";

import { AnnouncementBar } from "./AnnouncementBar";

export async function Notice() {
  const list = await serverFetch<Banner[]>("/content/banners/?placement=site_notice", { revalidate: 120 }).catch(() => [] as Banner[]);
  return <AnnouncementBar notice={list[0] ?? null} />;
}

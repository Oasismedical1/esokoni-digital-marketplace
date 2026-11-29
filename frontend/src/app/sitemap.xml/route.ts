import { API_PREFIX, API_URL } from "@/lib/config";

/**
 * /sitemap.xml - built by Django (categories, live adverts, verified businesses, pages) from
 * ESOKONI_SITE_URL in the backend .env. Kept for an hour.
 */
export async function GET() {
  try {
    const res = await fetch(`${API_URL}${API_PREFIX}/seo/sitemap.xml`, { next: { revalidate: 3600 } });
    if (!res.ok) throw new Error(String(res.status));
    return new Response(await res.text(), { headers: { "Content-Type": "application/xml; charset=utf-8", "Cache-Control": "public, max-age=3600" } });
  } catch {
    return new Response('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"></urlset>', {
      status: 503,
      headers: { "Content-Type": "application/xml; charset=utf-8" },
    });
  }
}

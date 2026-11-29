import type { MetadataRoute } from "next";

import { SITE_URL } from "@/lib/config";

/** Search engines may read public pages; private areas and endless filter copies stay out. */
export default function robots(): MetadataRoute.Robots {
  return {
    rules: [
      {
        userAgent: "*",
        allow: "/",
        disallow: ["/api/", "/auth/", "/dashboard", "/settings", "/messages", "/notifications", "/billing/", "/post-advertisement", "/search", "/design"],
      },
    ],
    sitemap: `${SITE_URL}/sitemap.xml`,
    host: SITE_URL,
  };
}

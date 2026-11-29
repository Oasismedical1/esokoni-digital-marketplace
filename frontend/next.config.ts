import type { NextConfig } from "next";

const api = new URL(process.env.API_URL || process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000");
// Live photos come from Cloudflare R2, e.g. NEXT_PUBLIC_MEDIA_URL=https://media.esokoni.com
const media = process.env.NEXT_PUBLIC_MEDIA_URL ? new URL(process.env.NEXT_PUBLIC_MEDIA_URL) : null;

const nextConfig: NextConfig = {
  devIndicators: false, // hide the Next.js "N" button while developing
  // Phones and tablets on the same Wi-Fi may open the development site (http://<this computer>:3000).
  allowedDevOrigins: ["10.*.*.*", "192.168.*.*", "172.*.*.*", "*.local"],
  // Photos from Django are served through this site (/media/...), so phones can load them too.
  async rewrites() {
    return [{ source: "/media/:path*", destination: `${api.origin}/media/:path*` }];
  },
  // --- kept from create-next-app 16.4 ---
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  // --- ESOKONI ---
  reactStrictMode: true,
  poweredByHeader: false,
  images: {
    // Photos come from Django (/media/...). Local addresses cannot be optimised, so skip it in development.
    unoptimized: process.env.NODE_ENV !== "production",
    remotePatterns: [
      { protocol: api.protocol.replace(":", "") as "http" | "https", hostname: api.hostname, port: api.port, pathname: "/media/**" },
      ...(media ? [{ protocol: "https" as const, hostname: media.hostname, pathname: "/**" }] : []),
    ],
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "X-Frame-Options", value: "SAMEORIGIN" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(self)" },
        ],
      },
    ];
  },
};

export default nextConfig;

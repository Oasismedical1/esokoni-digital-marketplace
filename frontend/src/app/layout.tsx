import type { Metadata, Viewport } from "next";
import { Plus_Jakarta_Sans } from "next/font/google";

import { Suspense } from "react";

import { MobileTabBar } from "@/components/layout/MobileTabBar";
import { Notice } from "@/components/layout/Notice";
import { SiteFooter } from "@/components/layout/SiteFooter";
import { SiteHeader } from "@/components/layout/SiteHeader";
import { Wizard } from "@/components/wizard/Wizard";
import { WelcomeToast } from "@/components/layout/WelcomeToast";
import { NavigationLoader } from "@/components/layout/NavigationLoader";
import { OfflineBanner } from "@/components/layout/OfflineBanner";
import { SITE_URL } from "@/lib/config";
import { Providers } from "@/providers/Providers";

import "./globals.css";

const font = Plus_Jakarta_Sans({ subsets: ["latin"], variable: "--font-esokoni", display: "swap" });

export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  title: { default: "ESOKONI - Uganda's marketplace", template: "%s | ESOKONI" },
  description:
    "Buy and sell land, vehicles, phones, livestock, property and more across Uganda. ESOKONI - Building connections. Creating opportunities.",
  applicationName: "ESOKONI",
  openGraph: { siteName: "ESOKONI", type: "website", locale: "en_UG" },
};

export const viewport: Viewport = { themeColor: "#0A1250", width: "device-width", initialScale: 1 };

/*
 * The layout does not read the sign-in cookie, so public pages (home, adverts, categories) stay
 * cacheable and fast for search engines; the header learns who is signed in from the browser.
 */
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={font.variable}>
      <body className="min-h-dvh antialiased">
        <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-control focus:bg-white focus:px-4 focus:py-2">
          Skip to content
        </a>
        <Providers initialUser={null}>
          <OfflineBanner />
          <Suspense fallback={null}>
            <Notice />
          </Suspense>
          <SiteHeader />
          <main id="main" className="min-h-[60dvh]">
            {children}
          </main>
          <SiteFooter />
          <MobileTabBar />
          <Wizard />
          <WelcomeToast />
          <Suspense fallback={null}>
            <NavigationLoader />
          </Suspense>
        </Providers>
      </body>
    </html>
  );
}

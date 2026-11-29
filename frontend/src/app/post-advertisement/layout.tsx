import type { Metadata } from "next";

export const metadata: Metadata = { title: "Post an advert", robots: { index: false, follow: false } };

export default function PostLayout({ children }: { children: React.ReactNode }) {
  return children;
}

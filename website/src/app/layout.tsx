import type { Metadata } from "next";
import "./globals.css";
import { EsokoniWizard } from "@/components/EsokoniWizard";
export const metadata: Metadata = { title: "ESOKONI | Discover. Connect. Trade.", description: "Discover goods, properties and services on ESOKONI." };
export default function RootLayout({children}:{children:React.ReactNode}) { return <html lang="en"><body>{children}<EsokoniWizard/></body></html>; }

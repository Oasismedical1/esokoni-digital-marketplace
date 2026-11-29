import type { MetadataRoute } from "next";

/** Lets phones "Add to home screen" with the ESOKONI name, icon and colours. */
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "ESOKONI - Buy, Sell, Connect",
    short_name: "ESOKONI",
    description: "Uganda's marketplace for land, vehicles, phones, livestock, property and more.",
    start_url: "/",
    display: "standalone",
    background_color: "#F3F5F7",
    theme_color: "#0A1250",
    icons: [{ src: "/icon.svg", sizes: "any", type: "image/svg+xml", purpose: "any" }],
  };
}

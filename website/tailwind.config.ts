import type { Config } from "tailwindcss";
const config: Config = { content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"], theme: { extend: { colors: { esokoni: { navy: "#102A43", green: "#087F5B", gold: "#F4B942", pale: "#F3F7F5" } }, boxShadow: { soft: "0 12px 35px rgba(16,42,67,.09)" } } }, plugins: [] };
export default config;

"use client";

import { useEffect, useRef } from "react";

const COLOURS = ["#00A86B", "#C9A24A", "#0A1250", "#1fb57a", "#dfbc62"];

/** A short burst of ESOKONI-coloured confetti. Skipped when the phone asks for less motion. */
export function Fireworks() {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = box.current;
    if (!el || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const pieces: HTMLSpanElement[] = [];
    for (let burst = 0; burst < 3; burst++) {
      const cx = 20 + Math.random() * 60;
      const cy = 25 + Math.random() * 30;
      for (let i = 0; i < 28; i++) {
        const p = document.createElement("span");
        const size = 5 + Math.random() * 6;
        Object.assign(p.style, {
          position: "absolute",
          left: `${cx}%`,
          top: `${cy}%`,
          width: `${size}px`,
          height: `${size * (Math.random() > 0.5 ? 1 : 2.2)}px`,
          background: COLOURS[(i + burst) % COLOURS.length],
          borderRadius: Math.random() > 0.5 ? "999px" : "2px",
          opacity: "0",
        });
        el.appendChild(p);
        pieces.push(p);
        const angle = (Math.PI * 2 * i) / 28 + Math.random() * 0.3;
        const dist = 80 + Math.random() * 140;
        p.animate(
          [
            { transform: "translate(0,0) rotate(0deg)", opacity: 1 },
            { transform: `translate(${Math.cos(angle) * dist}px, ${Math.sin(angle) * dist}px) rotate(${Math.random() * 540}deg)`, opacity: 1, offset: 0.6 },
            { transform: `translate(${Math.cos(angle) * dist * 1.1}px, ${Math.sin(angle) * dist + 120}px) rotate(${Math.random() * 720}deg)`, opacity: 0 },
          ],
          { duration: 1600 + Math.random() * 600, delay: burst * 280, easing: "cubic-bezier(.15,.7,.3,1)", fill: "forwards" },
        );
      }
    }
    const t = window.setTimeout(() => pieces.forEach((p) => p.remove()), 3200);
    return () => {
      window.clearTimeout(t);
      pieces.forEach((p) => p.remove());
    };
  }, []);
  return <div ref={box} aria-hidden="true" className="pointer-events-none fixed inset-0 z-[60] overflow-hidden" />;
}

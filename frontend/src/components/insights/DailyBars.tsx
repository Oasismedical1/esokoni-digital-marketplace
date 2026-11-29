import type { Day } from "./types";

/**
 * A light bar chart drawn with plain HTML (no chart library to download): views per day, with the
 * buyer contacts of that day stacked in emerald. Each bar has a text label for screen readers.
 */
export function DailyBars({ series }: { series: Day[] }) {
  const contacts = (d: Day) => d.contact_reveals + d.whatsapp_clicks + d.call_clicks + d.inquiries;
  const max = Math.max(1, ...series.map((d) => d.views));
  const label = (iso: string) => new Date(iso).toLocaleDateString("en-UG", { day: "numeric", month: "short" });
  return (
    <figure>
      <div className="flex h-40 items-end gap-[3px]" role="img" aria-label="Views and buyer contacts per day">
        {series.map((d) => {
          const c = contacts(d);
          return (
            <div key={d.day} className="group relative flex h-full flex-1 flex-col justify-end" title={`${label(d.day)}: ${d.views} views, ${c} contacts`}>
              <div className="w-full rounded-t-sm bg-navy-200" style={{ height: `${(d.views / max) * 100}%` }}>
                {c > 0 && <div className="w-full rounded-t-sm bg-emerald-600" style={{ height: `${Math.min(100, (c / Math.max(1, d.views)) * 100)}%`, minHeight: 3 }} />}
              </div>
              <span className="sr-only">{`${label(d.day)}: ${d.views} views, ${c} contacts`}</span>
            </div>
          );
        })}
      </div>
      <div className="mt-1 flex justify-between text-[11px] text-muted">
        <span>{series[0] ? label(series[0].day) : ""}</span>
        <span>{series.length ? label(series[series.length - 1].day) : ""}</span>
      </div>
      <figcaption className="mt-2 flex gap-4 text-xs text-muted">
        <span className="inline-flex items-center gap-1.5"><span className="size-2.5 rounded-sm bg-navy-200" /> Views</span>
        <span className="inline-flex items-center gap-1.5"><span className="size-2.5 rounded-sm bg-emerald-600" /> Buyer contacts</span>
      </figcaption>
    </figure>
  );
}

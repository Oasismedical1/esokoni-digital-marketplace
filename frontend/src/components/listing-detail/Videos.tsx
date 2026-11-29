import type { ListingVideo } from "@/types/api";

/** Approved advert videos: uploaded files or YouTube/Vimeo (YouTube's privacy-enhanced player). */
export function Videos({ videos, title }: { videos: ListingVideo[]; title: string }) {
  if (!videos.length) return null;
  return (
    <section className="space-y-3">
      <h2 className="text-lg font-bold text-navy-800">Video</h2>
      {videos.map((v) => (
        <div key={v.id} className="overflow-hidden rounded-card bg-navy-950">
          {v.provider === "upload" && v.file ? (
            <video src={v.file} controls preload="metadata" playsInline className="aspect-video w-full">
              Your browser cannot play this video.
            </video>
          ) : v.embed_url ? (
            <iframe
              src={v.embed_url.replace("www.youtube.com/embed/", "www.youtube-nocookie.com/embed/")}
              title={v.caption || `${title} video`}
              loading="lazy"
              allow="accelerometer; encrypted-media; gyroscope; picture-in-picture; fullscreen"
              referrerPolicy="strict-origin-when-cross-origin"
              className="aspect-video w-full"
            />
          ) : null}
          {v.caption && <p className="bg-white px-3 py-2 text-sm text-muted">{v.caption}</p>}
        </div>
      ))}
    </section>
  );
}

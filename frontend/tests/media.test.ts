import { describe, expect, it } from "vitest";

import { API_URL } from "@/lib/config";
import { localiseMedia } from "@/lib/media";

describe("photo addresses from Django", () => {
  it("are served through the website so phones can load them", () => {
    const json = JSON.stringify({ photo: `${API_URL}/media/listings/a.jpg` });
    expect(localiseMedia(json)).toBe(JSON.stringify({ photo: "/media/listings/a.jpg" }));
  });
  it("leaves other addresses alone", () => {
    const json = JSON.stringify({ photo: "https://cdn.example/a.jpg" });
    expect(localiseMedia(json)).toBe(json);
  });
});

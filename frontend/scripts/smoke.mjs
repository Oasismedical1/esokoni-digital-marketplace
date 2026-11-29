// ESOKONI smoke test: checks that the main public pages answer.
// Start the site first (npm run dev, or npm run build && npm start), then:  npm run smoke
// Another address:  node scripts/smoke.mjs http://10.68.12.16:3000
const base = (process.argv[2] || "http://localhost:3000").replace(/\/$/, "");
const pages = [
  ["/", 200], ["/categories", 200], ["/search?q=phone", 200], ["/businesses", 200], ["/pricing", 200],
  ["/auth/login", 200], ["/auth/register", 200], ["/policies/terms", 200], ["/robots.txt", 200],
  ["/sitemap.xml", 200], ["/manifest.webmanifest", 200], ["/this-page-does-not-exist", 404],
];
let failed = 0;
for (const [path, want] of pages) {
  const started = Date.now();
  try {
    const res = await fetch(base + path, { redirect: "manual" });
    const ok = res.status === want;
    if (!ok) failed++;
    console.log(`${ok ? "OK  " : "FAIL"}  ${String(res.status).padEnd(4)} ${String(Date.now() - started).padStart(5)} ms  ${path}${ok ? "" : `  (expected ${want})`}`);
  } catch (err) {
    failed++;
    console.log(`FAIL  ----  ${path}  ${err.message}`);
  }
}
// one real advert from the homepage data, if any
try {
  const html = await (await fetch(base + "/")).text();
  const m = html.match(/href="(\/listings\/[A-Z0-9-]+\/[^"]*)"/);
  if (m) {
    const res = await fetch(base + m[1]);
    console.log(`${res.ok ? "OK  " : "FAIL"}  ${res.status}  advert page ${m[1]}`);
    if (!res.ok) failed++;
  }
} catch {
  /* homepage already reported */
}
console.log(failed ? `\n${failed} check(s) failed.` : "\nAll checks passed.");
process.exit(failed ? 1 : 0);

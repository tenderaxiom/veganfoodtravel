// Outbound partner links: /go/<brand>?u=<url-encoded destination>&from=<page path>
// Logs the click to D1 (events table) and redirects. If data/affiliates.json has a Travelpayouts
// marker and the brand's program ID, the redirect goes through Travelpayouts so the booking earns
// a commission; otherwise it goes straight to the destination. Only whitelisted hosts are allowed.
import cfg from "../../data/affiliates.json";

export async function onRequestGet({ request, params, env, waitUntil }) {
  const url = new URL(request.url);
  const brand = cfg.brands[params.brand];
  let dest;
  try { dest = new URL(url.searchParams.get("u") || ""); } catch { dest = null; }
  if (!brand || !dest || dest.protocol !== "https:" || !brand.hosts.includes(dest.hostname)) {
    return Response.redirect(new URL("/", url).toString(), 302);
  }
  const from = (url.searchParams.get("from") || "").slice(0, 200);
  if (env.DB) {
    waitUntil(env.DB.prepare("INSERT INTO events (name, path) VALUES (?, ?)")
      .bind(`aff_click:${params.brand}`, from).run().catch(() => {}));
  }
  let target = dest.toString();
  if (cfg.marker && brand.tp_program) {
    const sub = from.replace(/[^a-z0-9-]/gi, "").slice(0, 40);
    target = `https://tp.media/r?marker=${encodeURIComponent(cfg.marker)}${sub ? "." + sub : ""}&p=${encodeURIComponent(brand.tp_program)}&u=${encodeURIComponent(target)}`;
  }
  return new Response(null, { status: 302, headers: { Location: target, "Cache-Control": "no-store", "X-Robots-Tag": "noindex" } });
}

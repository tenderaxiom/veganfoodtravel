// Records a partner-link click: POST /api/click with body "brand=<id>&from=<path>" (sent by navigator.sendBeacon).
const BRANDS = new Set(["gyg", "klook", "booking", "airalo"]);
export async function onRequestPost({ request, env }) {
  try {
    const f = new URLSearchParams(await request.text());
    const brand = f.get("brand") || "";
    if (BRANDS.has(brand) && env.DB) {
      await env.DB.prepare("INSERT INTO events (name, path) VALUES (?, ?)")
        .bind(`aff_click:${brand}`, (f.get("from") || "").slice(0, 200)).run();
    }
  } catch (e) {}
  return new Response(null, { status: 204 });
}

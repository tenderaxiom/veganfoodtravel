// Free phrase-card pack signup. Stores consenting subscribers in D1, then sends the
// visitor to /thanks/ where the pack downloads immediately.
// If the Pages secret RESEND_API_KEY is set, welcome email 1 is sent straight away
// (otherwise the daily scheduled task sends it). Either way welcome_step moves 0 -> 1 once.
import welcome1 from "../lib/welcome1.json";

const CONSENT = "Send me the free vegan phrase-card pack and the Vegan Food Travel weekly email. I can unsubscribe at any time.";
const EMAIL_RE = /^[^\s@]{1,64}@[^\s@]{1,255}\.[a-z]{2,}$/i;
const FROM = "Richard at Vegan Food Travel <hello@veganfoodtravel.com>";

function back(request, path, params = {}) {
  const url = new URL(path, request.url);
  for (const [k, v] of Object.entries(params)) url.searchParams.set(k, v);
  return Response.redirect(url.toString(), 303);
}

function fill(value, token) {
  if (typeof value === "string") return value.split("__TOKEN__").join(token);
  if (value && typeof value === "object") {
    const out = {};
    for (const [k, v] of Object.entries(value)) out[k] = fill(v, token);
    return out;
  }
  return value;
}

async function sendWelcome(env, email) {
  const row = await env.DB.prepare(
    "SELECT id, token, welcome_step FROM subscribers WHERE email = ?1 AND status = 'active'"
  ).bind(email).first();
  if (!row || row.welcome_step !== 0) return;
  const msg = fill(welcome1, row.token);
  const res = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.RESEND_API_KEY}`,
      "Content-Type": "application/json",
      "Idempotency-Key": `vft-welcome-${row.id}-1`,
    },
    body: JSON.stringify({
      from: FROM, to: [email], reply_to: ["hello@veganfoodtravel.com"],
      subject: msg.subject, html: msg.html, text: msg.text, headers: msg.headers,
    }),
  });
  if (!res.ok) return; // leave welcome_step at 0 so the daily task retries
  await env.DB.prepare(
    "UPDATE subscribers SET welcome_step = 1, last_sent_at = strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id = ?1 AND welcome_step = 0"
  ).bind(row.id).run();
}

export async function onRequestPost({ request, env, waitUntil }) {
  let form;
  try { form = await request.formData(); } catch { return back(request, "/free-guide/", { error: "form" }); }
  // Honeypot: real people never fill this hidden field.
  if ((form.get("website") || "").toString().trim()) return back(request, "/thanks/");
  const email = (form.get("email") || "").toString().trim().toLowerCase();
  const consent = form.get("consent");
  const country = (form.get("country") || "").toString().slice(0, 40);
  const source = (form.get("source") || "").toString().slice(0, 80);
  if (!EMAIL_RE.test(email)) return back(request, source || "/free-guide/", { error: "email" });
  if (!consent) return back(request, source || "/free-guide/", { error: "consent" });
  const token = crypto.randomUUID().replace(/-/g, "");
  const cc = (request.cf && request.cf.country) || null;
  await env.DB.prepare(
    `INSERT INTO subscribers (email, first_country, source, consent_text, token, country_code)
     VALUES (?1, ?2, ?3, ?4, ?5, ?6)
     ON CONFLICT(email) DO UPDATE SET status='active', unsubscribed_at=NULL`
  ).bind(email, country || null, source || null, CONSENT, token, cc).run();
  if (env.RESEND_API_KEY) waitUntil(sendWelcome(env, email).catch(() => {}));
  return back(request, "/thanks/");
}

export async function onRequestGet({ request }) {
  return back(request, "/free-guide/");
}

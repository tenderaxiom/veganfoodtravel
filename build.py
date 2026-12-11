#!/usr/bin/env python3
"""Static site generator for Vegan Food Travel (veganfoodtravel.com).

Builds every page into dist/ from data/countries.json, data/photo_credits.json and static/.
A country guide is indexable only when its "verified" flag is true (checked first-hand);
until then it carries noindex and stays out of the sitemap.
"""
import html
import json
import re
import shutil
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "dist"
SITE = "https://veganfoodtravel.com"
GUIDE_LIST = []
BUY_URL = "https://buy.stripe.com/aFa6oH0LJ5GL1Iy4nI0sU08"
EBOOK_PATH = "/files/f7c2a9e41b6d4e08a3c5/vegan-food-travel-field-guide.pdf"
PRICE = "US$9"
FG_IMG = "/img/field-guide/v2"  # cover and sample pages rendered from the PDF (make_ebook.py)
N_COUNTRIES = 0
REFUND_DAYS = 14  # Field Guide money-back window (stated on /field-guide/ and /terms/)
# Digital download: delivered instantly by link, free, anywhere. Google needs explicit countries.
SHIP_COUNTRIES = ["US", "GB", "CA", "AU", "NZ", "IE", "DE", "FR", "NL", "ES", "IT", "PT", "SE", "NO", "DK", "CH", "AT", "BE",
                  "FI", "JP", "SG", "IN", "LK", "TH", "MX", "BR", "ZA", "AE", "IL", "HK"]
N_LANGS = 0
ROMAN_LIST = ""
_meta = ROOT / "data/ebook_meta.json"
EBOOK_PAGES = json.loads(_meta.read_text())["pages"] if _meta.exists() else 100
BRAND = "Vegan Food Travel"
TAGLINE = "Eat like a local. Stay vegan."
DESCRIPTOR = "The local food of every country, vegan by tradition."
AUTHOR = "Richard Prouse"
EMAIL = "hello@veganfoodtravel.com"
VEGAN_SINCE = 2015
TODAY = date.today().isoformat()
# Date the content last really changed. Bump it (or set "updated" on a country) when you edit content,
# so "Updated" dates and the sitemap stay honest instead of changing on every rebuild.
CONTENT_UPDATED = "2026-12-01"
LEGAL_UPDATED = "2026-12-11"   # privacy, terms and legal pages
BLOG_DATE = "2026-12-11"       # first blog posts and the FAQ page
# Google AdSense: paste the publisher ID ("ca-pub-" + 16 digits) to switch ads on. Empty = no ads anywhere.
# Turning it on adds the ad code (Auto ads), ads.txt, the CSP hosts Google needs, and the advertising
# sections of the privacy policy and legal page. Ads are kept off sales, sign-up and legal pages.
ADSENSE_CLIENT = "ca-pub-5612486170757462"
ADS = ADSENSE_CLIENT.startswith("ca-pub-")
NO_ADS_PATHS = {"/field-guide/", "/field-guide/thanks/", "/free-guide/", "/thanks/", "/unsubscribed/", "/privacy/", "/terms/",
                "/legal/", "/contact/", "/photo-credits/", "/404"}
PINTEREST_VERIFY = ""  # paste the p:domain_verify code from Pinterest > Settings > Claimed accounts
POSTAL = "21 Queen Street, Auckland CBD, Auckland 1010, New Zealand"  # same public address as the email footer


def nice_date(iso):
    y, m, d = map(int, iso.split("-"))
    return f"{d} {['January','February','March','April','May','June','July','August','September','October','November','December'][m-1]} {y}"

YEAR = date.today().year
YEARS_VEGAN = YEAR - VEGAN_SINCE
INDEXNOW_KEY = "eb83adc9025d4966a4a86c9ed665cae4"
PDF_PATH = "/free/vegan-phrase-cards.pdf"

STATUS = {
    "vegan": ("Vegan by tradition", "s-vegan"),
    "usually": ("Usually vegan: check", "s-usually"),
    "ask": ("Ask for it vegan", "s-ask"),
    "no": ("Not vegan as standard", "s-no"),
}
LANG = {"French": "fr", "Spanish": "es", "Spanish (Mexico)": "es-MX", "Italian": "it", "Turkish": "tr",
        "German": "de", "Japanese": "ja", "Greek": "el", "English": "en", "Thai": "th",
        "Sinhala": "si", "Hindi": "hi", "Portuguese": "pt-PT", "Vietnamese": "vi", "Indonesian": "id",
        "Mandarin Chinese": "zh-CN", "Cantonese": "zh-HK", "Malay": "ms", "Arabic": "ar", "German (Austria)": "de-AT", "Dutch": "nl"}

e = html.escape
CREDITS = json.loads((ROOT / "data/photo_credits.json").read_text()) if (ROOT / "data/photo_credits.json").exists() else {}


def slugify(s):
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", s.lower())).strip("-")


def country_path(c):
    return f"/vegan-food-in-{c['slug']}/"


def cap(s):
    return s[0].upper() + s[1:]


# ---------------------------------------------------------------- images
def photo(key):
    """Return credit record for a photo key if its files exist, else None."""
    c = CREDITS.get(key)
    if c and (ROOT / "static/img" / f"{c['slug']}-960.webp").exists():
        return c
    return None


def picture(key, alt, sizes, cls="", eager=False, credit=True):
    p = photo(key)
    if not p:
        return f'<div class="ph {cls}" role="img" aria-label="{e(alt)}"></div>'
    s = p["slug"]
    w, h = p["w"], p["h"]
    srcset = ", ".join(f"/img/{s}-{x}.webp {x}w" for x in (480, 960, 1600) if (ROOT / f"static/img/{s}-{x}.webp").exists())
    load = 'fetchpriority="high" loading="eager"' if eager else 'loading="lazy" decoding="async"'
    img = (f'<img class="{cls}" src="/img/{s}-960.webp" srcset="{srcset}" sizes="{sizes}" '
           f'width="{w}" height="{h}" alt="{e(alt)}" {load}>')
    if not credit:
        return img
    return img + credit_line(key)


def credit_line(key):
    p = photo(key)
    if not p:
        return ""
    lic = f'<a href="{e(p["license_url"])}" rel="license nofollow">{e(p["license"])}</a>' if p.get("license_url") else e(p["license"])
    return (f'<small class="credit">Photo: <a href="{e(p["page"])}" rel="nofollow">{e(p["author"])}</a>, '
            f'{lic}, resized</small>')


def og_image(key):
    p = photo(key)
    return f"{SITE}/img/{p['slug']}-1600.webp" if p else f"{SITE}/brand/og.png"


# ---------------------------------------------------------------- styles
CSS = """
:root{--bg:#fbfaf6;--ink:#1d2a22;--muted:#5b6b60;--line:#e5e2d8;--brand:#2f6b45;--brand-d:#24553a;--accent:#e9a23b;--card:#fff;
--vegan:#e3f1e6;--vegan-ink:#1f5a32;--usually:#eef3df;--usually-ink:#4b5a1c;--ask:#fbf0d9;--ask-ink:#7a4f07;--no:#f7e3e0;--no-ink:#8a2a1e;
--serif:"Iowan Old Style","Palatino Linotype",Palatino,Georgia,serif;--r:16px;--shadow:0 1px 2px rgba(29,42,34,.06),0 8px 24px rgba(29,42,34,.08)}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%;scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.65 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
img{max-width:100%;height:auto;display:block}
a{color:var(--brand)}a:focus-visible,button:focus-visible,input:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.wrap{max-width:1120px;margin:0 auto;padding:0 20px}.narrow{max-width:760px}
h1,h2,h3{font-family:var(--serif);letter-spacing:-.01em;line-height:1.15}
h1{font-size:clamp(34px,6vw,60px);margin:0 0 14px}h2{font-size:clamp(26px,3.6vw,36px);margin:56px 0 14px}h3{font-size:21px;margin:0 0 4px}
.eyebrow{font-size:13px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:var(--brand)}
.lead{font-size:clamp(18px,2.2vw,21px)}.muted,.meta{color:var(--muted)}.meta{font-size:14px}
header.site{position:sticky;top:0;z-index:20;background:rgba(251,250,246,.92);backdrop-filter:saturate(1.4) blur(10px);border-bottom:1px solid var(--line)}
header.site .wrap{display:flex;justify-content:space-between;align-items:center;height:66px}
.logo img{height:40px;width:auto}nav.main{display:flex;gap:6px;align-items:center}
nav.main a{text-decoration:none;color:var(--ink);font-weight:500;padding:8px 12px;border-radius:999px}nav.main a:hover{background:#eef0ea}
.btn{display:inline-block;background:var(--brand);color:#fff!important;text-decoration:none;font-weight:700;padding:13px 22px;border-radius:999px;border:0;font-size:16px;cursor:pointer;box-shadow:0 6px 16px rgba(47,107,69,.25)}
.btn:hover{background:var(--brand-d)}.btn.sm{padding:9px 16px;font-size:15px;box-shadow:none}.btn.ghost{background:transparent;color:var(--ink)!important;border:2px solid currentColor;box-shadow:none}
@media(max-width:1040px){nav.main a.wide{display:none}}@media(max-width:720px){nav.main a:not(.btn){display:none}}
.hero{position:relative;min-height:min(78vh,680px);display:flex;align-items:flex-end;color:#fff;overflow:hidden;background:#24553a}
.hero img,.hero .ph{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.hero::after{content:"";position:absolute;inset:0;background:linear-gradient(90deg,rgba(10,25,16,.72),rgba(10,25,16,.25) 70%),linear-gradient(180deg,rgba(0,0,0,0) 40%,rgba(10,25,16,.7))}
.hero h1,.hero .lead{text-shadow:0 2px 14px rgba(0,0,0,.35)}
.hero .wrap{position:relative;z-index:2;padding-bottom:56px;padding-top:120px}.hero .lead{max-width:640px;color:#f3f6f2}
.hero .credit{position:absolute;right:10px;bottom:6px;z-index:3;color:#dfe7e1}.hero .credit a{color:#dfe7e1}
.hero.short{min-height:min(62vh,540px)}.hero .crumbs,.hero .crumbs a{color:#e6efe8}
.ph{background:linear-gradient(135deg,#cfe3d4,#f3e3c3)}
.credit{display:block;font-size:11.5px;line-height:1.4;color:var(--muted);margin-top:6px}.credit a{color:inherit}
.grid{display:grid;gap:22px;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));padding:0;list-style:none;margin:24px 0}
.card{background:var(--card);border-radius:var(--r);overflow:hidden;box-shadow:var(--shadow);display:flex;flex-direction:column;height:100%;text-decoration:none;color:var(--ink);transition:transform .15s ease,box-shadow .15s ease}
a.card:hover{transform:translateY(-3px);box-shadow:0 2px 4px rgba(29,42,34,.08),0 16px 36px rgba(29,42,34,.14)}
.card .media{aspect-ratio:4/3;overflow:hidden;background:#e9eee8}.card .media img,.card .media .ph{width:100%;height:100%;object-fit:cover}
.card .body{padding:16px 18px 18px;display:flex;flex-direction:column;gap:6px;flex:1}.card .credit{padding:0 18px 12px;margin:0}
.card .kicker{font-size:13px;color:var(--muted)}.card .name{font-family:var(--serif);font-size:22px;font-weight:700;line-height:1.2}
.badge{display:inline-block;align-self:flex-start;font-size:13px;font-weight:700;border-radius:999px;padding:3px 11px}
.s-vegan{background:var(--vegan);color:var(--vegan-ink)}.s-usually{background:var(--usually);color:var(--usually-ink)}.s-ask{background:var(--ask);color:var(--ask-ink)}.s-no{background:var(--no);color:var(--no-ink)}
.local{color:var(--muted);font-style:italic;margin:0}
.glance{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:14px;margin:28px 0}
.glance div{background:var(--card);border-radius:14px;padding:16px 18px;box-shadow:var(--shadow)}
.glance b{display:block;font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);margin-bottom:2px}
.draft{background:var(--ask);color:var(--ask-ink);border-radius:12px;padding:12px 16px;font-size:14px;margin:22px 0}
.founder img.face{border-radius:50%;object-fit:cover;flex:none;box-shadow:var(--shadow)}
figure.portrait{float:right;width:min(300px,40%);margin:6px 0 18px 26px}figure.portrait img{width:100%;height:auto;border-radius:18px;box-shadow:var(--shadow)}
@media (max-width:600px){figure.portrait{float:none;width:100%;margin:10px 0 18px}}
.small-note{font-size:14px;margin-top:-14px}
.buybox{display:grid;grid-template-columns:auto 1fr auto;gap:22px;align-items:center;background:#F1EFE6;border:1px solid rgba(47,107,69,.18);border-radius:18px;padding:20px 24px;margin:30px 0}
.buybox h3{margin:2px 0 6px;font-size:20px}.buybox p{margin:0}.buybox .acts{display:flex;flex-direction:column;gap:8px;align-items:center}.buybox .acts a.more{font-size:14px}
.buybox .cov{width:92px;height:auto;border-radius:4px;box-shadow:0 6px 18px rgba(29,42,34,.25);transform:rotate(-3deg)}
@media (max-width:640px){.buybox{grid-template-columns:auto 1fr}.buybox .acts{grid-column:1/-1;flex-direction:row;flex-wrap:wrap}.buybox .cov{width:70px}}
.fg-top{display:grid;grid-template-columns:minmax(200px,300px) 1fr;gap:40px;align-items:center;padding:40px 0 10px}
.fg-top .cov{width:100%;height:auto;border-radius:6px;box-shadow:0 18px 44px rgba(29,42,34,.3)}
.fg-top .price{font-family:var(--serif);font-size:34px;font-weight:700;margin:0 8px 0 0;vertical-align:middle}
.fg-top ul.ticks{list-style:none;padding:0;margin:16px 0}.fg-top ul.ticks li::before{content:"✓ ";color:var(--brand);font-weight:800}
.inside{display:grid;grid-template-columns:repeat(3,1fr);gap:18px;margin:18px 0 8px;padding:0;list-style:none}
.inside img{width:100%;height:auto;border:1px solid var(--line);border-radius:6px;box-shadow:var(--shadow);background:#fff}.inside figcaption{font-size:14px;color:var(--muted);margin-top:6px}
@media (max-width:720px){.fg-top{grid-template-columns:1fr;gap:24px}.fg-top .cov{max-width:240px}.inside{grid-template-columns:1fr 1fr}}
ol.toc2{columns:2}
.plan{list-style:none;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px;margin:14px 0 30px}
.plan a{display:block;height:100%;background:var(--card);border-radius:16px;padding:18px 20px;box-shadow:var(--shadow);text-decoration:none;color:inherit}
.plan a:hover{transform:translateY(-2px)}.plan b{display:block;font-family:var(--serif);font-size:19px;margin-bottom:6px;color:var(--brand)}.plan span{font-size:15px;opacity:.8}
blockquote.script{margin:14px 0;padding:14px 18px;border-left:4px solid var(--accent);background:var(--card);border-radius:10px;font-style:italic}
.more{list-style:none;padding:0;margin:10px 0 26px;background:var(--card);border-radius:16px;box-shadow:var(--shadow);overflow:hidden}
.more li{display:grid;grid-template-columns:minmax(150px,210px) 1fr;gap:6px 18px;padding:14px 20px;border-top:1px solid rgba(0,0,0,.07)}.more li:first-child{border-top:0}
.more h4{margin:0;font-size:17px}.more .local{font-size:14px;margin:2px 0 6px;opacity:.75}.more p{margin:0}
@media (max-width:600px){.more li{grid-template-columns:1fr}}
.regions{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px;margin:14px 0 8px}
.regions div{background:var(--card);border-radius:14px;padding:16px 18px;box-shadow:var(--shadow)}.regions h3{margin:0 0 6px;font-size:18px}.regions p{margin:0}
table.phrases{width:100%;border-collapse:collapse;margin:12px 0 8px;background:var(--card);border-radius:14px;overflow:hidden;box-shadow:var(--shadow)}
table.phrases th,table.phrases td{text-align:left;padding:12px 16px;border-top:1px solid rgba(0,0,0,.07);vertical-align:top}table.phrases th{font-size:14px;border-top:0}
table.phrases .roman{display:block;font-size:14px;opacity:.75;margin-top:2px}
.faq h3{font-size:19px;margin:20px 0 4px}.faq p{margin:0}
.watch{background:var(--card);border-left:5px solid var(--accent);border-radius:12px;padding:18px 22px 18px 40px;box-shadow:var(--shadow)}.watch li{margin:6px 0}
.phrase{position:relative;background:#fffdf7;border:2px dashed var(--brand);border-radius:18px;padding:26px 26px 22px;font-size:clamp(19px,2.4vw,23px);line-height:1.55;box-shadow:var(--shadow)}
.post-photo img{width:100%;height:auto;max-height:440px;object-fit:cover;border-radius:16px}[lang="ar"]{direction:rtl;text-align:right}[lang="ar-Latn"]{direction:ltr;text-align:left}
.phrase .roman{display:block;font-size:15px;color:var(--muted);margin-top:10px}.phrase .tag{position:absolute;top:-13px;left:20px;background:var(--brand);color:#fff;font-size:12px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;padding:3px 10px;border-radius:999px}
.cta{background:linear-gradient(135deg,#2f6b45,#24553a);color:#fff;border-radius:24px;padding:clamp(26px,4vw,44px);margin:56px 0;display:grid;gap:24px;grid-template-columns:1.2fr 1fr;align-items:center;box-shadow:var(--shadow)}
.cta h2{margin:0 0 8px;color:#fff}.cta p{color:#e3eee6;margin:0}.cta .pack{background:#fffdf7;color:var(--ink);border-radius:16px;padding:18px;transform:rotate(-2deg);box-shadow:0 18px 40px rgba(0,0,0,.25)}
.cta .pack b{font-family:var(--serif);font-size:20px}.cta .pack li{font-size:14px;margin:4px 0}
@media(max-width:760px){.cta{grid-template-columns:1fr}.cta .pack{display:none}}
form.signup{display:flex;flex-wrap:wrap;gap:10px;margin-top:16px}form.signup input[type=email]{flex:1 1 240px;padding:14px 16px;border-radius:999px;border:0;font-size:16px}
form.signup .consent{flex-basis:100%;font-size:13.5px;color:#d8e6dc;display:flex;gap:8px;align-items:flex-start}form.signup .consent input{margin-top:4px}form.signup .consent a{color:#fff;text-decoration:underline}.light form.signup .consent a{color:var(--brand)}
form.signup .btn{background:var(--accent);color:#1d2a22!important;box-shadow:none}form.signup .btn:hover{background:#f2b453}
.light form.signup input[type=email]{border:2px solid var(--line)}.light form.signup .consent{color:var(--muted)}
.hp{position:absolute;left:-5000px;width:1px;height:1px;overflow:hidden}
.err{background:#f7e3e0;color:#8a2a1e;border-radius:10px;padding:8px 12px;font-size:14px;flex-basis:100%;display:none}.err:target,.show{display:block}
.steps{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:18px;counter-reset:s;list-style:none;padding:0}
.steps li{background:var(--card);border-radius:var(--r);padding:22px;box-shadow:var(--shadow);counter-increment:s}
.steps li::before{content:counter(s);display:grid;place-items:center;width:34px;height:34px;border-radius:50%;background:var(--vegan);color:var(--vegan-ink);font-weight:800;margin-bottom:10px}
.founder{display:grid;grid-template-columns:auto 1fr;gap:22px;align-items:center;background:var(--card);border-radius:var(--r);padding:24px;box-shadow:var(--shadow)}
.founder .mono{width:84px;height:84px}@media(max-width:560px){.founder{grid-template-columns:1fr}}
.pager{display:flex;justify-content:space-between;gap:12px;margin:48px 0;font-weight:600}.pager a{text-decoration:none}
.crumbs{font-size:14px;margin:0 0 10px}.crumbs a{text-decoration:none}
.prose h2{margin-top:40px}.prose li{margin:6px 0}
.cards-print{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:20px}
footer.site{background:#1d2a22;color:#c9d6cd;margin-top:80px;padding:44px 0 30px;font-size:15px}
footer.site a{color:#e8f0ea}footer.site .cols{display:grid;grid-template-columns:2fr 1fr 1fr 1fr;gap:28px}footer.site h2{color:#fff;margin:0 0 8px;font-size:14px;letter-spacing:.1em;text-transform:uppercase}
footer.site ul{list-style:none;padding:0;margin:0}footer.site li{margin:5px 0}footer.site .fine{border-top:1px solid #2f3d34;margin-top:28px;padding-top:16px;font-size:13px;color:#9fb0a5}
@media(max-width:720px){footer.site .cols{grid-template-columns:1fr}}
@media (prefers-reduced-motion:reduce){*{transition:none!important;scroll-behavior:auto!important}}
@media print{header.site,footer.site,.cta,.pager,.hero,.no-print{display:none!important}body{background:#fff}.phrase{box-shadow:none;break-inside:avoid}}
"""

ERRORS_JS = """<script>(function(){var q=new URLSearchParams(location.search).get('error');if(!q)return;document.querySelectorAll('.err[data-e="'+q+'"]').forEach(function(x){x.classList.add('show')});var f=document.querySelector('form.signup');if(f)f.scrollIntoView({block:'center'})})()</script>"""


def signup_form(source, country=""):
    return f"""<form class="signup" method="post" action="/api/subscribe">
<input type="hidden" name="source" value="{e(source)}"><input type="hidden" name="country" value="{e(country)}">
<label class="hp">Leave this empty <input name="website" tabindex="-1" autocomplete="off"></label>
<label class="sr" for="em-{slugify(source)}" style="position:absolute;left:-5000px">Email address</label>
<input id="em-{slugify(source)}" type="email" name="email" required placeholder="Your email address" autocomplete="email" inputmode="email">
<button class="btn" type="submit">Send me the free pack</button>
<label class="consent"><input type="checkbox" name="consent" value="yes" required> <span>Send me the free phrase-card pack and the weekly email (one country, one dish, one phrase). Unsubscribe any time. <a href="/privacy/">Privacy</a>.</span></label>
<p class="err" data-e="email">Please enter a valid email address.</p><p class="err" data-e="consent">Please tick the box so I can send it.</p>
</form>"""


def cta_block(source, country=""):
    return f"""<section class="cta" aria-labelledby="cta-{slugify(source)}">
<div><p class="eyebrow" style="color:#bfe3c9">Free download</p><h2 id="cta-{slugify(source)}">Never go hungry abroad</h2>
<p>Get the pocket phrase cards for all {N_COUNTRIES} countries: the vegan sentence in the local language, what to watch for, and the safest dishes to order. Plus one short email a week.</p>
{signup_form(source, country)}</div>
<div class="pack" aria-hidden="true"><b>Vegan phrase cards</b><ul><li>🇫🇷 Je suis végane…</li><li>🇯🇵 私はヴィーガンです…</li><li>🇲🇽 Sin manteca, por favor…</li><li>🇬🇷 Είναι νηστίσιμο;</li><li>+ {N_COUNTRIES - 4} more countries</li></ul></div>
</section>"""


def adsense_head(path):
    if not ADS:
        return ""
    tag = f'<meta name="google-adsense-account" content="{ADSENSE_CLIENT}">\n'
    if path not in NO_ADS_PATHS:
        tag += f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={ADSENSE_CLIENT}" crossorigin="anonymous"></script>\n'
    return tag


def page(*, path, title, description, body, jsonld=(), indexable=True, og=None, hero="", narrow=False):
    canonical = SITE + path
    robots = "index,follow,max-image-preview:large" if indexable else "noindex,follow"
    canon_tag = f'<link rel="canonical" href="{canonical}">' if indexable else ""
    ld = "\n".join(f'<script type="application/ld+json">{json.dumps(o, ensure_ascii=False)}</script>' for o in jsonld)
    og = og or f"{SITE}/brand/og.png"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<script data-cfasync="false">(function(){{var s=document.createElement("script");s.async=1;s.setAttribute("data-cmp-ab","2");s.src="https://emrldco.com/NjA5NDcy.js?t=609472";document.head.appendChild(s);}})();</script>
<meta name="viewport" content="width=device-width,initial-scale=1">
{adsense_head(path)}<title>{e(title)}</title>
<link rel="alternate" type="application/rss+xml" title="{BRAND}" href="{SITE}/feed.xml">{f'<meta name="p:domain_verify" content="{PINTEREST_VERIFY}">' if PINTEREST_VERIFY else ''}
<meta name="description" content="{e(description)}">
<meta name="robots" content="{robots}">
{canon_tag}
<meta property="og:type" content="website"><meta property="og:site_name" content="{BRAND}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{canonical}"><meta property="og:image" content="{og}">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#2f6b45">
<link rel="icon" href="/brand/mark.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="/brand/apple-touch-icon.png">
<style>{CSS}</style>
{ld}
</head>
<body>
<header class="site"><div class="wrap"><a class="logo" href="/" aria-label="{BRAND} home"><img src="/brand/logo.svg" alt="{BRAND}" width="206" height="40"></a>
<nav class="main" aria-label="Main"><a href="/#countries">Countries</a><a class="wide" href="/#guides">Plan your trip</a><a href="/phrase-cards/">Phrase cards</a><a href="/field-guide/">Field Guide</a><a href="/blog/">Blog</a><a class="wide" href="/about/">About</a><a class="btn sm" href="/free-guide/">Free pack</a></nav></div></header>
<main>
{hero}
<div class="wrap{' narrow' if narrow else ''}">
{body}
</div>
</main>
<footer class="site"><div class="wrap"><div class="cols">
<div><img src="/brand/logo-light.svg" alt="{BRAND}" width="230" height="45"><p style="margin-top:12px">{e(DESCRIPTOR)} Written from over 30 years of travel and {YEARS_VEGAN} years vegan.</p></div>
<div><h2>Explore</h2><ul><li><a href="/#countries">All countries</a></li><li><a href="/phrase-cards/">Phrase cards</a></li><li><a href="/how-to-ask-for-vegan-food/">How to ask for vegan food</a></li><li><a href="/vegan-meals-on-flights/">Vegan meals on flights</a></li><li><a href="/free-guide/">Free pack</a></li><li><a href="/field-guide/">Field Guide (PDF)</a></li><li><a href="/blog/">Blog</a></li></ul></div>
<div><h2>About</h2><ul><li><a href="/about/">About &amp; how I check</a></li><li><a href="/faq/">FAQ</a></li><li><a href="/contact/">Contact</a></li><li><a href="/photo-credits/">Photo credits</a></li></ul></div>
<div><h2>Legal</h2><ul><li><a href="/legal/">Legal overview</a></li><li><a href="/privacy/">Privacy</a></li><li><a href="/terms/">Terms &amp; disclosure</a></li><li><a href="/terms/#refunds">Refunds</a></li></ul></div>
</div><p class="fine">© {YEAR} {BRAND}. Nobody pays to be included. Photos are free-licensed from Wikimedia Commons and credited on each page.</p></div></footer>
{ERRORS_JS}
<script>document.addEventListener("click",function(ev){{var a=ev.target.closest&&ev.target.closest("a[data-aff]");if(a&&navigator.sendBeacon){{navigator.sendBeacon("/api/click",new URLSearchParams({{brand:a.getAttribute("data-aff"),from:location.pathname}}));}}}},true);</script>
</body>
</html>
"""


def org():
    return {"@type": "Organization", "@id": SITE + "/#org", "name": BRAND, "url": SITE + "/",
            "logo": SITE + "/brand/mark-512.png", "slogan": TAGLINE, "email": EMAIL,
            "founder": {"@type": "Person", "name": AUTHOR, "url": SITE + "/about/"}}


def person():
    return {"@type": "Person", "@id": SITE + "/about/#author", "name": AUTHOR, "url": SITE + "/about/",
            "jobTitle": "Founder", "nationality": "New Zealand", "image": SITE + "/brand/richard-prouse-800.webp", "worksFor": {"@id": SITE + "/#org"},
            "description": f"Travelled for over 30 years, with the Royal New Zealand Navy, on cruise ships and superyachts. Vegan since {VEGAN_SINCE}."}


def breadcrumb(items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + p}
                                for i, (n, p) in enumerate(items)]}


# ---------------------------------------------------------------- pages
def hero_block(key, alt, inner, short=False):
    return f"""<section class="hero{' short' if short else ''}">{picture(key, alt, '100vw', eager=True, credit=False)}
<div class="wrap">{inner}</div>{credit_line(key)}</section>"""


def country_page(c, countries, i):
    name, slug = c["name"], c["slug"]
    tname = cap(name)
    path = country_path(c)
    all_dishes = c["dishes"] + c.get("more_dishes", [])
    n_ok = sum(1 for d in all_dishes if d["status"] in ("vegan", "usually"))
    title = f"Vegan Food in {c.get('short', name)}: {len(all_dishes)} Local Dishes and What to Ask For ({YEAR})"
    description = (f"Vegan food in {name}: {n_ok} traditional dishes that are vegan or usually vegan, "
                   f"what to watch for, and a {c['phrase_lang']} phrase card to show your server.")[:158]
    lang = LANG[c["phrase_lang"]]
    roman = f'<span class="roman" lang="{lang}-Latn">{e(c["phrase_roman"])}</span>' if c["phrase_roman"] else ""
    checked = c.get("checked")
    draft = ""
    cards = "\n".join(f"""<li><article class="card"><div class="media">{picture(f"{slug}/{d['name']}", f"{d['name']} ({d['local']})", '(max-width:600px) 100vw, 360px', credit=False)}</div>
<div class="body"><span class="badge {STATUS[d['status']][1]}">{d.get('label') or STATUS[d['status']][0]}</span><h3>{e(d['name'])}</h3><p class="local">{e(d['local'])}</p><p style="margin:4px 0 0">{e(d['note'])}</p></div>{credit_line(f"{slug}/{d['name']}")}</article></li>"""
                      for d in c["dishes"])
    watch = "".join(f"<li>{e(w)}</li>" for w in c["watch"])
    groups = []
    for d in c.get("more_dishes", []):
        if d["group"] not in groups:
            groups.append(d["group"])
    more_html = ""
    if groups:
        more_html = f'<h2 id="more-dishes">More dishes to try in {e(name)}</h2>'
        for g in groups:
            rows = "".join(f"""<li><div><span class="badge {STATUS[d['status']][1]}">{e(d.get('label') or STATUS[d['status']][0])}</span></div><div><h4>{e(d['name'])}</h4><p class="local">{e(d['local'])}</p><p>{e(d['note'])}</p></div></li>"""
                           for d in c["more_dishes"] if d["group"] == g)
            more_html += f'<h3>{e(g)}</h3><ul class="more">{rows}</ul>'
    regions_html = ""
    if c.get("regions"):
        regions_html = f'<h2 id="regions">Region by region</h2><div class="regions">' + "".join(
            f'<div><h3>{e(r["region"])}</h3><p>{e(r["text"])}</p></div>' for r in c["regions"]) + "</div>"
    eat_html = (f'<h2 id="eating-out">Eating out in {e(name)}</h2><ul>' + "".join(f"<li>{e(t)}</li>" for t in c["eating_out"]) + "</ul>") if c.get("eating_out") else ""
    shop_html = (f'<h2 id="shopping">Shopping and self-catering</h2><ul>' + "".join(f"<li>{e(t)}</li>" for t in c["shopping"]) + "</ul>") if c.get("shopping") else ""
    phr_html = ""
    if c.get("phrases"):
        if c["phrase_lang"].startswith("English"):
            phr_html = '<h2 id="phrases">Questions worth asking</h2><ul>' + "".join(f"<li>{e(x['en'])}</li>" for x in c["phrases"]) + "</ul>"
        else:
            rows = "".join(f"""<tr><td>{e(x['en'])}</td><td lang="{lang}">{e(x['local'])}{f'<span class="roman" lang="{lang}-Latn">{e(x["roman"])}</span>' if x.get('roman') else ''}</td></tr>""" for x in c["phrases"])
            phr_html = f'<h2 id="phrases">More useful phrases in {e(c["phrase_lang"])}</h2><table class="phrases"><thead><tr><th>English</th><th>{e(c["phrase_lang"])}</th></tr></thead><tbody>{rows}</tbody></table>'
    faq_html = ""
    if c.get("faqs"):
        faq_html = f'<h2 id="quick-answers">Quick answers</h2><div class="faq">' + "".join(f"<h3>{e(q['q'])}</h3><p>{e(q['a'])}</p>" for q in c["faqs"]) + "</div>"
    prev_c = countries[i - 1] if i > 0 else None
    next_c = countries[i + 1] if i + 1 < len(countries) else None
    pager = ('<nav class="pager" aria-label="More countries">' +
             (f'<a href="{country_path(prev_c)}">&larr; Vegan food in {e(prev_c["name"])}</a>' if prev_c else "<span></span>") +
             (f'<a href="{country_path(next_c)}">Vegan food in {e(next_c["name"])} &rarr;</a>' if next_c else "<span></span>") + "</nav>")
    hero = hero_block(f"{slug}/hero", f"{tname}", f"""<p class="crumbs"><a href="/">Home</a> / <a href="/#countries">Countries</a> / {e(tname)}</p>
<p class="eyebrow" style="color:#bfe3c9">{f"#{c['rank']} most-visited country" if c.get('rank') else ("Top-20 most-visited country" if c.get('top20') else "Vegan food guide")}</p><h1>Vegan Food in {e(name)}</h1>
<p class="lead">How easy: {e(c['ease'])} · Try first: {e(c['first_dish'])}</p>""", short=True)
    body = f"""<article>
<p class="meta" style="margin-top:22px">By <a href="/about/">{AUTHOR}</a> · {('Checked in ' + e(checked) + ' · ') if checked else ''}Updated {nice_date(c.get('updated', CONTENT_UPDATED))}</p>
{draft}
<p class="lead">{e(c['summary'])}</p>
<div class="glance" aria-label="{e(tname)} at a glance"><div><b>How easy</b>{e(c['ease'])}</div><div><b>Word for vegan</b>{e(c['word'])}</div><div><b>Try first</b>{e(c['first_dish'])}</div></div>
<h2 id="dishes">Traditional dishes in {e(name)} that are vegan or can be</h2>
<ul class="grid">{cards}</ul>
<h2 id="watch">What to watch for in {e(name)}</h2>
<ul class="watch">{watch}</ul>
<h2 id="phrase">How to ask for vegan food in {e(c['phrase_lang'])}</h2>
<p>Show this to your server, or save it to your phone. All {N_COUNTRIES} countries are on the <a href="/phrase-cards/">phrase cards page</a>.</p>
<p class="phrase" lang="{lang}"><span class="tag">{e(c['phrase_lang'])}</span>{e(c['phrase'])}{roman}</p>
{more_html}
{cta_block(path, slug)}
{regions_html}
{eat_html}
{shop_html}
{phr_html}
{faq_html}
{book_block(c, path)}
{buy_box()}
<h2 id="plan">Plan your trip to {e(name)}</h2>
<ul>{guide_links(GUIDE_LIST)}</ul>
{f"""<h2 id="why">Why {e(name)}</h2>
<p>{e(tname)} is the number {c['rank']} most-visited country in the world, with {c['arrivals_m']} million international arrivals in 2024 (UN Tourism).</p>""" if c.get('rank') else (f"""<h2 id="why">Why {e(name)}</h2>
<p>{e(tname)} is one of the world's 20 most-visited countries (UN Tourism, 2024).</p>""" if c.get('top20') else "")}
</article>
{pager}"""
    item_list = {"@type": "ItemList", "name": f"Traditional dishes in {name} that are vegan or can be",
                 "itemListElement": [{"@type": "ListItem", "position": k + 1,
                                      "item": {"@type": "Thing", "name": d["name"], "alternateName": d["local"],
                                               "description": f"{d.get('label') or STATUS[d['status']][0]}. {d['note']}"}}
                                     for k, d in enumerate(all_dishes)]}
    article = {"@context": "https://schema.org", "@type": "Article", "headline": f"Vegan Food in {tname}",
               "description": description, "inLanguage": "en", "dateModified": c.get("updated", CONTENT_UPDATED), "image": og_image(f"{slug}/hero"),
               "mainEntityOfPage": SITE + path, "author": person(), "publisher": org(),
               "about": {"@type": "Country", "name": c.get("aka") or tname.replace("The ", "")}, "mainEntity": item_list}
    if checked:
        article["datePublished"] = checked
    crumbs = breadcrumb([("Home", "/"), ("Countries", "/#countries"), (tname, path)])
    return path, page(path=path, title=title, description=description, body=body, jsonld=[article, crumbs],
                      indexable=c["verified"], og=og_image(f"{slug}/hero"), hero=hero)


def home(countries):
    def card(c):
        kicker = f"#{c['rank']} most visited · {e(c['ease'])}" if c.get("rank") else e(c["ease"])
        return f"""<li><a class="card" href="{country_path(c)}"><div class="media">{picture(f"{c['slug']}/hero", cap(c['name']), '(max-width:600px) 100vw, 360px', credit=False)}</div>
<div class="body"><span class="kicker">{kicker}</span><span class="name">Vegan food in {e(c['name'])}</span><span class="muted" style="font-size:15px">Try first: {e(c['first_dish'])}</span></div></a></li>"""
    cards = "\n".join(card(c) for c in countries if c.get("rank"))
    more_cards = "\n".join(card(c) for c in countries if not c.get("rank"))
    hero = hero_block("home/hero", "Fresh vegetables and chillies at a market", f"""<p class="eyebrow" style="color:#bfe3c9">Vegan food travel guides</p>
<h1>Eat like a local.<br>Stay vegan.</h1>
<p class="lead">The traditional dishes of every country that are already vegan, the ones you can ask for, and exactly how to ask. From over 30 years of travel and {YEARS_VEGAN} years vegan.</p>
<p style="display:flex;gap:12px;flex-wrap:wrap;margin-top:22px"><a class="btn" href="/free-guide/">Get the free phrase cards</a><a class="btn ghost" style="color:#fff!important" href="#countries">Browse countries</a></p>
<p style="margin-top:14px;color:#e8f0ea">Travelling with no signal? <a href="/field-guide/" style="color:#fff">Get every guide offline in the Field Guide ({PRICE})</a></p>""")
    body = f"""<h2 id="countries">Start with the world's 10 most-visited countries</h2>
<p class="muted">Ranked by international arrivals in 2024 (UN Tourism). Each guide covers the local dishes, what to watch for, and a phrase card.</p>
<ul class="grid">{cards}</ul>
{f'<h2 id="more-countries">More countries I know well</h2><p class="muted">Each one a country I have eaten my way around, including home, New Zealand.</p><ul class="grid">{more_cards}</ul>' if more_cards else ''}
<h2 id="guides">Plan your trip</h2>
<ul class="plan">{"".join(f'<li><a href="/{g["slug"]}/"><b>{e(g["h1"][0].upper() + g["h1"][1:])}</b><span>{e(g["description"])}</span></a></li>' for g in GUIDE_LIST)}</ul>
{buy_box()}
<h2>How it works</h2>
<ol class="steps"><li><b>Find the dishes that are already vegan.</b><br>Every country has traditional food that never had meat in it. Each guide starts there.</li>
<li><b>Know what to watch for.</b><br>Fish sauce in Thailand, dashi in Japan, lard in Mexico. The hidden ingredients, named up front.</li>
<li><b>Show the phrase card.</b><br>One sentence in the local language that tells the kitchen exactly what you eat.</li></ol>
{cta_block("/")}
<div class="founder"><img class="face" src="/brand/richard-prouse-sq.webp" alt="Richard Prouse" width="96" height="96" loading="lazy"><div><p class="eyebrow">From the founder</p>
<p style="margin:4px 0 8px;font-family:var(--serif);font-size:22px;line-height:1.35">“I've been eating my way around the world for over 30 years. For the last {YEARS_VEGAN}, I've done it vegan. The food is still the best part.”</p>
<p class="meta">{AUTHOR} · <a href="/about/">Read the story</a></p></div></div>"""
    website = {"@context": "https://schema.org", "@type": "WebSite", "@id": SITE + "/#website", "name": BRAND,
               "url": SITE + "/", "description": DESCRIPTOR, "inLanguage": "en", "publisher": {"@id": SITE + "/#org"}}
    return "/", page(path="/", title=f"{BRAND}: Eat Like a Local, Stay Vegan, in Every Country",
                     description=f"The traditional dishes of every country that are already vegan, what to watch for, and free local-language phrase cards. Guides to {N_COUNTRIES} countries.",
                     body=body, jsonld=[website, {"@context": "https://schema.org", **org()}], og=og_image("home/hero"), hero=hero)


def phrase_cards(countries):
    cards = "\n".join(f"""<div><p class="phrase" lang="{LANG[c['phrase_lang']]}"><span class="tag">{e(cap(c['name']))} · {e(c['phrase_lang'])}</span>{e(c['phrase'])}{f'<span class="roman">{e(c["phrase_roman"])}</span>' if c['phrase_roman'] else ''}</p>
<p class="meta">Watch for: {e('; '.join(w.split(' (')[0].split(' in ')[0] for w in c['watch'][:3]))}. <a href="{country_path(c)}">Full guide</a></p></div>""" for c in countries)
    body = f"""<p class="crumbs" style="margin-top:28px"><a href="/">Home</a> / Phrase cards</p>
<h1>Vegan phrase cards for {N_COUNTRIES} countries</h1>
<p class="lead">One sentence in the local language that tells the kitchen exactly what you don't eat. Show it on your phone or print it. Free to use.</p>
<p class="no-print"><a class="btn" href="/free-guide/">Get the printable pocket pack (PDF)</a></p>
<div class="cards-print">{cards}</div>
{cta_block("/phrase-cards/")}"""
    return "/phrase-cards/", page(path="/phrase-cards/", title=f"Vegan Phrase Cards in {N_LANGS} Languages: How to Say 'I'm Vegan' Abroad",
                                  description=f"How to say 'I am vegan' in Japanese, Thai, Hindi, Sinhala, Vietnamese, Greek, Turkish, French, Spanish and more. Free phrase cards for {N_COUNTRIES} countries.",
                                  body=body, jsonld=[breadcrumb([("Home", "/"), ("Phrase cards", "/phrase-cards/")])])


def free_guide():
    hero = hero_block("home/hero", "Fresh vegetables at a market", f"""<p class="eyebrow" style="color:#bfe3c9">Free download</p><h1>Never go hungry abroad</h1>
<p class="lead">The pocket phrase-card pack for {N_COUNTRIES} countries. Free, instantly.</p>""", short=True)
    body = f"""<section class="cta" style="margin-top:-60px;position:relative;z-index:5">
<div><h2>What's in the pack</h2><p>A printable PDF with one card per country: the vegan sentence in the local language, the three things that most often catch vegans out, and the safest traditional dishes to order.</p>
{signup_form("/free-guide/")}</div>
<div class="pack" aria-hidden="true"><b>Inside</b><ul><li>{N_COUNTRIES} countries, {N_LANGS} languages</li><li>Pronunciation for {ROMAN_LIST}</li><li>Hidden ingredients to ask about</li><li>Prints on one sheet per country</li></ul></div></section>
<h2>Why people download it</h2>
<ul class="steps"><li><b>It works without wifi.</b><br>Save the PDF to your phone before you fly.</li><li><b>No awkward explaining.</b><br>Show the card and the kitchen knows exactly what you eat.</li><li><b>One short email a week.</b><br>One country, one dish, one phrase. Unsubscribe in one click.</li></ul>"""
    return "/free-guide/", page(path="/free-guide/", title=f"Free Vegan Phrase-Card Pack for {N_COUNTRIES} Countries (PDF)",
                                description=f"Download the free pocket phrase cards: how to order vegan food in {N_COUNTRIES} countries, what to watch for, and the safest dishes.",
                                body=body, hero=hero)


def go(brand, url, frm):
    # Direct link to the brand so Travelpayouts Drive can turn it into a commission link; data-aff logs the click.
    return f'{e(url)}" data-aff="{brand}'



AFF_NOTE = '<p class="muted small-note">Partner links: if you book, I may earn a small commission at no extra cost to you. It never decides what I recommend.</p>'


def book_block(c, path):
    from urllib.parse import quote_plus
    city = c["book_city"]
    # Klook is active on Travelpayouts; GetYourGuide needs 3 months of traffic first (re-apply then).
    tours = go("klook", f"https://www.klook.com/en-US/search/result/?query={quote_plus('cooking class ' + city)}", path)
    stays = go("booking", f"https://www.booking.com/searchresults.html?ss={quote_plus(city)}", path)
    return f"""<h2 id="book">Book your trip</h2><ul class="plan">
<li><a href="{tours}" rel="sponsored nofollow"><b>Cooking classes in {e(city)}</b><span>Learn the local dishes from people who cook them. Many classes can be made vegan: check the listing or ask before you book.</span></a></li>
<li><a href="{stays}" rel="sponsored nofollow"><b>Places to stay in {e(city)}</b><span>Use the kitchen filter: a fridge and a stove make eating vegan easier.</span></a></li></ul>{AFF_NOTE}"""


def buy_box(where=""):
    return f"""<aside class="buybox"><a href="/field-guide/" aria-label="The Vegan Food Travel Field Guide"><img class="cov" src="{FG_IMG}/cover-360.webp" width="360" height="510" alt="Cover of the Vegan Food Travel Field Guide" loading="lazy"></a>
<div><p class="eyebrow">Offline field guide · {PRICE}</p><h3>Every guide in one PDF, for when you have no signal</h3>
<p>All {N_COUNTRIES} countries and the trip-planning guides: every dish, phrase and hidden ingredient. {EBOOK_PAGES} pages, {REFUND_DAYS}-day money-back guarantee.</p></div>
<div class="acts"><a class="btn" href="{BUY_URL}">Buy for {PRICE}</a><a class="more" href="/field-guide/">Look inside</a></div></aside>"""


def field_guide(countries):
    toc = "".join(f"<li>{e(cap(c['name']))}</li>" for c in countries)
    shots = [("inside-contents", "How to use it, the dish labels and the contents"), ("inside-country", "Each country opens with the phrase to show your server"),
             ("inside-dishes", "Every dish labelled: vegan, check, or ask")]
    inside = "".join(f'<li><figure style="margin:0"><img src="{FG_IMG}/{f}-600.webp" width="600" height="850" alt="{e(cap_)}" loading="lazy"><figcaption>{e(cap_)}</figcaption></figure></li>' for f, cap_ in shots)
    body = f"""<p class="crumbs" style="margin-top:28px"><a href="/">Home</a> / Field Guide</p>
<section class="fg-top"><img class="cov" src="{FG_IMG}/cover-720.webp" srcset="{FG_IMG}/cover-360.webp 360w, {FG_IMG}/cover-720.webp 720w" sizes="(max-width:720px) 240px, 300px" width="720" height="1020" alt="Cover of the Vegan Food Travel Field Guide" fetchpriority="high">
<div><p class="eyebrow">Offline PDF · instant download</p>
<h1>The Vegan Food Travel Field Guide</h1>
<p class="lead">Everything on this site in one {EBOOK_PAGES}-page PDF you can read with no signal: the vegan dishes, what to watch for and the sentence to show your server, for {N_COUNTRIES} countries.</p>
<ul class="ticks"><li>{N_COUNTRIES} countries and {N_LANGS} languages</li><li>Works offline on any phone, tablet or laptop</li><li>Free updates at the same download link</li><li>{REFUND_DAYS}-day money-back guarantee</li></ul>
<p><span class="price">{PRICE}</span> <a class="btn" href="{BUY_URL}">Buy the PDF</a></p>
<p class="muted" style="font-size:14px">Secure payment by Stripe. You go straight to the download page.</p></div></section>
<div class="prose">
<h2 id="look-inside">Look inside</h2><ul class="inside">{inside}</ul>
<h2>Why buy it if the guides are free?</h2>
<p>The guides stay free online. The field guide is for the moments you need them most and can't load a page: a market with no signal, a long flight, a phone on roaming that costs a fortune. It's also the simplest way to support the site{'. The PDF has no ads' if ADS else ': it has no ads'}, and nobody pays to be included.</p>
<h2>What's inside</h2>
<ul><li>{N_COUNTRIES} country chapters: every dish with its vegan label, regions, eating out, shopping and quick answers</li>
<li>The sentence to show your server in each local language, with pronunciation for {ROMAN_LIST}</li>
<li>Extra phrases: no butter, no fish sauce, is there meat stock in it?</li>
<li>How to ask for vegan food anywhere, vegan meals on flights, vegan-friendly accommodation and a packing list</li>
<li>A5 pages that read well on a phone, and search for any dish or country</li></ul>
<h2>Countries</h2><ol class="toc2">{toc}</ol>
<h2>Questions</h2>
<h3>How do I get it?</h3><p>Pay securely with Stripe. You go straight to a download page; bookmark it to download the latest edition again later. Stripe also emails you a receipt.</p>
<h3>Will it be updated?</h3><p>Yes. When I add countries or correct a dish, the file at your download link is updated.</p>
<h3>What if it isn't for me?</h3><p>Email within {REFUND_DAYS} days of buying and you get a full refund. No need to send anything back.</p>
<h3>Something's wrong?</h3><p>Email <a href="mailto:{EMAIL}">{EMAIL}</a> and I'll sort it out.</p>
<p><a class="btn" href="{BUY_URL}">Buy the PDF for {PRICE}</a></p>
<p class="muted">Digital PDF for personal use. General information only: recipes vary, so always confirm ingredients locally.</p></div>"""
    prod = {"@context": "https://schema.org", "@type": "Product", "name": "The Vegan Food Travel Field Guide (PDF)",
            "description": f"Offline guide to vegan food in {N_COUNTRIES} countries.", "image": [f"{SITE}{FG_IMG}/cover-720.webp", f"{SITE}{FG_IMG}/og.jpg"],
            "sku": "VFT-FIELD-GUIDE-PDF", "author": {"@type": "Person", "name": AUTHOR},
            "brand": {"@type": "Brand", "name": BRAND},
            "offers": {"@type": "Offer", "price": "9.00", "priceCurrency": "USD", "availability": "https://schema.org/InStock", "url": SITE + "/field-guide/",
                       "itemCondition": "https://schema.org/NewCondition",
                       "shippingDetails": {"@type": "OfferShippingDetails",
                                           "shippingRate": {"@type": "MonetaryAmount", "value": 0, "currency": "USD"},
                                           "shippingDestination": [{"@type": "DefinedRegion", "addressCountry": c} for c in SHIP_COUNTRIES],
                                           "deliveryTime": {"@type": "ShippingDeliveryTime",
                                                            "handlingTime": {"@type": "QuantitativeValue", "minValue": 0, "maxValue": 0, "unitCode": "DAY"},
                                                            "transitTime": {"@type": "QuantitativeValue", "minValue": 0, "maxValue": 0, "unitCode": "DAY"}}},
                       "hasMerchantReturnPolicy": {"@type": "MerchantReturnPolicy",
                                                   "applicableCountry": SHIP_COUNTRIES,
                                                   "returnPolicyCategory": "https://schema.org/MerchantReturnFiniteReturnWindow",
                                                   "merchantReturnDays": REFUND_DAYS,
                                                   "returnMethod": "https://schema.org/KeepProduct",
                                                   "returnFees": "https://schema.org/FreeReturn",
                                                   "refundType": "https://schema.org/FullRefund",
                                                   "merchantReturnLink": SITE + "/terms/#refunds"}}}
    return "/field-guide/", page(path="/field-guide/", title=f"The Vegan Food Travel Field Guide: {N_COUNTRIES} Countries Offline (PDF)",
                                 description=f"A {EBOOK_PAGES}-page PDF of vegan food in {N_COUNTRIES} countries: dishes, hidden ingredients and local-language phrases, for when you have no signal. {PRICE}.",
                                 body=body, jsonld=[prod, breadcrumb([("Home", "/"), ("Field Guide", "/field-guide/")])], og=f"{SITE}{FG_IMG}/og.jpg", narrow=True)


def field_guide_thanks():
    body = f"""<div class="prose" style="padding:60px 0 10px"><p class="eyebrow">Thank you</p><h1>Your field guide is ready</h1>
<p class="lead">Thank you for buying the guide and supporting the site. Download it now and save it to your phone.</p>
<p><a class="btn" href="{EBOOK_PATH}" download>Download the PDF</a></p>
<p class="muted">Bookmark this page to download the latest edition again. Stripe has emailed your receipt. Any problem: <a href="mailto:{EMAIL}">{EMAIL}</a>.</p>
<p class="muted">The file is for your personal use; please don't share the link.</p></div>"""
    return "/field-guide/thanks/", page(path="/field-guide/thanks/", title="Your field guide download",
                                        description="Download your Vegan Food Travel Field Guide.", body=body, indexable=False, narrow=True)


def thanks():
    body = f"""<div style="padding:60px 0 10px"><p class="eyebrow">You're in</p><h1>Your phrase-card pack is ready</h1>
<p class="lead">Thank you for signing up. Download the pack now and save it to your phone. A copy with the link will also reach your inbox within a few hours.</p>
<p><a class="btn" href="{PDF_PATH}" download>Download the PDF</a></p>
<p class="muted">The weekly email arrives on Sundays: one country, one dish, one phrase. Every email has a one-click unsubscribe link.</p>
<h2>Where are you going next?</h2><p><a href="/#countries">Browse the country guides</a> or open the <a href="/phrase-cards/">phrase cards</a> on your phone.</p>
{buy_box()}</div>"""
    return "/thanks/", page(path="/thanks/", title="Your free phrase-card pack", description="Download your free vegan phrase-card pack.",
                            body=body, indexable=False, narrow=True)


def unsubscribed():
    body = """<div style="padding:60px 0"><h1>You're unsubscribed</h1><p class="lead">You won't get any more emails from Vegan Food Travel. Safe travels, and good eating.</p>
<p>Changed your mind? <a href="/free-guide/">Sign up again</a>.</p></div>"""
    return "/unsubscribed/", page(path="/unsubscribed/", title="Unsubscribed", description="You have been unsubscribed.",
                                  body=body, indexable=False, narrow=True)


def about():
    body = f"""<div class="prose" style="padding-top:40px"><p class="crumbs"><a href="/">Home</a> / About</p>
<h1>I've been eating my way around the world for over 30 years. For the last {YEARS_VEGAN}, I've done it vegan.</h1>
<figure class="portrait"><img src="/brand/richard-prouse-800.webp" srcset="/brand/richard-prouse-480.webp 480w, /brand/richard-prouse-800.webp 800w" sizes="(max-width:600px) 100vw, 300px" width="800" height="1000" alt="Richard Prouse, founder of Vegan Food Travel" fetchpriority="high"></figure>
<p class="lead">I'm {AUTHOR}, a New Zealander and a foodie. Travel has been part of my working life from the start, and food has always been my favourite part of it.</p>
<h2>How I got here</h2>
<p>I started travelling with the Royal New Zealand Navy. Later I worked on cruise ships and superyachts, and since then I've kept travelling for work and on holiday. Over 30 years that has added up to dozens of countries, and in every one of them I've gone looking for what the locals eat.</p>
<p>When I went vegan in {VEGAN_SINCE}, people assumed that part of travel was over for me. It wasn't. In most countries, some of the best traditional dishes are already vegan. Others are one simple request away. You just need to know which ones, and how to ask.</p>
<h2>What this site is for</h2>
<p>{BRAND} closes the gap between what vegan travellers worry about and what is actually on the table. Each guide covers one country:</p>
<ul><li>the dishes that are vegan by tradition</li>
<li>the ones you can ask for vegan, and exactly what to say</li>
<li>the hidden ingredients to watch for, like fish stock or lard</li>
<li>a phrase card in the local language to show your server</li></ul>
<p>No lectures, and no sad side salads. Just the local food, eaten the local way.</p>
<h2>My promises to you</h2>
<ul><li>I've been to every country I cover and eaten the food there.</li>
<li>Nobody pays to be included. Some links may earn a commission; they never decide what I recommend.</li>
<li>If something has changed, <a href="/contact/">tell me</a>. Corrections are dated on the page.</li></ul></div>
{cta_block("/about/")}"""
    p = {"@context": "https://schema.org", "@type": "AboutPage", "url": SITE + "/about/", "mainEntity": person(), "publisher": org()}
    return "/about/", page(path="/about/", title=f"About {BRAND}: Over 30 Years of Travel, {YEARS_VEGAN} Years Vegan",
                           description=f"{AUTHOR} has travelled to dozens of countries for over 30 years, with the Navy, on cruise ships and superyachts, and has been vegan since {VEGAN_SINCE}.",
                           body=body, jsonld=[p], narrow=True)


def contact():
    body = f"""<div class="prose" style="padding-top:40px"><h1>Contact</h1>
<p class="lead">Spotted something that has changed, or want a country covered next? Email me.</p>
<p style="font-size:22px"><a href="mailto:{EMAIL}">{EMAIL}</a></p>
<p class="muted">I read every message. Corrections to a guide are dated on the page.</p></div>"""
    return "/contact/", page(path="/contact/", title=f"Contact {BRAND}", description=f"Email {BRAND} at {EMAIL}.", body=body, narrow=True)


def privacy():
    ADS_PRIVACY = (f"""<h2 id="advertising">Advertising</h2><p>Some pages show ads served by Google AdSense. Ads help keep the guides free.</p>
<ul><li>Third-party vendors, including Google, use cookies to serve ads based on your previous visits to this website or other websites.</li>
<li>Google's use of advertising cookies lets it and its partners serve ads to you based on your visits to this site and/or other sites on the internet.</li>
<li>You can opt out of personalised advertising in <a href="https://adssettings.google.com/" rel="nofollow">Google Ads Settings</a>, or opt out of some third-party vendors' cookies at <a href="https://www.aboutads.info/choices/" rel="nofollow">aboutads.info</a>.</li>
<li>If you are in the UK, the EU or Switzerland, you are asked for consent before personalised ads are shown, and you can change your choice at any time.</li>
<li>Read <a href="https://policies.google.com/technologies/partner-sites" rel="nofollow">how Google uses information from sites that use its services</a>.</li></ul>
<p>Ads are never shown on the Field Guide, sign-up or legal pages, and advertisers never decide what the guides recommend.</p>""" if ADS else "")
    body = f"""<div class="prose" style="padding-top:40px"><p class="crumbs"><a href="/">Home</a> / <a href="/legal/">Legal</a> / Privacy</p><h1>Privacy</h1><p class="meta">Last updated {nice_date(LEGAL_UPDATED)}</p>
<p>{BRAND} collects as little as possible. This page explains what, why, and your choices.</p>
<h2 id="who">Who is responsible</h2><p>{BRAND} is run by {AUTHOR} in New Zealand. For anything about your information, email <a href="mailto:{EMAIL}">{EMAIL}</a> or write to {POSTAL}.</p>
<h2>If you sign up</h2><ul><li>I store your email address, the page you signed up on, the date, the country your connection came from (from Cloudflare), and the wording you agreed to.</li>
<li>I use it only to send what you asked for: the phrase-card pack and the weekly email. I never sell or share your address.</li>
<li>Every email has a one-click unsubscribe link. You can also email <a href="mailto:{EMAIL}">{EMAIL}</a> to have your details deleted.</li>
<li>Signups are stored in a Cloudflare D1 database. Emails are sent through Resend, an email delivery provider that processes your address only to deliver them.</li></ul>
<h2 id="purchases">If you buy the Field Guide</h2><ul><li>Payment is handled by Stripe. Your card details go to Stripe, not to me; I never see or store your full card number.</li>
<li>Stripe shares with me what is needed to run the sale: your name, email address, country, the amount and the date. Stripe's own use of your data is covered by the <a href="https://stripe.com/privacy" rel="nofollow">Stripe privacy policy</a>.</li>
<li>I keep purchase records for as long as New Zealand tax law requires (currently seven years), and use your email only to deal with your purchase, such as a refund or a question you send me.</li></ul>
<h2>Analytics</h2><p>The site uses Cloudflare Web Analytics, which counts visits without cookies and without tracking you across sites.</p>
{ADS_PRIVACY}<h2 id="cookies">Cookies and partner links</h2><p>{"The site itself sets no cookies, but the Google ads described above do." if ADS else "The site itself sets no cookies."} Pages load a script from Travelpayouts, the affiliate network I use, which turns links to booking sites such as GetYourGuide and Booking.com into partner links. When you click one, Travelpayouts and the booking site may use cookies to record that the booking came from this site, so I can earn a commission at no cost to you. The site also counts partner-link clicks (which page, which brand), without any personal details.</p>
<h2>Where your information is stored</h2><p>Cloudflare, Resend and Stripe run their services from data centres outside New Zealand, including in the United States, so your details may be stored there. Each provider handles them under its own published privacy and security terms, and only to provide its service to this site.</p>
<h2>Your rights</h2><p>You can ask to see, correct or delete your information at any time by emailing <a href="mailto:{EMAIL}">{EMAIL}</a>. If you are in New Zealand, the Privacy Act 2020 applies; in the UK or EU, the GDPR. You can complain to your local privacy regulator; in New Zealand that is the Office of the Privacy Commissioner.</p></div>"""
    return "/privacy/", page(path="/privacy/", title="Privacy Policy", description=f"How {BRAND} handles your information.", body=body, narrow=True)


def terms():
    body = f"""<div class="prose" style="padding-top:40px"><p class="crumbs"><a href="/">Home</a> / <a href="/legal/">Legal</a> / Terms</p><h1>Terms and disclosure</h1><p class="meta">Last updated {nice_date(LEGAL_UPDATED)}</p>
<p>By using {BRAND} you agree to these terms. {BRAND} is run by {AUTHOR} in New Zealand.</p>
<h2 id="information">Information, not a guarantee</h2><p>Recipes change between kitchens. The guides say what is traditional and what to ask about, but always confirm ingredients where you eat, especially if you have an allergy. The guides are general information, not medical or dietary advice.</p>
<h2 id="affiliates">Independence and affiliate disclosure</h2><p>Nobody pays to be included or to be ranked. Some links may be affiliate links, which earn a small commission at no cost to you. They are marked, and they never decide what is recommended.</p>
<h2>Paid products</h2><p>The Field Guide is a digital PDF for your personal use, sold through Stripe. Please don't share or resell the file. If there's a problem with your purchase, email <a href="mailto:{EMAIL}">{EMAIL}</a>.</p>
<h2 id="refunds">Refunds</h2><p>If the Field Guide isn't useful to you, email <a href="mailto:{EMAIL}">{EMAIL}</a> within {REFUND_DAYS} days of buying and you get a full refund to your original payment method. You don't need to return anything; please delete the file. There is nothing to ship: the PDF is a download, delivered instantly at no cost.</p>
<h2>Photos</h2><p>Photos are free-licensed from Wikimedia Commons under the licences shown beside each one, resized for the web. See <a href="/photo-credits/">photo credits</a>.</p>
<h2>Copyright</h2><p>Text © {YEAR} {BRAND}. Phrase cards may be printed and shared for personal use.</p>
<h2 id="consumer">Your consumer rights</h2><p>Nothing in these terms takes away rights you have under consumer law, such as New Zealand's Consumer Guarantees Act 1993 and Fair Trading Act 1986, or the consumer laws of the country you live in.</p>
<h2>Changes and governing law</h2><p>If these terms change, the new version is posted here with a new date. These terms are governed by the laws of New Zealand.</p>
<h2>Contact</h2><p><a href="mailto:{EMAIL}">{EMAIL}</a> · {POSTAL}</p></div>"""
    return "/terms/", page(path="/terms/", title="Terms and Disclosure", description=f"Terms of use, independence and affiliate disclosure for {BRAND}.", body=body, narrow=True)


def photo_credits():
    rows = []
    for key, c in sorted(CREDITS.items()):
        where = key.replace("/", " · ").replace("home", "Home page")
        lic = f'<a href="{e(c["license_url"])}" rel="license nofollow">{e(c["license"])}</a>' if c.get("license_url") else e(c["license"])
        rows.append(f'<tr><td>{e(cap(where))}</td><td><a href="{e(c["page"])}" rel="nofollow">{e(c["author"])}</a></td><td>{lic}</td></tr>')
    table = ("<table style='width:100%;border-collapse:collapse;font-size:14px'><thead><tr><th align=left>Where</th><th align=left>Photographer</th><th align=left>Licence</th></tr></thead><tbody>"
             + "".join(rows) + "</tbody></table>") if rows else "<p>Photo credits are being prepared.</p>"
    body = f"""<div class="prose" style="padding-top:40px"><h1>Photo credits</h1><p>All photos come from Wikimedia Commons under free licences and have been resized for the web. Thank you to every photographer.</p>{table}</div>"""
    return "/photo-credits/", page(path="/photo-credits/", title="Photo Credits", description="Credits and licences for photos used on Vegan Food Travel.",
                                   body=body, indexable=False, narrow=True)


def faq(countries):
    names = ", ".join(cap(c["name"]) for c in countries)
    qa = [
        ("About the site", [
            (f"What is {BRAND}?",
             f"A set of free guides to the traditional local food of {N_COUNTRIES} countries, for vegans. Each guide shows which dishes are vegan by tradition, which you can ask for vegan, what hidden ingredients to watch for, and a sentence in the local language to show your server.",
             f"A set of free guides to the traditional local food of {N_COUNTRIES} countries, for vegans. Each guide shows which dishes are vegan by tradition, which you can ask for vegan, what hidden ingredients to watch for, and a sentence in the local language to show your server."),
            ("Who writes the guides?",
             f"{AUTHOR}, a New Zealander who has travelled for over 30 years and has been vegan since {VEGAN_SINCE}.",
             f'<a href="/about/">{AUTHOR}</a>, a New Zealander who has travelled for over 30 years and has been vegan since {VEGAN_SINCE}.'),
            ("Which countries do you cover?",
             f"{names}. I only cover countries I have been to and eaten in.",
             f'{e(names)}. I only cover countries I have been to and eaten in. <a href="/#countries">See all the country guides</a>.'),
            ("Can I suggest a country or a correction?",
             f"Yes. Email {EMAIL}. Corrections are dated on the guide they change.",
             f'Yes. Email <a href="mailto:{EMAIL}">{EMAIL}</a>. Corrections are dated on the guide they change.'),
        ]),
        ("Using the guides", [
            ("What do the dish labels mean?",
             "Vegan by tradition: the standard recipe has no animal products. Usually vegan, check: most versions are vegan, but some cooks add an animal ingredient. Ask for it vegan: easy to make vegan if you ask. Not vegan as standard: included so you know what to avoid or ask about.",
             "<b>Vegan by tradition</b>: the standard recipe has no animal products. <b>Usually vegan: check</b>: most versions are vegan, but some cooks add an animal ingredient. <b>Ask for it vegan</b>: easy to make vegan if you ask. <b>Not vegan as standard</b>: included so you know what to avoid or ask about."),
            ("Are the guides safe to rely on if I have a food allergy?",
             "No. Recipes vary between kitchens, and the guides are general information. If you have an allergy, always confirm ingredients with the people who cook your food.",
             "No. Recipes vary between kitchens, and the guides are general information. If you have an allergy, always confirm ingredients with the people who cook your food."),
            ("How do I ask for vegan food where I don't speak the language?",
             "Show the phrase card for that country: one sentence in the local language that says exactly what you don't eat. The how-to-ask guide covers the three questions that work almost anywhere.",
             'Show the <a href="/phrase-cards/">phrase card</a> for that country: one sentence in the local language that says exactly what you don\'t eat. <a href="/how-to-ask-for-vegan-food/">How to ask for vegan food</a> covers the three questions that work almost anywhere.'),
            ("Can I print and share the phrase cards?",
             "Yes, for personal use. Print them, save them to your phone or give them to friends you travel with.",
             "Yes, for personal use. Print them, save them to your phone or give them to friends you travel with."),
        ]),
        ("The free pack and emails", [
            ("What is the free phrase-card pack?",
             f"A printable PDF with one card per country: the vegan sentence in the local language, the things that most often catch vegans out, and the safest traditional dishes to order. It's free when you sign up.",
             f'A printable PDF with one card per country: the vegan sentence in the local language, the things that most often catch vegans out, and the safest traditional dishes to order. It\'s free when you <a href="/free-guide/">sign up</a>.'),
            ("How often will you email me?",
             "A short welcome series after you sign up, then one email each Sunday: one country, one dish, one phrase.",
             "A short welcome series after you sign up, then one email each Sunday: one country, one dish, one phrase."),
            ("How do I unsubscribe?",
             f"Click the unsubscribe link at the bottom of any email. It takes one click. You can also email {EMAIL} to have your details deleted.",
             f'Click the unsubscribe link at the bottom of any email. It takes one click. You can also email <a href="mailto:{EMAIL}">{EMAIL}</a> to have your details deleted.'),
        ]),
        ("The Field Guide (PDF)", [
            ("What is the Field Guide?",
             f"Every guide on the site in one {EBOOK_PAGES}-page PDF you can read with no signal, for {PRICE}. The guides stay free online; the PDF is for markets, flights and roaming.",
             f'Every guide on the site in one {EBOOK_PAGES}-page PDF you can read with no signal, for {PRICE}. The guides stay free online; the PDF is for markets, flights and roaming. <a href="/field-guide/">See what\'s inside</a>.'),
            ("How do I get the Field Guide after paying?",
             "Pay securely with Stripe and you go straight to a download page. Bookmark it to download the latest edition again later. Stripe also emails your receipt.",
             "Pay securely with Stripe and you go straight to a download page. Bookmark it to download the latest edition again later. Stripe also emails your receipt."),
            ("Can I get a refund?",
             f"Yes. Email {EMAIL} within {REFUND_DAYS} days of buying for a full refund. You don't need to return anything.",
             f'Yes. Email <a href="mailto:{EMAIL}">{EMAIL}</a> within {REFUND_DAYS} days of buying for a full refund. You don\'t need to return anything. See the <a href="/terms/#refunds">refund terms</a>.'),
        ]),
        ("Money and independence", [
            ("Do restaurants or brands pay to be included?",
             "No. Nobody pays to be included or ranked.",
             "No. Nobody pays to be included or ranked."),
            ("How does the site make money?",
             "From the Field Guide, and from some partner links: if you book through one, I may earn a small commission at no extra cost to you. Partner links are marked and never decide what I recommend.",
             'From the <a href="/field-guide/">Field Guide</a>, and from some partner links: if you book through one, I may earn a small commission at no extra cost to you. Partner links are marked and never decide what I recommend. See the <a href="/terms/#affiliates">affiliate disclosure</a>.'),
        ]),
    ]
    sections = "".join(f'<h2>{e(h)}</h2><div class="faq">' + "".join(f"<h3>{e(q)}</h3><p>{a_html}</p>" for q, _, a_html in items) + "</div>"
                       for h, items in qa)
    body = f"""<div class="prose" style="padding-top:40px"><p class="crumbs"><a href="/">Home</a> / FAQ</p>
<h1>Frequently asked questions</h1>
<p class="lead">Quick answers about the guides, the free pack, the Field Guide and how the site is run. Country-specific questions are answered at the end of each <a href="/#countries">country guide</a>.</p>
{sections}
<p class="muted" style="margin-top:36px">Not answered here? Email <a href="mailto:{EMAIL}">{EMAIL}</a>.</p></div>
{cta_block("/faq/")}"""
    ld = {"@context": "https://schema.org", "@type": "FAQPage", "url": SITE + "/faq/",
          "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for _, items in qa for q, a, _ in items]}
    return "/faq/", page(path="/faq/", title=f"FAQ: {BRAND}", description=f"Answers about {BRAND}: the country guides, dish labels, the free phrase-card pack, the Field Guide PDF, refunds and how the site is funded.",
                         body=body, jsonld=[ld, breadcrumb([("Home", "/"), ("FAQ", "/faq/")])], narrow=True)


def legal():
    rows = [("Privacy policy", "/privacy/", "What is collected when you sign up or buy, who processes it, and your rights."),
            ("Cookies", "/privacy/#cookies", "Google ads use cookies; you can choose how they are used." if ADS else "The site sets no cookies of its own; partner links may, only when you click one."),
            ("Terms of use", "/terms/", "The rules for using the site, the phrase cards and the Field Guide."),
            *([("Advertising", "/privacy/#advertising", "How Google AdSense ads work on this site and how to opt out of personalised ads.")] if ADS else []),
            ("Affiliate disclosure", "/terms/#affiliates", "How partner links work and why they never decide what is recommended."),
            ("Refund policy", "/terms/#refunds", f"Full refund on the Field Guide within {REFUND_DAYS} days. Nothing to return."),
            ("Food and allergy disclaimer", "/terms/#information", "The guides are general information; always confirm ingredients where you eat."),
            ("Your consumer rights", "/terms/#consumer", "Nothing on this site takes away your rights under consumer law."),
            ("Photo credits and licences", "/photo-credits/", "Every photo, its photographer and its free licence.")]
    items = "".join(f'<li><a href="{p}"><b>{e(t)}</b><span>{e(d)}</span></a></li>' for t, p, d in rows)
    body = f"""<div class="prose" style="padding-top:40px"><p class="crumbs"><a href="/">Home</a> / Legal</p>
<h1>Legal</h1><p class="meta">Last updated {nice_date(LEGAL_UPDATED)}</p>
<p class="lead">Everything legal about {BRAND}, in one place and in plain English.</p>
<ul class="plan">{items}</ul>
<h2>Who runs this site</h2>
<p>{BRAND} is run by {AUTHOR} in New Zealand.</p>
<ul><li>Email: <a href="mailto:{EMAIL}">{EMAIL}</a></li><li>Postal address: {POSTAL}</li><li>Payments: processed by Stripe</li><li>Hosting: Cloudflare</li></ul>
<p class="muted">Questions about any of these pages? Email <a href="mailto:{EMAIL}">{EMAIL}</a>.</p></div>"""
    return "/legal/", page(path="/legal/", title=f"Legal: Privacy, Terms, Refunds and Disclosures | {BRAND}",
                           description=f"All legal information for {BRAND}: privacy policy, cookies, terms of use, affiliate disclosure, refund policy and who runs the site.",
                           body=body, jsonld=[breadcrumb([("Home", "/"), ("Legal", "/legal/")])], narrow=True)


# ---------------------------------------------------------------- blog
EASE_GROUPS = [  # (heading, intro, test on the guide's own ease rating)
    ("Very easy", "Vegan options are widely labelled and easy to find, even away from the big cities.", lambda s: s.startswith("Very easy")),
    ("Easy", "Vegan food is easy to find and most kitchens understand the request. Some need one extra question, noted in each rating.", lambda s: s in ("Easy",) or s.startswith("Easy, ")),
    ("Easy once you know one word", "One local word unlocks a whole vegetarian tradition. Learn it before you land.", lambda s: s.startswith("Easy if")),
    ("Easy in cities, harder outside them", "Big cities have vegan restaurants; in the countryside you rely on the traditional dishes and on asking.", lambda s: s.startswith("Easy in")),
    ("Medium", "Good vegan dishes exist, but animal fats and stocks are common. Ask every time.", lambda s: s.startswith("Medium")),
    ("Hard without planning", "Hidden animal ingredients such as fish stock are common, even in dishes that look vegetarian. Plan your meals and carry the phrase card.", lambda s: s.startswith("Hard")),
]
WATCH_THEMES = [
    ("Meat, chicken or fish stock in soups, rice and sauces", ("stock", "broth", "caldo", "brühe", "bouillon", "dashi")),
    ("Butter, ghee or lard", ("butter", "ghee", "lard", "schmalz", "manteca", "dripping")),
    ("Fish sauce, shrimp paste or dried fish", ("fish sauce", "shrimp", "maldive fish", "bonito", "anchov", "worcestershire", "oyster sauce", "fish crackers")),
    ("Egg in batters, pasta, noodles and rice", ("egg",)),
    ("Cheese, cream or yoghurt added on top", ("cheese", "queso", "cream", "yogurt", "yoghurt", "parmesan", "feta", "paneer")),
    ("Bits of meat added to vegetable dishes", ("ham", "bacon", "lardons", "speck", "chouriço", "minced meat")),
    ("Honey and gelatine in sweets and drinks", ("honey", "gelatine")),
]


def dish_li(d):
    local = f" <i>({e(d['local'])})</i>" if d.get("local") and d["local"] != d["name"] else ""
    return f"<li><b>{e(d['name'])}</b>{local}: {e(d['note'])}</li>"


def blog_posts(countries):
    posts = []
    # 1. Dishes that are vegan by tradition
    rows = []
    for c in countries:
        v = [d for d in c["dishes"] + c.get("more_dishes", []) if d["status"] == "vegan"]
        if v:
            rows.append((c, v))
    rows.sort(key=lambda r: -len(r[1]))
    total = sum(len(v) for _, v in rows)
    secs = "".join(f'<h2>{e(cap(c["name"]))} <span class="muted" style="font-size:16px;font-weight:400">· {len(v)} dish{"es" if len(v) > 1 else ""}</span></h2><ul>'
                   + "".join(dish_li(d) for d in v)
                   + f'</ul><p><a href="{country_path(c)}">Full {e(cap(c["name"]))} guide</a></p>' for c, v in rows)
    top = ", ".join(f"{cap(c['name'])} ({len(v)})" for c, v in rows[:3])
    posts.append({"slug": "dishes-that-are-already-vegan", "kicker": "Round-up",
                  "title": f"{total} Traditional Dishes That Are Already Vegan, from {len(rows)} Countries",
                  "h1": f"{total} traditional dishes that are already vegan, from {len(rows)} countries",
                  "description": f"The local dishes whose standard recipe has no animal products, country by country: from socca in Nice to Turkish and Greek olive-oil dishes. {total} dishes in {len(rows)} countries.",
                  "lead": f"You don't need a vegan restaurant to eat well abroad. These {total} dishes are vegan in their traditional recipe, so you can order them where the locals eat. The countries with the most: {top}.",
                  "body": f"""<p>Every dish below is marked <span class="badge s-vegan">Vegan by tradition</span> in its country guide: the standard recipe has no meat, fish, dairy, eggs or honey. Kitchens can still change a recipe, so ask the question on the <a href="/phrase-cards/">phrase card</a> when you order, especially in tourist areas.</p>
<p>Dishes marked "usually vegan" or "ask for it vegan" are not listed here; you'll find hundreds more of those in the country guides.</p>{secs}
<h2>How to use this list</h2><ul><li>Save the dish names for the country you're visiting and look for them on menus and market stalls.</li>
<li>Learn the local name: it's shown in brackets where it differs from the English one.</li>
<li>Still ask. "Is there butter, meat stock or fish in this?" takes five seconds and saves a bad surprise. <a href="/how-to-ask-for-vegan-food/">How to ask for vegan food</a> has the three questions that work almost anywhere.</li></ul>"""})
    # 2. Hidden animal ingredients
    counts = []
    for theme, keys in WATCH_THEMES:
        hit = [c for c in countries if any(any(k in w.lower() for k in keys) for w in c["watch"])]
        counts.append((theme, hit))
    counts.sort(key=lambda t: -len(t[1]))
    table = ('<table class="phrases"><thead><tr><th>What to watch for</th><th>Countries where it\'s a top watch-out</th></tr></thead><tbody>'
             + "".join(f"<tr><td>{e(t)}</td><td>{len(h)} of {len(countries)}: {e(', '.join(c.get('short') or c['name'] for c in h))}</td></tr>" for t, h in counts if h)
             + "</tbody></table>")
    per = "".join(f'<h3><a href="{country_path(c)}">{e(cap(c["name"]))}</a></h3><ul>' + "".join(f"<li>{e(w)}</li>" for w in c["watch"]) + "</ul>" for c in countries)
    posts.append({"slug": "hidden-animal-ingredients-abroad", "kicker": "What to watch for",
                  "title": f"Hidden Animal Ingredients to Watch for Abroad, in {len(countries)} Countries",
                  "h1": f"Hidden animal ingredients to watch for abroad, in {len(countries)} countries",
                  "description": f"The animal ingredients that most often end up in 'vegetable' dishes abroad: stock, butter, lard, fish sauce, shrimp paste and more. The top watch-outs for {len(countries)} countries.",
                  "lead": f"Most vegan slip-ups abroad don't come from meat on the plate. They come from what you can't see: the stock in the rice, the butter on the vegetables, the fish sauce in the dressing. Here are the top watch-outs from all {len(countries)} country guides.",
                  "body": f"""<h2>The most common hidden ingredients</h2><p>Each country guide lists the four or five things that most often catch vegans out there. Grouped together, the same few culprits come up again and again:</p>{table}
<p>The lesson: a dish that looks like vegetables can still be cooked in meat stock or animal fat. Ask about the cooking liquid and the fat, not just what's in the bowl.</p>
<h2>Country by country</h2>{per}
<h2>What to say</h2><p>Each <a href="/phrase-cards/">phrase card</a> names the ingredients you don't eat in the local language, so the kitchen knows that "no meat" also means no stock, no lard and no fish sauce. Recipes vary, so always confirm, especially if you have an allergy.</p>"""})
    # 3. Easiest countries
    groups = ""
    for head, intro, test in EASE_GROUPS:
        cs = [c for c in countries if test(c["ease"])]
        if not cs:
            continue
        lis = "".join(f'<li><a href="{country_path(c)}"><b>{e(cap(c["name"]))}</b><span><i>{e(c["ease"])}.</i> {e(c["summary"])}</span></a></li>' for c in cs)
        groups += f'<h2>{e(head)} <span class="muted" style="font-size:16px;font-weight:400">· {len(cs)}</span></h2><p>{e(intro)}</p><ul class="plan">{lis}</ul>'
    posts.append({"slug": "easiest-countries-for-vegan-travel", "kicker": "Trip planning",
                  "title": f"The Easiest Countries for Vegan Travel: {len(countries)} Countries Grouped by How Much Planning They Take",
                  "h1": f"The easiest countries for vegan travel, grouped by how much planning they take",
                  "description": f"Which countries are easy for vegans and which need planning? {len(countries)} countries grouped from very easy (Australia, New Zealand) to hard without planning (Japan).",
                  "lead": f"Some countries make vegan travel effortless. Others are wonderful once you know what to order, and a few need real planning. Here are all {len(countries)} countries on this site, grouped by the ease rating in each guide.",
                  "body": f"""<p>The rating is about eating vegan in everyday places, not about how many vegan restaurants a capital city has. A country can be hard in general and still have a great vegan scene in one city, so read the full guide before you decide.</p>{groups}
<h2>Before you go, anywhere</h2><ul><li>Save the <a href="/phrase-cards/">phrase card</a> for the country to your phone.</li><li>Order a vegan meal for your flight at least 48 hours ahead: see <a href="/vegan-meals-on-flights/">vegan meals on flights</a>.</li><li>Book somewhere with a kitchen if the country is rated medium or hard: see <a href="/vegan-friendly-accommodation/">vegan-friendly accommodation</a>.</li></ul>"""})
    for p in posts:
        p["date"] = BLOG_DATE
    return posts


def weekly_posts(countries):
    """One 'dish of the week' post per Sunday email in data/weekly_log.json, published from that Sunday."""
    log_path = ROOT / "data/weekly_log.json"
    if not log_path.exists():
        return []
    by = {c["slug"]: c for c in countries}
    posts, seen = [], set()
    for row in json.loads(log_path.read_text()):
        c = by.get(row["country"])
        if not c or row["date"] > TODAY:
            continue
        all_d = c["dishes"] + c.get("more_dishes", [])
        d = next((x for x in all_d if x["name"] == row["dish"]), None)
        if not d:
            continue
        slug = f"{slugify(d['name'])}-in-{c['slug']}"
        if slug in seen:
            continue
        seen.add(slug)
        name, tname = c["name"], cap(c["name"])
        label = d.get("label") or STATUS[d["status"]][0]
        lang = LANG[c["phrase_lang"]]
        roman = f'<span class="roman" lang="{lang}-Latn">{e(c["phrase_roman"])}</span>' if c["phrase_roman"] else ""
        others = [x for x in all_d if x is not d and x["status"] in ("vegan", "usually")][:8]
        more = "".join(f"""<li><div><span class="badge {STATUS[x['status']][1]}">{e(x.get('label') or STATUS[x['status']][0])}</span></div><div><h4>{e(x['name'])}</h4><p class="local">{e(x['local'])}</p><p>{e(x['note'])}</p></div></li>""" for x in others)
        local = f" ({d['local']})" if d.get("local") and d["local"] != d["name"] else ""
        body = f"""<p class="post-photo">{picture(f"{c['slug']}/{d['name']}", f"{d['name']}{local}", '(max-width:760px) 100vw, 760px') if photo(f"{c['slug']}/{d['name']}") else picture(f"{c['slug']}/hero", tname, '(max-width:760px) 100vw, 760px')}</p>
<h2>The dish</h2>
<p><span class="badge {STATUS[d['status']][1]}">{e(label)}</span></p>
<p><b>{e(d['name'])}</b>{f' <i>({e(d["local"])})</i>' if local else ''}. {e(d['note'])}</p>
<h2>How to order it vegan in {e(name)}</h2>
<p>Show this to your server, or save it to your phone:</p>
<p class="phrase" lang="{lang}"><span class="tag">{e(c['phrase_lang'])}</span>{e(c['phrase'])}{roman}</p>
<h2>What to watch for in {e(name)}</h2>
<ul class="watch">{''.join(f"<li>{e(w)}</li>" for w in c['watch'])}</ul>
{f'<h2>More vegan dishes to try in {e(name)}</h2><ul class="more">{more}</ul>' if more else ''}
<p><a class="btn" href="{country_path(c)}">Read the full {e(tname)} guide</a></p>
<p class="muted">This post first went out as the Sunday email: one country, one dish, one phrase. Recipes vary between kitchens, so always confirm ingredients where you eat.</p>"""
        posts.append({"slug": slug, "kicker": "Dish of the week", "date": row["date"], "weekly": True,
                      "og": og_image(f"{c['slug']}/hero"), "country": c["slug"], "dish": d["name"],
                      "title": f"Vegan in {c.get('short', name)}: {d['name']}{local} | {BRAND}",
                      "h1": f"Dish of the week: {d['name']} in {name}",
                      "description": f"{d['name']}{local} in {name}: {label.lower()}. What it is, how to order it vegan in {c['phrase_lang']}, and what to watch for.",
                      "lead": f"This week's dish comes from {name}: {d['name']}{local}, {label.lower()}. Here's what it is, how to ask for it, and what else to look for.",
                      "body": body})
    return sorted(posts, key=lambda q: q["date"], reverse=True)


def blog_post(p, posts):
    path = f"/blog/{p['slug']}/"
    others = "".join(f'<li><a href="/blog/{q["slug"]}/">{e(q["h1"][0].upper() + q["h1"][1:])}</a></li>' for q in [q for q in posts if q is not p][:6])
    body = f"""<div class="prose" style="padding-top:40px"><p class="crumbs"><a href="/">Home</a> / <a href="/blog/">Blog</a></p>
<p class="eyebrow">{e(p['kicker'])}</p>
<h1>{e(p['h1'][0].upper() + p['h1'][1:])}</h1>
<p class="meta">By <a href="/about/">{AUTHOR}</a> · {nice_date(p['date'])}</p>
<p class="lead">{e(p['lead'])}</p>
{p['body']}
{buy_box()}
<h2>More from the blog</h2><ul>{others}</ul></div>
{cta_block(path)}"""
    art = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": p["h1"][0].upper() + p["h1"][1:], "description": p["description"],
           "inLanguage": "en", "datePublished": p["date"], "dateModified": p["date"], "mainEntityOfPage": SITE + path,
           "image": p.get("og") or f"{SITE}/brand/og.png", "author": person(), "publisher": org()}
    crumbs = breadcrumb([("Home", "/"), ("Blog", "/blog/"), (p["h1"][0].upper() + p["h1"][1:], path)])
    return path, page(path=path, title=p["title"], description=p["description"], body=body, jsonld=[art, crumbs], og=p.get("og"), narrow=True)


def blog_index(posts):
    def card(p):
        return f"""<li><a class="card" href="/blog/{p['slug']}/"><div class="body"><span class="kicker">{e(p['kicker'])} · {nice_date(p['date'])}</span>
<span class="name">{e(p['h1'][0].upper() + p['h1'][1:])}</span><span>{e(p['lead'])}</span></div></a></li>"""
    weekly = [p for p in posts if p.get("weekly")]
    cards = (f'<h2 id="dish-of-the-week">Dish of the week</h2><p class="muted">From the Sunday email: one country, one dish, one phrase.</p><ul class="grid">{"".join(card(p) for p in weekly)}</ul>' if weekly else "") + \
            f'<h2 id="round-ups">Round-ups</h2><ul class="grid">{"".join(card(p) for p in posts if not p.get("weekly"))}</ul>'
    body = f"""<p class="crumbs" style="margin-top:28px"><a href="/">Home</a> / Blog</p>
<h1>The {BRAND} blog</h1>
<p class="lead">Round-ups and practical notes for eating vegan abroad, drawn from the country guides. New posts arrive alongside the Sunday email.</p>
{cards}
<h2>Trip-planning guides</h2><ul>{guide_links(GUIDE_LIST)}</ul>
{cta_block("/blog/")}"""
    ld = {"@context": "https://schema.org", "@type": "Blog", "name": f"{BRAND} blog", "url": SITE + "/blog/", "publisher": org(),
          "blogPost": [{"@type": "BlogPosting", "headline": p["h1"][0].upper() + p["h1"][1:], "url": f"{SITE}/blog/{p['slug']}/", "datePublished": p["date"]} for p in posts]}
    return "/blog/", page(path="/blog/", title=f"Blog: Vegan Travel Round-ups and Tips | {BRAND}",
                          description="Round-ups for eating vegan abroad: traditional dishes that are already vegan, hidden animal ingredients by country, and the easiest countries for vegan travel.",
                          body=body, jsonld=[ld, breadcrumb([("Home", "/"), ("Blog", "/blog/")])])


ROBOTS = f"""# {BRAND}: search engines and AI search crawlers are welcome.
User-agent: *
Allow: /
Disallow: /api/
Disallow: /thanks/
Disallow: /field-guide/thanks/
Disallow: /files/
Disallow: /go/
Disallow: /cdn-cgi/

User-agent: OAI-SearchBot
Allow: /
User-agent: ChatGPT-User
Allow: /
User-agent: Claude-SearchBot
Allow: /
User-agent: Claude-User
Allow: /
User-agent: PerplexityBot
Allow: /
User-agent: Perplexity-User
Allow: /

Sitemap: {SITE}/sitemap.xml
"""

HEADERS = """/*
  Strict-Transport-Security: max-age=31536000
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
  Permissions-Policy: camera=(), microphone=(), geolocation=()
  Content-Security-Policy: default-src 'self'; style-src 'unsafe-inline'; img-src 'self' data:; script-src 'self' 'unsafe-inline' https://static.cloudflareinsights.com https://emrldco.com https://*.emrldco.com; connect-src 'self' https://cloudflareinsights.com https://emrldco.com https://*.emrldco.com; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
/img/*
  Cache-Control: public, max-age=31536000, immutable
/brand/*
  Cache-Control: public, max-age=604800
/files/*
  X-Robots-Tag: noindex, nofollow
  Cache-Control: no-cache
"""


def load_guides():
    import importlib.util
    spec = importlib.util.spec_from_file_location("guides", ROOT / "data/guides.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod.GUIDES


def guide_links(guides, exclude=""):
    return "".join(f'<li><a href="/{g["slug"]}/">{e(g["h1"][0].upper() + g["h1"][1:])}</a></li>' for g in guides if g["slug"] != exclude)


def partner_html(g, path):
    links = g.get("partners", [])
    if not links:
        return ""
    items = "".join(f'<li><a href="{go(b, u, path)}" rel="sponsored nofollow"><b>{e(t)}</b><span>{e(d)}</span></a></li>' for b, u, t, d in links)
    return f'<h2>Useful links</h2><ul class="plan">{items}</ul>{AFF_NOTE}'


def guide_page(g, guides, countries):
    words = "<table class=\"phrases\"><thead><tr><th>Country</th><th>The word for vegan</th></tr></thead><tbody>" + "".join(
        f'<tr><td><a href="{country_path(c)}">{e(cap(c["name"]))}</a></td><td>{e(c["word"])}</td></tr>' for c in countries) + "</tbody></table>"
    secs = "".join(f'<h2>{e(h)}</h2>{html.replace("{WORDS}", words)}' for h, html in g["sections"])
    faqs = "".join(f"<h3>{e(q)}</h3><p>{e(a)}</p>" for q, a in g["faqs"])
    path = f"/{g['slug']}/"
    body = f"""<div class="prose" style="padding-top:40px"><p class="crumbs"><a href="/">Home</a> / <a href="/#guides">Plan your trip</a></p>
<h1>{e(g['h1'][0].upper() + g['h1'][1:])}</h1>
<p class="meta">By <a href="/about/">{AUTHOR}</a> · Updated {nice_date(g.get('updated', CONTENT_UPDATED))}</p>
<p class="lead">{e(g['lead'])}</p>
{secs}
{partner_html(g, path)}
<h2 id="quick-answers">Quick answers</h2><div class="faq">{faqs}</div>
{buy_box()}
<h2>More trip planning</h2><ul>{guide_links(guides, g['slug'])}<li><a href="/#countries">Country guides: vegan food in {N_COUNTRIES} countries</a></li></ul></div>
{cta_block(path)}"""
    article = {"@context": "https://schema.org", "@type": "Article", "headline": g["h1"][0].upper() + g["h1"][1:], "description": g["description"],
               "inLanguage": "en", "dateModified": g.get("updated", CONTENT_UPDATED), "mainEntityOfPage": SITE + path,
               "image": f"{SITE}/brand/og.png", "author": person(), "publisher": org()}
    crumbs = breadcrumb([("Home", "/"), ("Plan your trip", "/#guides"), (g["h1"][0].upper() + g["h1"][1:], path)])
    return path, page(path=path, title=g["title"], description=g["description"], body=body, jsonld=[article, crumbs], narrow=True)


def write_feed(countries, posts):
    """RSS 2.0 feed of blog posts and country guides, each with its 1000x1500 pin image, for readers
    and for Pinterest auto-publish (newest posts first; country guides after)."""
    from email.utils import format_datetime
    from datetime import datetime, timezone
    def rfc(iso):
        return format_datetime(datetime.fromisoformat(iso).replace(hour=12, tzinfo=timezone.utc))
    items = []
    for p in posts:
        items.append((f"blog-{p['slug']}", p["h1"][0].upper() + p["h1"][1:], f"/blog/{p['slug']}/", p["description"], p["date"]))
    for c in countries:
        n_ok = sum(1 for d in c["dishes"] + c.get("more_dishes", []) if d["status"] in ("vegan", "usually"))
        items.append((f"country-{c['slug']}", f"Vegan food in {c['name']}: {n_ok} local dishes and how to ask",
                      country_path(c), c["summary"], c.get("updated", CONTENT_UPDATED)))
    out = []
    for pin, title, path, desc, date in items:
        img = ROOT / "static/img/pins" / f"{pin}.jpg"
        if not img.exists():
            continue
        url = f"{SITE}/img/pins/{pin}.jpg"
        out.append(f"""<item><title>{e(title)}</title><link>{SITE}{path}</link><guid isPermaLink="true">{SITE}{path}</guid>
<pubDate>{rfc(date)}</pubDate><description>{e(desc)}</description>
<enclosure url="{url}" length="{img.stat().st_size}" type="image/jpeg"/><media:content url="{url}" medium="image" type="image/jpeg" width="1000" height="1500"/></item>""")
    feed = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/" xmlns:atom="http://www.w3.org/2005/Atom">
<channel><title>{BRAND}</title><link>{SITE}/</link><description>{e(DESCRIPTOR)}</description><language>en</language>
<atom:link href="{SITE}/feed.xml" rel="self" type="application/rss+xml"/>
{chr(10).join(out)}
</channel></rss>
"""
    (OUT / "feed.xml").write_text(feed)


def build():
    countries = sorted(json.loads((ROOT / "data/countries.json").read_text()), key=lambda c: (c.get("rank") or 99, c["name"]))
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(ROOT / "static", OUT)
    global N_COUNTRIES, N_LANGS
    N_COUNTRIES = len(countries)
    N_LANGS = len({c["phrase_lang"].split(" (")[0] for c in countries})
    global ROMAN_LIST
    langs = list(dict.fromkeys(c["phrase_lang"].replace("Mandarin Chinese", "Mandarin") for c in countries if c["phrase_roman"]))
    ROMAN_LIST = ", ".join(langs[:-1]) + " and " + langs[-1] if len(langs) > 1 else "".join(langs)
    guides = load_guides()
    global GUIDE_LIST
    GUIDE_LIST = guides
    pages = [home(countries), about(), phrase_cards(countries), free_guide(), thanks(), unsubscribed(),
             contact(), privacy(), terms(), photo_credits(), field_guide(countries), field_guide_thanks(), faq(countries), legal()] + \
            [country_page(c, countries, i) for i, c in enumerate(countries)] + [guide_page(g, guides, countries) for g in guides]
    posts = sorted(weekly_posts(countries) + blog_posts(countries), key=lambda q: q["date"], reverse=True)
    pages += [blog_index(posts)] + [blog_post(p, posts) for p in posts]
    for path, content in pages:
        target = OUT / "index.html" if path == "/" else OUT / path.strip("/") / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
    indexable = ["/", "/about/", "/phrase-cards/", "/free-guide/", "/field-guide/", "/contact/", "/privacy/", "/terms/"] + \
                [country_path(c) for c in countries if c["verified"]] + [f"/{g['slug']}/" for g in guides] + \
                ["/faq/", "/legal/", "/blog/"] + [f"/blog/{p['slug']}/" for p in posts]
    lastmod = {"/privacy/": LEGAL_UPDATED, "/terms/": LEGAL_UPDATED, "/legal/": LEGAL_UPDATED, "/faq/": BLOG_DATE, "/blog/": max(p["date"] for p in posts)}
    lastmod.update({f"/blog/{p['slug']}/": p["date"] for p in posts})
    lastmod.update({country_path(c): c["updated"] for c in countries if c.get("updated")})
    sm = "\n".join(f"  <url><loc>{SITE}{p}</loc><lastmod>{lastmod.get(p, CONTENT_UPDATED)}</lastmod></url>" for p in indexable)
    (OUT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{sm}\n</urlset>\n')
    write_feed(countries, posts)
    (OUT / "robots.txt").write_text(ROBOTS)
    headers = HEADERS
    if ADS:
        g = "https://pagead2.googlesyndication.com https://*.googlesyndication.com https://*.adtrafficquality.google https://partner.googleadservices.com https://www.googletagservices.com https://fundingchoicesmessages.google.com https://www.google.com https://*.gstatic.com https://*.doubleclick.net"
        headers = (headers.replace("img-src 'self' data:", "img-src 'self' data: https:")
                   .replace("script-src 'self' 'unsafe-inline'", f"script-src 'self' 'unsafe-inline' {g}")
                   .replace("connect-src 'self'", f"connect-src 'self' {g}")
                   .replace("style-src 'unsafe-inline'", "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com")
                   .replace("frame-ancestors 'none'", f"frame-src {g} https://*.google.com; frame-ancestors 'none'"))
        (OUT / "ads.txt").write_text(f"google.com, {ADSENSE_CLIENT.replace('ca-', '')}, DIRECT, f08c47fec0942fa0\n")
    (OUT / "_headers").write_text(headers)
    (OUT / f"{INDEXNOW_KEY}.txt").write_text(INDEXNOW_KEY)
    (OUT / "404.html").write_text(page(path="/404", title="Page not found", description="Page not found.",
                                       body='<div style="padding:80px 0"><h1>Page not found</h1><p><a class="btn" href="/#countries">See all countries</a></p></div>',
                                       indexable=False, narrow=True))
    n_img = sum(1 for _ in (OUT / "img").glob("*-960.webp")) if (OUT / "img").exists() else 0
    print(f"Built {len(pages)} pages; {len(indexable)} indexable; {n_img} photos; {sum(not c['verified'] for c in countries)} draft guides hidden.")


def write_welcome_template():
    """Welcome email 1 as JSON with a __TOKEN__ placeholder, sent instantly by functions/api/subscribe.js."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("emails", Path(__file__).resolve().parent / "scripts" / "emails.py")
    em = importlib.util.module_from_spec(spec); spec.loader.exec_module(em)
    out = Path(__file__).resolve().parent / "functions" / "lib" / "welcome1.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(em.welcome(1, "__TOKEN__"), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    write_welcome_template()
    build()

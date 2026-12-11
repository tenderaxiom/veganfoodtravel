#!/usr/bin/env python3
"""Build the paid offline ebook, "The Vegan Food Travel Field Guide", from the site's data.

Output: static/files/<EBOOK_TOKEN>/vegan-food-travel-field-guide.pdf (the token path is only
shown to buyers on /field-guide/thanks/). Run locally with Google Chrome installed:
    python make_ebook.py
Rebuild and push whenever countries or guides change, so buyers always get the current edition.
"""
import html
import importlib.util
import json
import re
import subprocess
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SITE = "https://veganfoodtravel.com"
EBOOK_TOKEN = "f7c2a9e41b6d4e08a3c5"
OUT = ROOT / "static/files" / EBOOK_TOKEN / "vegan-food-travel-field-guide.pdf"
e = html.escape
LANG = {"French": "fr", "Spanish": "es", "Spanish (Mexico)": "es-MX", "Italian": "it", "Turkish": "tr",
        "German": "de", "Japanese": "ja", "Greek": "el", "English": "en", "Thai": "th",
        "Sinhala": "si", "Hindi": "hi", "Portuguese": "pt-PT", "Vietnamese": "vi", "Indonesian": "id",
        "Mandarin Chinese": "zh-CN", "Cantonese": "zh-HK", "Malay": "ms", "Arabic": "ar", "German (Austria)": "de-AT", "Dutch": "nl"}
STATUS = {"vegan": ("Vegan by tradition", "#2F6B45"), "usually": ("Usually vegan: check", "#5c8f3a"),
          "ask": ("Ask for it vegan", "#b57a14"), "no": ("Not vegan as standard", "#9b3b2e")}


def cap(s):
    return s[0].upper() + s[1:]


def abs_links(h):
    return re.sub(r'href="/', f'href="{SITE}/', h)


def main():
    cs = sorted(json.loads((ROOT / "data/countries.json").read_text()), key=lambda c: (c.get("rank") or 99, c["name"]))
    spec = importlib.util.spec_from_file_location("guides", ROOT / "data/guides.py")
    g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
    guides = g.GUIDES
    credits = json.loads((ROOT / "data/photo_credits.json").read_text())
    logo = (ROOT / "static/brand/logo-light.svg").read_text()
    from PIL import Image
    cover_img = Path(tempfile.gettempdir()) / "vft-ebook-cover.jpg"
    im = Image.open(ROOT / "static/img/home-hero-1600.webp").convert("RGB"); im.thumbnail((1400, 1400)); im.save(cover_img, quality=78, optimize=True)
    cover_credit = credits.get("home/hero", {}).get("author", "")
    n_langs = len({c["phrase_lang"].split(" (")[0] for c in cs})
    edition = date.today().strftime("%B %Y")

    words = "<table><tr><th>Country</th><th>The word for vegan</th></tr>" + "".join(
        f"<tr><td>{e(cap(c['name']))}</td><td>{e(c['word'])}</td></tr>" for c in cs) + "</table>"

    toc = "".join(f"<li>{e(cap(c['name']))}</li>" for c in cs)
    parts = [f"""<section class="cover"><img class="bg" src="file://{cover_img}" alt=""><div class="shade"></div>
<div class="in"><div class="logo">{logo}</div>
<div class="mid"><p class="kick2">The offline field guide</p><h1>Eat like a local.<br>Stay vegan.</h1>
<p class="sub">The traditional food of {len(cs)} countries: what is vegan, what to ask for, and exactly how to ask.</p>
<p class="pills"><span>{len(cs)} countries</span><span>{n_langs} languages</span><span>Phrase cards</span><span>Works offline</span></p></div>
<p class="by">Richard Prouse · {edition} edition</p></div>
<p class="credit">Cover photo: {e(cover_credit)}, CC0</p></section>""",
             f"""<section class="chap"><h1>How to use this guide</h1>
<p>I've travelled for over 30 years and been vegan since 2015. This guide is everything on veganfoodtravel.com, in one file you can read with no signal.</p>
<p>Each country chapter lists the traditional dishes that are vegan or can be, what to watch for, and the sentence to show your server. Every dish has a label:</p>
<ul class="key">{''.join(f'<li><span class="badge" style="background:{col}">{e(lab)}</span></li>' for lab, col in STATUS.values())}</ul>
<p>Recipes vary from kitchen to kitchen. Treat every label as a guide and confirm ingredients where you eat, especially if you have an allergy.</p>
<h2>Contents</h2><ol class="toc"><li>Plan your trip: {len(guides)} guides</li>{toc}</ol>
<p class="small">Saved to your phone? In most PDF readers you can search for a country or a dish.</p></section>"""]

    for gd in guides:
        secs = "".join(f"<h2>{e(h)}</h2>{abs_links(x.replace('{WORDS}', words))}" for h, x in gd["sections"])
        faqs = "".join(f"<h3>{e(q)}</h3><p>{e(a)}</p>" for q, a in gd["faqs"])
        parts.append(f"""<section class="chap"><p class="kick">Plan your trip</p><h1>{e(cap(gd['h1']))}</h1>
<p class="lead">{e(gd['lead'])}</p>{secs}<h2>Quick answers</h2>{faqs}</section>""")

    for c in cs:
        name = cap(c["name"])
        hero = ROOT / f"static/img/{c['slug']}-hero-960.webp"
        img = ""
        if hero.exists():
            from PIL import Image
            small = Path(tempfile.gettempdir()) / f"vft-ebook-{c['slug']}.jpg"
            im = Image.open(hero).convert("RGB"); im.thumbnail((640, 640)); im.save(small, quality=68, optimize=True)
            img = f'<img class="hero" src="file://{small}" alt="">'
        roman = f'<p class="roman">{e(c["phrase_roman"])}</p>' if c["phrase_roman"] else ""
        dishes = "".join(
            f"""<li><span class="badge" style="background:{STATUS[d['status']][1]}">{e(d.get('label') or STATUS[d['status']][0])}</span>
<b>{e(d['name'])}</b> <i>{e(d['local'])}</i><br>{e(d['note'])}</li>""" for d in c["dishes"])
        groups = []
        for d in c.get("more_dishes", []):
            if d["group"] not in groups:
                groups.append(d["group"])
        more = "".join(f"<h3>{e(gr)}</h3><ul class='dishes'>" + "".join(
            f"""<li><span class="badge" style="background:{STATUS[d['status']][1]}">{e(d.get('label') or STATUS[d['status']][0])}</span>
<b>{e(d['name'])}</b> <i>{e(d['local'])}</i><br>{e(d['note'])}</li>""" for d in c["more_dishes"] if d["group"] == gr) + "</ul>" for gr in groups)
        regions = "".join(f"<p><b>{e(r['region'])}.</b> {e(r['text'])}</p>" for r in c.get("regions", []))
        lang = LANG[c["phrase_lang"]]
        phr = "".join(f"<tr><td>{e(x['en'])}</td><td lang='{lang}'>{e(x['local'])}" + (f"<br><span class='roman'>{e(x['roman'])}</span>" if x.get('roman') else "") + "</td></tr>"
                      for x in c.get("phrases", []) if x.get("local"))
        qs = "".join(f"<li>{e(x['en'])}</li>" for x in c.get("phrases", []) if not x.get("local"))
        cr = credits.get(f"{c['slug']}/hero")
        credit = f"<p class='small'>Cover photo: {e(cr['author'])}, {e(cr['license'])}, via Wikimedia Commons, resized.</p>" if cr else ""
        parts.append(f"""<section class="chap"><p class="kick">Vegan food in</p><h1>{e(name)}</h1>{img}
<p class="lead">{e(c['summary'])}</p>
<table class="glance"><tr><td><b>How easy</b><br>{e(c['ease'])}</td><td><b>Word for vegan</b><br>{e(c['word'])}</td><td><b>Try first</b><br>{e(c['first_dish'])}</td></tr></table>
<div class="card"><div class="tag">Show this to your server · {e(c['phrase_lang'])}</div><p class="phrase" lang="{lang}">{e(c['phrase'])}</p>{roman}</div>
<h2>Watch for</h2><ul>{''.join(f'<li>{e(w)}</li>' for w in c['watch'])}</ul>
<h2>Dishes to look for</h2><ul class="dishes">{dishes}</ul>{more}
<h2>Region by region</h2>{regions}
<h2>Eating out</h2><ul>{''.join(f'<li>{e(t)}</li>' for t in c.get('eating_out', []))}</ul>
<h2>Shopping</h2><ul>{''.join(f'<li>{e(t)}</li>' for t in c.get('shopping', []))}</ul>
{f'<h2>Useful phrases</h2><table>{phr}</table>' if phr else ''}{f'<h2>Questions worth asking</h2><ul>{qs}</ul>' if qs else ''}
<h2>Quick answers</h2>{''.join(f"<p><b>{e(q['q'])}</b> {e(q['a'])}</p>" for q in c.get('faqs', []))}
{credit}</section>""")

    parts.append(f"""<section class="chap"><h1>Thank you</h1>
<p>Thank you for buying this guide. It keeps veganfoodtravel.com free and independent.</p>
<p>If something has changed, or a dish wasn't what this guide said, tell me at hello@veganfoodtravel.com and I'll fix it. Buyers can download the latest edition again from the same link at any time.</p>
<p class="small">© {date.today().year} Richard Prouse, Vegan Food Travel, 21 Queen Street, Auckland CBD, Auckland 1010, New Zealand. For your personal use; please don't share or resell the file. Photographs are by their credited authors under Creative Commons licences. General information only: recipes vary, so always confirm ingredients locally.</p></section>""")

    doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>The Vegan Food Travel Field Guide</title><style>
@page{{size:A5;margin:14mm 13mm 16mm}}
body{{margin:0;font-family:Inter,"Noto Sans",system-ui,sans-serif;color:#1d2a22;font-size:9.6pt;line-height:1.45}}
h1{{font-family:Georgia,serif;font-size:22pt;margin:0 0 8px;color:#1d2a22}}h2{{font-family:Georgia,serif;font-size:13pt;color:#2F6B45;margin:16px 0 6px}}
h3{{font-size:10.5pt;margin:12px 0 4px}}a{{color:#2F6B45}}ul{{padding-left:16px}}li{{margin:3px 0}}
.chap{{page-break-before:always}}.kick{{text-transform:uppercase;letter-spacing:.12em;font-size:7.5pt;color:#2F6B45;margin:0 0 2px;font-weight:700}}
.lead{{font-size:10.5pt}}.small{{font-size:7.8pt;color:#555}}
@page cover{{margin:0}}
.cover{{page:cover;position:relative;width:100%;height:209mm;overflow:hidden;color:#fff;background:#1d2a22}}
.cover img.bg{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}}
.cover .shade{{position:absolute;inset:0;background:linear-gradient(180deg,rgba(18,32,24,.72) 0%,rgba(18,32,24,.35) 38%,rgba(18,32,24,.82) 72%,rgba(18,32,24,.95) 100%)}}
.cover .in{{position:absolute;inset:0;padding:16mm 14mm 14mm;display:flex;flex-direction:column;justify-content:space-between}}
.cover .logo svg{{width:62mm;height:auto}}.cover .kick2{{text-transform:uppercase;letter-spacing:.16em;font-size:8pt;color:#bfe3c9;font-weight:700;margin:0 0 4mm}}
.cover h1{{color:#fff;font-size:30pt;line-height:1.08;margin:0 0 5mm}}.cover .sub{{font-size:12pt;line-height:1.4;margin:0 0 6mm;max-width:112mm}}
.cover .pills span{{display:inline-block;border:1px solid rgba(255,255,255,.55);border-radius:20px;padding:1.2mm 3.4mm;margin:0 2mm 2mm 0;font-size:8.5pt;font-weight:600}}
.cover .by{{color:#e8f0ea;font-size:9pt;margin:0;border-top:1px solid rgba(255,255,255,.3);padding-top:4mm}}
.cover .credit{{position:absolute;right:4mm;bottom:2mm;margin:0;font-size:5.5pt;color:rgba(255,255,255,.6)}}
img.hero{{width:100%;height:46mm;object-fit:cover;border-radius:8px;margin:6px 0 8px}}
.badge{{display:inline-block;color:#fff;font-size:7pt;font-weight:700;padding:1px 6px;border-radius:9px;margin-right:5px;vertical-align:1px}}
ul.dishes{{list-style:none;padding:0}}ul.dishes li{{margin:0 0 7px;break-inside:avoid}}ul.key{{list-style:none;padding:0}}
.card{{background:#2F6B45;color:#fff;border-radius:10px;padding:10px 12px;margin:10px 0;break-inside:avoid}}.tag{{font-size:7pt;text-transform:uppercase;letter-spacing:.1em;opacity:.85}}
.phrase{{font-size:12.5pt;margin:4px 0}}.card .roman{{color:#e8f0ea;margin:0}}.roman{{font-size:8.5pt;color:#555}}
table{{width:100%;border-collapse:collapse;margin:6px 0;break-inside:avoid}}td,th{{border-top:1px solid #ddd;padding:4px 6px;text-align:left;vertical-align:top;font-size:8.8pt}}
table.glance td{{border:0;background:#F1EFE6;width:33%}}blockquote{{margin:8px 0;padding:6px 10px;border-left:3px solid #E9A23B;font-style:italic}}
ol.toc{{columns:2}}
[lang="ar"]{{direction:rtl;text-align:right;font-family:"Noto Naskh Arabic",serif}}[lang="zh-CN"]{{font-family:"Noto Sans CJK SC",sans-serif}}[lang="zh-HK"]{{font-family:"Noto Sans CJK HK",sans-serif}}
</style></head><body>{''.join(parts)}</body></html>"""
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as f:
        f.write(doc)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    chrome = next(b for b in ("google-chrome", "chromium", "chromium-browser") if subprocess.run(["which", b], capture_output=True).returncode == 0)
    subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer", "--allow-file-access-from-files",
                    f"--print-to-pdf={OUT}", f"file://{f.name}"], check=True, capture_output=True)
    print("wrote", OUT, OUT.stat().st_size, "bytes")
    pages = len(re.findall(rb"/Type\s*/Page[^s]", OUT.read_bytes()))
    (ROOT / "data/ebook_meta.json").write_text(json.dumps({"pages": pages}) + "\n")
    print("pages", pages)


if __name__ == "__main__":
    main()

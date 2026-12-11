#!/usr/bin/env python3
"""Make a 1000x1500 Pinterest image for every country guide and blog post that has none yet.

Output: static/img/pins/<name>.jpg (country guides: country-<slug>.jpg, posts: blog-<slug>.jpg).
The site's RSS feed (/feed.xml) lists each page with its pin image, so a Pinterest business
account can auto-publish them. Uses the page's free-licensed photo and credits it on the image.
Run by the weekly GitHub Action; safe to re-run (skips existing pins unless --force).
"""
import importlib.util
import json
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "static/img/pins"
FONTS = Path(__file__).resolve().parent / "fonts"
W, H, PHOTO_H = 1000, 1500, 860
GREEN, DARK, CREAM, AMBER = (47, 107, 69), (29, 42, 34), (251, 250, 246), (233, 162, 59)


def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


def load_build():
    spec = importlib.util.spec_from_file_location("build", ROOT / "build.py")
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    return b


def cover(img, w, h):
    r = max(w / img.width, h / img.height)
    img = img.resize((round(img.width * r), round(img.height * r)), Image.LANCZOS)
    x, y = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((x, y, x + w, y + h))


def wrap(draw, text, fnt, width):
    words, lines, cur = text.split(), [], ""
    for wd in words:
        test = (cur + " " + wd).strip()
        if draw.textlength(test, font=fnt) <= width:
            cur = test
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


def make(name, photo_key, kicker, title, sub, credits, force=False):
    out = OUT / f"{name}.jpg"
    if out.exists() and not force:
        return False
    c = credits.get(photo_key)
    src = ROOT / "static/img" / f"{c['slug']}-1600.webp" if c else None
    canvas = Image.new("RGB", (W, H), DARK)
    if src and src.exists():
        canvas.paste(cover(Image.open(src).convert("RGB"), W, PHOTO_H), (0, 0))
    d = ImageDraw.Draw(canvas)
    # bottom panel
    d.rectangle((0, PHOTO_H, W, H), fill=GREEN)
    # credit on the photo
    if c:
        cred = f"Photo: {c['author']}, {c['license']}"
        cf = font("DejaVuSans.ttf", 18)
        tw = d.textlength(cred, font=cf)
        d.rounded_rectangle((W - tw - 34, PHOTO_H - 44, W - 14, PHOTO_H - 14), 8, fill=(0, 0, 0))
        d.text((W - tw - 24, PHOTO_H - 40), cred, font=cf, fill=(230, 230, 230))
    # kicker pill on the photo
    kf = font("DejaVuSans-Bold.ttf", 30)
    kt = kicker.upper()
    kw = d.textlength(kt, font=kf)
    d.rounded_rectangle((50, 50, 50 + kw + 44, 106), 28, fill=AMBER)
    d.text((72, 59), kt, font=kf, fill=DARK)
    # title
    y = PHOTO_H + 50
    for size in (66, 58, 50, 44):
        tf = font("DejaVuSerif-Bold.ttf", size)
        lines = wrap(d, title, tf, W - 110)
        if len(lines) <= 4:
            break
    for ln in lines:
        d.text((55, y), ln, font=tf, fill=CREAM)
        y += int(size * 1.18)
    sf = font("DejaVuSans.ttf", 32)
    y += 14
    for ln in wrap(d, sub, sf, W - 110)[:3]:
        d.text((55, y), ln, font=sf, fill=(214, 232, 219))
        y += 44
    bf = font("DejaVuSans-Bold.ttf", 34)
    d.text((55, H - 80), "veganfoodtravel.com", font=bf, fill=AMBER)
    OUT.mkdir(parents=True, exist_ok=True)
    canvas.save(out, quality=84)
    return True


def main():
    force = "--force" in sys.argv
    b = load_build()
    countries = sorted(json.loads((ROOT / "data/countries.json").read_text()), key=lambda c: (c.get("rank") or 99, c["name"]))
    b.N_COUNTRIES = len(countries)
    credits = json.loads((ROOT / "data/photo_credits.json").read_text())
    made = 0
    for c in countries:
        n_ok = sum(1 for d in c["dishes"] + c.get("more_dishes", []) if d["status"] in ("vegan", "usually"))
        made += make(f"country-{c['slug']}", f"{c['slug']}/hero", "Vegan food guide",
                     f"Vegan food in {c['name']}", f"{n_ok} local dishes that are vegan or usually vegan, and how to ask for them.",
                     credits, force)
    for p in b.weekly_posts(countries) + b.blog_posts(countries):
        key = f"{p['country']}/hero" if p.get("weekly") else "home/hero"
        title = p["h1"][0].upper() + p["h1"][1:]
        if p.get("weekly"):
            c = next(x for x in countries if x["slug"] == p["country"])
            key = f"{c['slug']}/{p['dish']}" if f"{c['slug']}/{p['dish']}" in credits else f"{c['slug']}/hero"
            title = f"{p['dish']} in {c['name']}: vegan food to try"
        made += make(f"blog-{p['slug']}", key, p["kicker"], title, p["lead"].split(". ")[0] + ".", credits, force)
    print(f"made {made} pins")


if __name__ == "__main__":
    main()

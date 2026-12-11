"""Daily shareable card (1080x1350 PNG, fits WhatsApp Status, Instagram and Telegram):
India's most polluted and cleanest cities right now. Needs Pillow; build.py skips it if missing."""
import os

from aqi import band

FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")


def _hex(c):
    c = c.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def make_card(cities, stamp, site_url, path):
    from PIL import Image, ImageDraw, ImageFont
    F = lambda name, size: ImageFont.truetype(os.path.join(FONTS, name), size)
    W, H = 1080, 1350
    worst = cities[:5]
    best = sorted(cities, key=lambda c: c["aqi"])[:5]
    avg = int(round(sum(c["aqi"] for c in cities) / len(cities)))
    b = band(avg)
    img = Image.new("RGB", (W, H), _hex("#f6f1e7"))
    d = ImageDraw.Draw(img)
    # haze sky header whose colour follows India's average AQI
    top, bot = _hex(b["color"]), _hex("#f6f1e7")
    for y in range(330):
        t = y / 330
        d.line([(0, y), (W, y)], fill=tuple(int(top[i] * (1 - t) + bot[i] * t) for i in range(3)))
    ink = _hex("#24314a")
    d.text((60, 52), "INDIA AIR TODAY", font=F("DejaVuSans-Bold.ttf", 34), fill=ink)
    d.text((60, 100), stamp.strftime("%-d %B %Y · %-I:%M %p IST"), font=F("DejaVuSans.ttf", 30),
           fill=ink)
    d.text((60, 160), f"{len(cities)} cities · average AQI {avg}", font=F("DejaVuSerif-Bold.ttf", 54), fill=ink)
    pw = d.textlength(b["name"], font=F("DejaVuSans-Bold.ttf", 34))
    d.rounded_rectangle((60, 244, 120 + pw, 300), radius=28, fill=_hex(b["color"]))
    d.text((90, 252), b["name"], font=F("DejaVuSans-Bold.ttf", 34), fill=_hex(b["ink"]))

    def column(x, title, rows):
        d.text((x, 360), title, font=F("DejaVuSans-Bold.ttf", 38), fill=ink)
        for n, c in enumerate(rows):
            y = 430 + n * 150
            cb = band(c["aqi"])
            d.rounded_rectangle((x, y, x + 450, y + 128), radius=22, fill=_hex("#fffdf8"), outline=_hex("#e5dccb"), width=2)
            d.rounded_rectangle((x + 18, y + 22, x + 150, y + 106), radius=18, fill=_hex(cb["color"]))
            num = str(c["aqi"])
            fnt = F("DejaVuSans-Bold.ttf", 46)
            tw = d.textlength(num, font=fnt)
            d.text((x + 84 - tw / 2, y + 36), num, font=fnt, fill=_hex(cb["ink"]))
            name, nf = c["name"], F("DejaVuSans-Bold.ttf", 36)
            while d.textlength(name, font=nf) > 265 and len(name) > 4:
                name = name[:-2].rstrip() + "…"
            d.text((x + 170, y + 26), name, font=nf, fill=ink)
            st = c["state"] if len(c["state"]) <= 20 else c["state"][:19] + "…"
            d.text((x + 170, y + 74), st, font=F("DejaVuSans.ttf", 26), fill=_hex("#5d6678"))

    column(60, "Most polluted", worst)
    column(570, "Cleanest air", best)
    d.rectangle((0, H - 150, W, H), fill=ink)
    d.text((60, H - 128), "Check your city live, free:", font=F("DejaVuSans.ttf", 32), fill=_hex("#f6f1e7"))
    d.text((60, H - 82), site_url.replace("https://", ""), font=F("DejaVuSans-Bold.ttf", 42), fill=_hex("#ffd75e"))
    img.save(path, optimize=True)

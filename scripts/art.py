"""Inline SVG art: the city scene whose sky and haze follow the AQI, the Saans
mascot whose face changes with each level, the gauge, and small charts."""
import math

SKIES = [  # top, bottom, sun, haze colour, haze opacity
    ("#7cc4f0", "#d9f0fb", "#ffd75e", "#ffffff", 0.0),
    ("#92c9e8", "#e4eef0", "#ffd36a", "#e9e4d4", 0.18),
    ("#b4c6cf", "#efe6cf", "#ffc970", "#ddd2b4", 0.38),
    ("#c2b9a6", "#e8d4b0", "#f4b06a", "#cdb995", 0.55),
    ("#a89a88", "#d3b893", "#e39a63", "#b8a07c", 0.70),
    ("#7f6f68", "#b49579", "#c9785a", "#9b8168", 0.82),
]

def _skyline():
    """Indian skyline from simple shapes: towers, a domed monument with minarets,
    a memorial arch, a temple spire, a water tank and palms."""
    p = []
    R = lambda x, y, w, h: p.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}"/>')
    for x, y, w in ((0, 112, 20), (18, 92, 16), (36, 120, 14), (300, 104, 20), (322, 86, 18), (342, 118, 18)):
        R(x, y, w, 170 - y)
    # domed monument with two minarets
    R(62, 128, 64, 42)
    p.append('<path d="M70 128q0-30 24-34q24 4 24 34Z"/><rect x="93" y="84" width="2" height="10"/>')
    for mx in (54, 128):
        R(mx, 96, 6, 74)
        p.append(f'<path d="M{mx - 1} 96h8l-4-8Z"/>')
    # memorial arch
    p.append('<path d="M146 170V112h52v58h-14v-30q0-12-12-12t-12 12v30Z"/><rect x="142" y="106" width="60" height="8"/>'
             '<rect x="160" y="98" width="24" height="9"/>')
    # temple spire (shikhara)
    p.append('<path d="M212 170v-36l6-6q4-26 12-44q8 18 12 44l6 6v36Z"/><rect x="229" y="78" width="2" height="8"/>'
             '<path d="M230 76l6 3-6 3Z"/>')
    # water tank and palms
    p.append('<path d="M262 170l4-44h4l4 44M258 112h20v14h-20Z"/>')
    return "".join(p)


SKYLINE = _skyline()


def scene(level, label="", width=360, uid="s"):
    top, bot, sun, haze, op = SKIES[min(level, 5)]
    birds = ""
    if level <= 1:
        birds = ('<path d="M150 50q6-6 12 0q6-6 12 0M184 38q5-5 10 0q5-5 10 0" fill="none" '
                 'stroke="#2c4a63" stroke-width="2" stroke-linecap="round"/>')
    smog = ""
    if level >= 2:
        for i in range(level):
            y = 100 + i * 14
            smog += (f'<path d="M-20 {y}q60-18 120 0t120 0t120 0t120 0V{y+40}H-20Z" '
                     f'fill="{haze}" opacity="{0.18 + 0.06 * i:.2f}"/>')
    sun_op = 1 - 0.13 * level
    return (
        f'<svg class="scene" viewBox="0 0 {width} 190" role="img" aria-label="{label}" preserveAspectRatio="xMidYMax slice">'
        f'<defs><linearGradient id="{uid}k" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{top}"/>'
        f'<stop offset="1" stop-color="{bot}"/></linearGradient>'
        f'<radialGradient id="{uid}g"><stop offset="0" stop-color="{sun}" stop-opacity=".9"/>'
        f'<stop offset="1" stop-color="{sun}" stop-opacity="0"/></radialGradient></defs>'
        f'<rect width="{width}" height="190" fill="url(#{uid}k)"/>'
        f'<circle cx="{width - 70}" cy="56" r="46" fill="url(#{uid}g)" opacity="{sun_op:.2f}"/>'
        f'<circle cx="{width - 70}" cy="56" r="20" fill="{sun}" opacity="{sun_op:.2f}"/>'
        f'{birds}'
        f'<g fill="#33405c" opacity=".9" transform="scale({width / 360} 1)">{SKYLINE}</g>'
        f'<rect y="170" width="{width}" height="20" fill="#28324a"/>'
        f'{smog}'
        f'<rect width="{width}" height="190" fill="{haze}" opacity="{op * 0.55:.2f}"/>'
        '</svg>'
    )


def mascot(level, size=96):
    """Saans, a little cloud of breath. Happier the cleaner the air."""
    body = ["#e9f7ff", "#eef6e6", "#fbf2d4", "#f8e1cc", "#efcfc7", "#e3c3cc"][min(level, 5)]
    eyes = {
        0: '<path d="M36 46q5-6 10 0M58 46q5-6 10 0" stroke="#24314a" stroke-width="3" fill="none" stroke-linecap="round"/>',
        1: '<circle cx="41" cy="46" r="3.6" fill="#24314a"/><circle cx="63" cy="46" r="3.6" fill="#24314a"/>',
        2: '<circle cx="41" cy="47" r="3.4" fill="#24314a"/><circle cx="63" cy="47" r="3.4" fill="#24314a"/>',
        3: '<path d="M36 44l9 3M68 44l-9 3" stroke="#24314a" stroke-width="3" stroke-linecap="round"/>'
           '<circle cx="41" cy="50" r="3" fill="#24314a"/><circle cx="63" cy="50" r="3" fill="#24314a"/>',
        4: '<path d="M36 46h10M58 46h10" stroke="#24314a" stroke-width="3" stroke-linecap="round"/>',
        5: '<path d="M37 42l8 8M45 42l-8 8M59 42l8 8M67 42l-8 8" stroke="#24314a" stroke-width="3" stroke-linecap="round"/>',
    }[min(level, 5)]
    mouth = {
        0: '<path d="M42 58q10 12 20 0" fill="#e2556a" stroke="#24314a" stroke-width="2.5" stroke-linejoin="round"/>',
        1: '<path d="M43 59q9 7 18 0" fill="none" stroke="#24314a" stroke-width="3" stroke-linecap="round"/>',
        2: '<path d="M44 61h16" stroke="#24314a" stroke-width="3" stroke-linecap="round"/>',
    }.get(level, "")
    mask = ""
    if level >= 3:
        mask = ('<path d="M30 54q22-6 44 0v10q-22 14-44 0Z" fill="#fff" stroke="#9aa6b8" stroke-width="2"/>'
                '<path d="M34 59q18-4 36 0M36 64q16 6 32 0" stroke="#c9d1dc" stroke-width="1.5" fill="none"/>'
                '<path d="M30 56l-10-8M74 56l10-8" stroke="#9aa6b8" stroke-width="2"/>')
    cheeks = '<circle cx="32" cy="56" r="4" fill="#f4a3a8" opacity=".7"/><circle cx="72" cy="56" r="4" fill="#f4a3a8" opacity=".7"/>' if level <= 1 else ""
    sweat = '<path d="M80 30q4 7 0 10q-4-3 0-10Z" fill="#8ec5e8"/>' if level >= 4 else ""
    return (
        f'<svg class="mascot" width="{size}" height="{size}" viewBox="0 0 104 96" aria-hidden="true">'
        f'<path d="M22 76q-16 0-16-15t15-16q-2-20 18-24q8-14 24-10q16 2 20 18q16 2 16 18t-16 17q-6 12-22 10q-8 8-22 4q-12 2-17-2Z" '
        f'fill="{body}" stroke="#24314a" stroke-width="3" stroke-linejoin="round"/>'
        f'{cheeks}{eyes}{mouth}{mask}{sweat}</svg>'
    )


def gauge(aqi, bands):
    cx, cy, r = 110, 104, 84
    segs = []
    lo = 0
    for b in bands:
        hi = min(b[0], 500)
        a0, a1 = math.pi * (1 - lo / 500), math.pi * (1 - hi / 500)
        x0, y0 = cx + r * math.cos(a0), cy - r * math.sin(a0)
        x1, y1 = cx + r * math.cos(a1), cy - r * math.sin(a1)
        segs.append(f'<path d="M{x0:.1f} {y0:.1f}A{r} {r} 0 0 1 {x1:.1f} {y1:.1f}" stroke="{b[3]}" stroke-width="16" fill="none"/>')
        lo = hi
    a = math.pi * (1 - min(aqi, 500) / 500)
    nx, ny = cx + (r - 22) * math.cos(a), cy - (r - 22) * math.sin(a)
    return (
        '<svg class="gauge" viewBox="0 0 220 118" aria-hidden="true">' + "".join(segs) +
        f'<line x1="{cx}" y1="{cy}" x2="{nx:.1f}" y2="{ny:.1f}" stroke="#24314a" stroke-width="5" stroke-linecap="round"/>'
        f'<circle cx="{cx}" cy="{cy}" r="8" fill="#24314a"/>'
        '<text x="20" y="116" font-size="10" fill="#6b7280">0</text><text x="190" y="116" font-size="10" fill="#6b7280">500</text>'
        '</svg>'
    )


def spark(points, color_for):
    """Line chart of recent AQI readings: points = [(label, aqi), ...]."""
    if len(points) < 3:
        return ""
    w, h, pad = 320, 90, 6
    top = max(100, max(p[1] for p in points) * 1.1)
    n = len(points)
    xy = [(pad + i * (w - 2 * pad) / (n - 1), h - pad - p[1] / top * (h - 2 * pad)) for i, p in enumerate(points)]
    line = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in xy)
    dots = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.6" fill="{color_for(p[1])}"><title>{p[0]}: {p[1]}</title></circle>'
                   for (x, y), p in zip(xy, points))
    area = line + f" L{xy[-1][0]:.1f} {h - pad} L{xy[0][0]:.1f} {h - pad}Z"
    return (f'<svg class="spark" viewBox="0 0 {w} {h}" role="img" aria-label="AQI over recent days">'
            f'<path d="{area}" fill="#24314a" opacity=".07"/><path d="{line}" fill="none" stroke="#24314a" stroke-width="2"/>'
            f'{dots}</svg>')


CIG = ('<svg class="cig" viewBox="0 0 40 8" aria-hidden="true"><rect width="28" height="8" rx="1" fill="#f3efe6" stroke="#b8ad98"/>'
       '<rect x="28" width="12" height="8" rx="1" fill="#d9894a"/></svg>')

LOGO = ('<svg width="30" height="30" viewBox="0 0 104 96" aria-hidden="true"><path d="M22 76q-16 0-16-15t15-16q-2-20 18-24q8-14 24-10q16 2 20 18q16 2 16 18t-16 17q-6 12-22 10q-8 8-22 4q-12 2-17-2Z" '
        'fill="#e9f7ff" stroke="#24314a" stroke-width="6"/><circle cx="41" cy="47" r="5" fill="#24314a"/><circle cx="63" cy="47" r="5" fill="#24314a"/>'
        '<path d="M43 60q9 7 18 0" fill="none" stroke="#24314a" stroke-width="5" stroke-linecap="round"/></svg>')

ICONS = {  # simple line icons for the activity guide
    "walk": '<circle cx="12" cy="4" r="2"/><path d="M12 7l-2 6 3 3v5M10 13l-3 2M13 9l3 3"/>',
    "kids": '<circle cx="8" cy="5" r="2"/><circle cx="16" cy="7" r="1.6"/><path d="M8 8v7M5 11h6M8 15l-2 5M8 15l2 5M16 9v5l-1.5 5M16 14l1.5 5"/>',
    "window": '<rect x="4" y="3" width="16" height="18" rx="1"/><path d="M12 3v18M4 12h16"/>',
    "mask": '<path d="M5 9q7-3 14 0v5q-7 6-14 0Z"/><path d="M5 10l-3-2M19 10l3-2"/>',
}


def icon(name):
    return (f'<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONS[name]}</svg>')

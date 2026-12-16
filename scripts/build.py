"""Build the static site from CPCB readings.

Usage: python scripts/build.py data/raw.json site [history.json] [pages-manifest.json]

history.json keeps the last 8 days of city AQI between runs (the workflow caches
it) so city pages can show a trend. pages-manifest.json lists every page with a
fingerprint that changes when its AQI level or day changes, for IndexNow.
"""
import hashlib, json, os, shutil, sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import art  # noqa: E402
from aqi import BANDS, POLLUTANTS, band, build_model, index_to_pm25  # noqa: E402
from common import (INDEXNOW_KEY, ROOT, SITE_NAME, SITE_URL, UPI_ID, REFERRAL_TEXT, VERIFY,  # noqa: E402
                    esc, offer_for, upi_link)

SOURCE_NOTE = [""]

# Sister sites (all free, same owner): shown in the footer so visitors find the others.
NETWORK = [
    ("🏦", "IFSC code finder", "https://destro0007.github.io/ifsc-code-finder/"),
    ("📸", "Exam photo & signature resizer", "https://exam-photo-resizer.pages.dev/"),
    ("📈", "Mutual fund NAV today", "https://mf-nav-today.pages.dev/"),
    ("🧾", "UPI QR poster maker", "https://upi-qr-maker.pages.dev/"),
    ("📰", "Daily current affairs PDF", "https://daily-current-affairs-pdf.pages.dev/"),
    ("🌫️", "India AQI today", "https://india-aqi-today.pages.dev/"),
]
NETWORK_HTML = " · ".join(f'<a href="{u}" rel="noopener">{e} {n.replace("&", "&amp;")}</a>' for e, n, u in NETWORK
                          if "india-aqi-today" not in u)
IST = timezone(timedelta(hours=5, minutes=30))
RESERVED = {"about", "assets", "og", "sitemap", "robots", "404", "state"}

CSS = """
:root{--ink:#24314a;--muted:#5d6678;--paper:#f6f1e7;--card:#fffdf8;--line:#e5dccb;--accent:#c4572e}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,"Noto Sans",sans-serif}
a{color:inherit}h1,h2,h3,.serif{font-family:Georgia,"Noto Serif","Times New Roman",serif;font-weight:700;letter-spacing:-.01em}
.wrap{max-width:760px;margin:0 auto;padding:0 14px}
header.top{display:flex;align-items:center;gap:8px;padding:10px 0}
header.top a{text-decoration:none;display:flex;align-items:center;gap:8px;font-weight:700}
header.top .brand{font-family:Georgia,serif;font-size:1.2rem}header.top small{color:var(--muted);font-weight:400}
.hero{position:relative;border-radius:18px;overflow:hidden;border:1px solid var(--line);background:var(--card)}
.scene{display:block;width:100%;height:190px}
.hero .over{position:absolute;left:14px;top:12px;right:14px;display:flex;justify-content:space-between;align-items:flex-start}
.crumbs{font-size:.85rem;color:var(--ink);background:#fffdf8cc;border-radius:999px;padding:2px 10px}
.crumbs a{text-decoration:none}
.reading{display:grid;grid-template-columns:auto 1fr;gap:6px 14px;align-items:center;padding:14px}
.reading h1{grid-column:1/-1;margin:0;font-size:1.45rem;line-height:1.2}
.big{font:800 4rem/1 Georgia,serif;letter-spacing:-.03em}
.pill{display:inline-block;border-radius:999px;padding:3px 12px;font-weight:700;font-size:.95rem}
.sub{color:var(--muted);font-size:.9rem}
.gauge{width:100%;max-width:260px}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:14px 16px;margin:14px 0}
.card h2{font-size:1.15rem;margin:0 0 8px}
.advice{display:flex;gap:12px;align-items:center}
.advice p{margin:0}
.acts{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:12px}
.act{border-radius:12px;padding:8px 4px;text-align:center;font-size:.78rem;line-height:1.25;border:1px solid var(--line)}
.act b{display:block;font-size:.85rem}.ic{width:26px;height:26px;display:block;margin:0 auto 4px}
.act.ok{background:#eaf5e4}.act.care{background:#fdf3d6}.act.no{background:#fbe2dd}
.bars{display:grid;gap:8px}.bar{display:grid;grid-template-columns:76px 1fr 40px;gap:8px;align-items:center;font-size:.9rem}
.track{height:12px;border-radius:999px;background:#eee6d6;overflow:hidden}.fill{height:100%;border-radius:999px}
.bar .v{text-align:right;font-variant-numeric:tabular-nums;font-weight:700}
.bar small{display:block;color:var(--muted);font-size:.72rem;line-height:1.1}
.cigs{display:flex;flex-wrap:wrap;gap:4px;margin:8px 0}.cig{width:40px;height:8px}
.share{display:grid;grid-template-columns:2fr 1fr 1fr;gap:8px}
.btn{display:flex;align-items:center;justify-content:center;gap:6px;border:0;border-radius:12px;padding:12px 10px;font:700 .95rem system-ui,sans-serif;text-decoration:none;cursor:pointer;color:#fff;background:var(--ink)}
.btn.wa{background:#1f8f4e}.btn.ghost{background:#fff;color:var(--ink);border:1.5px solid var(--ink)}
.list{list-style:none;padding:0;margin:0}.list li{border-top:1px solid var(--line)}
.list li:first-child{border-top:0}
.list a{display:grid;grid-template-columns:1fr auto;gap:10px;align-items:center;padding:9px 2px;text-decoration:none}
.list .n{font-weight:600}.list .m{color:var(--muted);font-size:.8rem;display:block;font-weight:400}
.chip{min-width:52px;text-align:center;border-radius:10px;padding:4px 8px;font-weight:800;font-variant-numeric:tabular-nums}
.two{display:grid;grid-template-columns:1fr 1fr;gap:14px}.two .card{margin:0}
.grid{display:flex;flex-wrap:wrap;gap:6px}.grid a{text-decoration:none;border-radius:999px;padding:4px 10px;font-size:.85rem;border:1px solid var(--line);background:#fff}
.grid a i{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:5px}
input.search{width:100%;padding:13px 14px;border-radius:12px;border:1.5px solid var(--ink);font-size:1rem;background:#fff}
.results a{display:block;padding:8px 4px;border-bottom:1px solid var(--line);text-decoration:none}
.offer{display:flex;align-items:center;justify-content:space-between;gap:10px;background:#fff6e8;border-color:#f0d6b0}
.offer a.btn{background:var(--accent);white-space:nowrap}
.tip{display:flex;align-items:center;justify-content:space-between;gap:10px}
.scale{display:grid;gap:6px}.scale div{display:grid;grid-template-columns:90px 110px 1fr;gap:8px;font-size:.85rem;align-items:center}
.spark{width:100%;height:auto}
footer{color:var(--muted);font-size:.8rem;padding:20px 0 40px}footer a{color:var(--muted)}
.mascot{flex:none}
.hide{display:none}
@media (max-width:520px){.two{grid-template-columns:1fr}.big{font-size:3.4rem}.acts{grid-template-columns:repeat(2,1fr)}.share{grid-template-columns:1fr 1fr}.share .wa{grid-column:1/-1}}
"""

JS = """
document.querySelectorAll('[data-copy]').forEach(b=>b.onclick=()=>{navigator.clipboard&&navigator.clipboard.writeText(b.dataset.copy).then(()=>{b.textContent='Copied ✓'})});
document.querySelectorAll('[data-share]').forEach(b=>{if(!navigator.share){b.classList.add('hide');return}b.onclick=()=>navigator.share({title:document.title,text:b.dataset.share,url:location.href}).catch(()=>{})});
"""

SEARCH_JS = """
const q=document.getElementById('q'),out=document.getElementById('res');
q&&q.addEventListener('input',()=>{const v=q.value.trim().toLowerCase();if(!v){out.innerHTML='';return}
out.innerHTML=CITIES.filter(c=>c[0].toLowerCase().includes(v)||c[1].toLowerCase().includes(v)).slice(0,12)
.map(c=>`<a href="/${c[2]}/"><span class="chip" style="background:${c[4]};color:${c[5]}">${c[3]}</span> &nbsp;<b>${c[0]}</b>, ${c[1]}</a>`).join('')||'<p class="sub">No match. Try the state list below.</p>'});
"""


def now_ist():
    return datetime.now(IST)


def fmt_time(t):
    return t.strftime("%-d %b, %-I:%M %p") + " IST" if t else ""


def chip(aqi):
    b = band(aqi)
    return f'<span class="chip" style="background:{b["color"]};color:{b["ink"]}">{aqi}</span>'


def page(path, title, desc, body, level=2, extra_head="", scripts=""):
    url = f"{SITE_URL}{path}"
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}"><meta name="theme-color" content="#f6f1e7">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}"><meta property="og:type" content="website">
<meta property="og:image" content="{SITE_URL}/og/{level}.png"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">{VERIFY}{extra_head}
<style>{CSS}</style></head><body><div class="wrap">
<header class="top"><a href="/">{art.LOGO}<span class="brand">Saans</span><small>· India AQI today</small></a></header>
{body}
<footer>{SOURCE_NOTE[0]} Not medical advice. · <a href="/about/">About &amp; AQI scale</a> · <a href="/">All cities</a><br><br><b>📘 Exam &amp; job kits:</b> <a href=https://topmate.io/gulzar_ahmed14 rel=noopener>2027 exam planner, fresher resume kit, 90 AI prompts (from ₹49)</a><br><b>More free tools:</b> {NETWORK_HTML}</footer>
</div><script>{JS}{scripts}</script></body></html>"""


def share_block(text, url, label):
    wa = "https://wa.me/?text=" + __import__("urllib.parse").parse.quote(f"{text}\n{url}")
    return (f'<div class="card"><h2>Share {esc(label)} air with family</h2>'
            f'<div class="share"><a class="btn wa" href="{wa}" rel="noopener" target="_blank">'
            '<svg width="20" height="20" viewBox="0 0 24 24" fill="#fff" aria-hidden="true"><path d="M12 2a10 10 0 0 0-8.6 15.1L2 22l5-1.3A10 10 0 1 0 12 2zm5.6 14.2c-.2.7-1.4 1.3-2 1.4-.5 0-1.1.2-3.6-.8-3-1.2-4.9-4.3-5-4.5-.2-.2-1.2-1.6-1.2-3s.8-2.2 1-2.5c.3-.3.6-.4.8-.4h.6c.2 0 .4 0 .6.5l.9 2.1c.1.2.1.4 0 .6l-.4.6-.4.5c-.2.2-.3.4-.1.7.2.3.8 1.4 1.8 2.2 1.2 1.1 2.3 1.4 2.6 1.6.3.1.5.1.7-.1l1-1.2c.2-.3.4-.3.7-.2l2 1c.3.1.5.2.6.3.1.2.1.8-.2 1.6z"/></svg>'
            'Share on WhatsApp</a>'
            f'<button class="btn ghost" data-share="{esc(text)}">Share…</button>'
            f'<button class="btn ghost" data-copy="{esc(url)}">Copy link</button></div></div>')


def offer_block(key):
    o = offer_for(key)
    parts = []
    if o:
        t = o["text"] or REFERRAL_TEXT
        parts.append(f'<div class="card offer"><div><b>{esc(t)}</b><div class="sub">Shopping anyway? This link supports '
                     f'Saans at no extra cost to you.</div></div><a class="btn" href="{esc(o["url"])}" '
                     'rel="sponsored noopener" target="_blank">See offer ↗</a></div>')
    if UPI_ID:
        parts.append(f'<div class="card tip"><div><b>Saans is free, with no ads.</b><div class="sub">Like it? Buy us a chai '
                     f'with any UPI app.</div></div><a class="btn ghost" href="{esc(upi_link("Chai for Saans AQI"))}">☕ Tip via UPI</a></div>')
    return "".join(parts)


def activities(level):
    rows = [  # (icon, label, ok-upto-level, care-upto-level)
        ("walk", "Outdoor walk", 1, 2), ("kids", "Kids play outside", 1, 2),
        ("window", "Open windows", 1, 2), ("mask", "Mask outside", -1, 2),
    ]
    cells = []
    for ic, label, ok, care in rows:
        if ic == "mask":
            cls, verdict = ("ok", "Not needed") if level <= 1 else ("care", "If sensitive") if level == 2 else ("no", "Wear N95")
        else:
            cls, verdict = ("ok", "Yes") if level <= ok else ("care", "Keep it short") if level <= care else ("no", "Avoid")
        cells.append(f'<div class="act {cls}">{art.icon(ic)}<b>{verdict}</b>{label}</div>')
    return f'<div class="acts">{"".join(cells)}</div>'


def pollutant_bars(p):
    out = []
    for pid in sorted(p, key=lambda k: -p[k]["avg"]):
        v = int(round(p[pid]["avg"]))
        b = band(v)
        short, name, hi = POLLUTANTS[pid]
        w = max(3, min(100, v / 5))
        out.append(f'<div class="bar"><div><b>{short}</b><small>{esc(name.split(" (")[0])}</small></div>'
                   f'<div class="track"><div class="fill" style="width:{w:.0f}%;background:{b["color"]}"></div></div>'
                   f'<div class="v">{v}</div></div>')
    return ('<div class="card"><h2>What is in the air</h2><div class="bars">' + "".join(out) +
            '</div><p class="sub">Sub-index per pollutant (0–500, last 24 h average). The highest one sets the AQI.</p></div>')


def cig_block(pm25_index, place):
    if pm25_index is None:
        return ""
    pm = index_to_pm25(pm25_index)
    n = pm / 22.0  # Berkeley Earth: 22 µg/m³ of PM2.5 for a day ≈ one cigarette
    if n < 0.5:
        return ""
    k = round(n, 1)
    icons = art.CIG * min(int(round(n)), 30)
    return (f'<div class="card"><h2>Breathing {esc(place)} air today ≈ {k:g} cigarette{"s" if k != 1 else ""}</h2>'
            f'<div class="cigs">{icons}</div><p class="sub">Rough estimate from PM2.5 (about {pm:.0f} µg/m³), using '
            'Berkeley Earth\'s rule of thumb that 22 µg/m³ over a day is like smoking one cigarette.</p></div>')


def hero(place, crumbs, aqi, dom, when, level, uid, h1):
    b = band(aqi)
    return (f'<section class="hero">{art.scene(level, f"{place} sky at AQI {aqi}", uid=uid)}'
            f'<div class="over"><span class="crumbs">{crumbs}</span></div>'
            f'<div class="reading"><h1>{esc(h1)}</h1>'
            f'<div><div class="big" style="color:{b["color"] if b["level"] > 1 else "#2f7a3d"}">{aqi}</div>'
            f'<span class="pill" style="background:{b["color"]};color:{b["ink"]}">{b["name"]} · {b["hi"]}</span></div>'
            f'<div>{art.gauge(aqi, BANDS)}</div>'
            f'<div class="sub" style="grid-column:1/-1">Main pollutant: <b>{POLLUTANTS[dom][0]}</b> · Updated {fmt_time(when)}</div>'
            '</div></section>'
            f'<div class="card advice">{art.mascot(level, 84)}<p><b>{b["name"]} air.</b> {b["advice"]}</p></div>'
            + activities(level))


def max_pm25(stations):
    vals = [s["p"]["PM2.5"]["avg"] for s in stations if "PM2.5" in s["p"]]
    return sum(vals) / len(vals) if vals else None


def share_text(place, aqi):
    b = band(aqi)
    face = ["😊", "🙂", "😐", "😷", "🤢", "☠️"][b["level"]]
    return f"{face} {place} AQI right now: {aqi} ({b['name']}). Check your city's air on Saans 👇"


def write(site, rel, html_):
    d = os.path.join(site, rel.strip("/"))
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(html_)


def city_page(c, hist):
    level = band(c["aqi"])["level"]
    crumbs = f'<a href="/">India</a> › <a href="/{c["state_slug"]}/">{esc(c["state"])}</a>'
    pts = hist.get(c["slug"], [])
    trend = ""
    if len(pts) >= 3:
        series = [(datetime.fromisoformat(t).strftime("%-d %b %-I %p"), v) for t, v in pts]
        trend = (f'<div class="card"><h2>{esc(c["name"])} AQI, last few days</h2>'
                 f'{art.spark(series, lambda v: band(v)["color"])}</div>')
    # merge pollutant averages across stations for the bars
    agg = {}
    for s in c["stations"]:
        for pid, v in s["p"].items():
            agg.setdefault(pid, []).append(v["avg"])
    p = {k: {"avg": sum(v) / len(v)} for k, v in agg.items()}
    st_list = "".join(
        f'<li><a href="/{c["slug"]}/{s["slug"]}/"><span class="n">{esc(s["name"])}'
        f'<span class="m">{band(s["aqi"])["name"]} · {POLLUTANTS[s["dominant"]][0]}</span></span>{chip(s["aqi"])}</a></li>'
        for s in c["stations"])
    url = f"{SITE_URL}/{c['slug']}/"
    body = (hero(c["name"], crumbs, c["aqi"], c["dominant"], c["time"], level, "c", f'{c["name"]} AQI today')
            + share_block(share_text(c["name"], c["aqi"]), url, c["name"])
            + cig_block(max_pm25(c["stations"]), c["name"]) + trend + pollutant_bars(p)
            + f'<div class="card"><h2>{len(c["stations"])} monitoring station{"s" if len(c["stations"]) > 1 else ""} in {esc(c["name"])}</h2>'
            f'<ul class="list">{st_list}</ul></div>' + offer_block(c["slug"]))
    b = band(c["aqi"])
    title = f'{c["name"]} AQI Today: {c["aqi"]} ({b["name"]}) – Live Air Quality, {c["state"]}'
    desc = (f'{c["name"]} air quality right now is {c["aqi"]} ({b["name"]}), mainly {POLLUTANTS[c["dominant"]][1]}. '
            f'Live AQI from {len(c["stations"])} CPCB station(s), health advice, and the cigarette equivalent.')
    return page(f"/{c['slug']}/", title, desc, body, level)


def station_page(s, c):
    level = band(s["aqi"])["level"]
    crumbs = f'<a href="/">India</a> › <a href="/{c["slug"]}/">{esc(c["name"])}</a>'
    others = "".join(
        f'<li><a href="/{c["slug"]}/{o["slug"]}/"><span class="n">{esc(o["name"])}</span>{chip(o["aqi"])}</a></li>'
        for o in c["stations"] if o is not s)
    maplink = ""
    if s["lat"] and s["lon"]:
        maplink = (f'<p class="sub"><a href="https://www.google.com/maps?q={s["lat"]},{s["lon"]}" rel="noopener" '
                   'target="_blank">See this station on the map ↗</a></p>')
    short = s["name"].split(",")[0].split(" - ")[0]
    url = f"{SITE_URL}/{c['slug']}/{s['slug']}/"
    body = (hero(short, crumbs, s["aqi"], s["dominant"], s["time"], level, "s", f'{short} AQI today, {c["name"]}')
            + share_block(share_text(f'{short}, {c["name"]}', s["aqi"]), url, short)
            + cig_block(s["p"].get("PM2.5", {}).get("avg"), short) + pollutant_bars(s["p"])
            + f'<div class="card"><h2>Station</h2><p>{esc(s["name"])}</p>{maplink}</div>'
            + (f'<div class="card"><h2>Other stations in {esc(c["name"])}</h2><ul class="list">{others}</ul></div>' if others else "")
            + offer_block(f'{c["slug"]}/{s["slug"]}'))
    b = band(s["aqi"])
    title = f'{short} AQI Today: {s["aqi"]} ({b["name"]}) – {c["name"]} Air Quality'
    desc = f'Live AQI at {s["name"]}: {s["aqi"]} ({b["name"]}). Pollutant levels, health advice and nearby stations in {c["name"]}.'
    return page(f"/{c['slug']}/{s['slug']}/", title, desc, body, level)


def state_page(st):
    level = band(st["aqi"])["level"]
    rows = "".join(
        f'<li><a href="/{c["slug"]}/"><span class="n">{esc(c["name"])}<span class="m">{band(c["aqi"])["name"]} · '
        f'{len(c["stations"])} station(s)</span></span>{chip(c["aqi"])}</a></li>' for c in st["cities"])
    body = (f'<section class="hero">{art.scene(level, st["name"], uid="t")}'
            f'<div class="over"><span class="crumbs"><a href="/">India</a></span></div>'
            f'<div class="reading"><h1>{esc(st["name"])} AQI today, city by city</h1>'
            f'<div><div class="big" style="color:{band(st["aqi"])["color"]}">{st["aqi"]}</div><span class="sub">state average</span></div>'
            f'<div>{art.gauge(st["aqi"], BANDS)}</div></div></section>'
            f'<div class="card"><h2>Cities, most polluted first</h2><ul class="list">{rows}</ul></div>'
            + share_block(f'Air quality in {st["name"]} right now, city by city 👇', f'{SITE_URL}/{st["slug"]}/', st["name"])
            + offer_block(st["slug"]))
    title = f'{st["name"]} AQI Today – Live Air Quality in Every City'
    desc = f'Live AQI for {len(st["cities"])} cities in {st["name"]}, ranked from most polluted to cleanest, with health advice.'
    return page(f"/{st['slug']}/", title, desc, body, level)


def home_page(m, stamp):
    cities = m["cities"]
    worst, best = cities[:10], sorted(cities, key=lambda c: c["aqi"])[:10]
    li = lambda c: (f'<li><a href="/{c["slug"]}/"><span class="n">{esc(c["name"])}<span class="m">{esc(c["state"])}'
                    f'</span></span>{chip(c["aqi"])}</a></li>')
    counts = [0] * 6
    for c in cities:
        counts[band(c["aqi"])["level"]] += 1
    dist = "".join(f'<div><span class="pill" style="background:{b[3]};color:{b[4]}">{b[1]}</span>'
                   f'<span class="sub">{"0–50 51–100 101–200 201–300 301–400 401–500".split()[i]}</span>'
                   f'<span><b>{counts[i]}</b> cities</span></div>' for i, b in enumerate(BANDS))
    data = json.dumps([[c["name"], c["state"], c["slug"], c["aqi"], band(c["aqi"])["color"], band(c["aqi"])["ink"]]
                       for c in cities], ensure_ascii=False, separators=(",", ":"))
    states = "".join(f'<a href="/{s["slug"]}/"><i style="background:{band(s["aqi"])["color"]}"></i>{esc(s["name"])}</a>'
                     for s in m["states"])
    allc = "".join(f'<a href="/{c["slug"]}/"><i style="background:{band(c["aqi"])["color"]}"></i>{esc(c["name"])} {c["aqi"]}</a>'
                   for c in sorted(cities, key=lambda c: c["name"]))
    avg = int(round(sum(c["aqi"] for c in cities) / len(cities)))
    lvl = band(avg)["level"]
    top = cities[0]
    body = (f'<section class="hero">{art.scene(lvl, "India sky today", uid="h")}'
            f'<div class="reading"><h1>India AQI today: how clean is your city\'s air?</h1>'
            f'<div>{art.mascot(lvl, 88)}</div><div><p style="margin:0">Live AQI for <b>{len(cities)} Indian cities</b> and '
            f'<b>{len(m["stations"])} CPCB stations</b>, refreshed through the day. Most polluted now: '
            f'<a href="/{top["slug"]}/"><b>{esc(top["name"])}</b></a> at {chip(top["aqi"])}</p>'
            f'<p class="sub" style="margin:6px 0 0">Updated {fmt_time(stamp)}</p></div></div></section>'
            '<div class="card"><input id="q" class="search" type="search" placeholder="Type your city… (Delhi, Pune, Patna)" '
            'autocomplete="off" aria-label="Search city"><div id="res" class="results"></div></div>'
            f'<div class="two"><div class="card"><h2>😷 Most polluted now</h2><ul class="list">{"".join(map(li, worst))}</ul></div>'
            f'<div class="card"><h2>🌿 Cleanest air now</h2><ul class="list">{"".join(map(li, best))}</ul></div></div>'
            + share_block("Check your city's air quality right now, live from CPCB stations 👇", SITE_URL + "/", "India's")
            + ('<div class="card"><h2>📷 Today\'s air card</h2><p class="sub" style="margin:0 0 10px">Most polluted and '
               'cleanest cities as one picture, ready for WhatsApp Status or your family group.</p>'
               '<a class="btn ghost" href="/today.png" download="india-air-today.png">Download today\'s card</a></div>')
            + f'<div class="card"><h2>Cities by AQI level</h2><div class="scale">{dist}</div></div>'
            f'<div class="card"><h2>States</h2><div class="grid">{states}</div></div>'
            f'<div class="card"><h2>All cities</h2><div class="grid">{allc}</div></div>' + offer_block("home"))
    title = "India AQI Today – Live Air Quality Index of Every City | Saans"
    desc = (f"Live AQI for {len(cities)} Indian cities from {len(m['stations'])} CPCB stations. Most polluted now: "
            f"{top['name']} ({top['aqi']}). Health advice, cigarette equivalent and WhatsApp sharing.")
    return page("/", title, desc, body, lvl, scripts=f"const CITIES={data};{SEARCH_JS}")


def about_page():
    rows = "".join(f'<div><span class="pill" style="background:{b[3]};color:{b[4]}">{b[1]}</span>'
                   f'<span class="sub">{"0–50 51–100 101–200 201–300 301–400 401+".split()[i]} · {b[2]}</span>'
                   f'<span>{b[5]}</span></div>' for i, b in enumerate(BANDS))
    faces = "".join(art.mascot(i, 56) for i in range(6))
    body = (f'<div class="card"><h1>About Saans and the AQI scale</h1><div>{faces}</div>'
            '<p>Saans (साँस, "breath") shows India\'s National Air Quality Index for every city and station that the '
            'Central Pollution Control Board publishes. Pages rebuild automatically several times a day.</p>'
            '<p>For each station, every pollutant gets a sub-index from 0 to 500 based on its average over the last '
            '24 hours. The highest sub-index is the station\'s AQI, as long as PM2.5 or PM10 is measured. A city\'s AQI is '
            'the average of its stations.</p></div>'
            f'<div class="card"><h2>What each level means</h2><div class="scale" style="gap:10px">{rows}</div></div>'
            f'<div class="card"><h2>Data and licence</h2><p>{SOURCE_NOTE[0]}</p><p>Readings come from the Central Pollution '
            'Control Board\'s Continuous Ambient Air Quality Monitoring network (Ministry of Environment, Forest and Climate '
            'Change). Saans is an independent site and is not affiliated with CPCB or OpenAQ.</p></div>')
    return page("/about/", "About Saans – India AQI scale explained", "What India's AQI levels mean, how the AQI is "
                "calculated, and where the data comes from.", body, 1)


def write_post_feed(site, cities, stamp):
    """today.png (shareable card) and post.json (today's post for the Telegram channel robot)."""
    photo = None
    try:
        from card import make_card
        make_card(cities, stamp, SITE_URL, os.path.join(site, "today.png"))
        photo = f"{SITE_URL}/today.png?d={stamp.strftime('%Y%m%d%H')}"
    except ImportError:
        print("Pillow not installed: skipping today.png")
    worst, best = cities[:5], sorted(cities, key=lambda c: c["aqi"])[:5]
    line = lambda n, c: f"{n}. {c['name']}: {c['aqi']} ({band(c['aqi'])['name']})"
    text = "\n".join([f"🌫️ India air today · {stamp.strftime('%-d %B, %-I %p')}", "", "😷 Most polluted"]
                     + [line(n, c) for n, c in enumerate(worst, 1)] + ["", "🌿 Cleanest"]
                     + [line(n, c) for n, c in enumerate(best, 1)]
                     + ["", "Check your city live, with health tips:", SITE_URL + "/"])
    post = {"id": f"aqi-{stamp.strftime('%Y-%m-%d')}", "date": stamp.strftime("%Y-%m-%d"), "photo": photo,
            "text": text[:1024], "button": {"text": "🔎 Check your city", "url": SITE_URL + "/"}, "polls": []}
    with open(os.path.join(site, "post.json"), "w", encoding="utf-8") as fh:
        json.dump({"site": SITE_URL, "posts": [post]}, fh, ensure_ascii=False, indent=1)


def update_history(path, cities, stamp):
    hist = json.load(open(path)) if path and os.path.exists(path) else {}
    key = stamp.replace(minute=0, second=0, microsecond=0, tzinfo=None).isoformat()
    cutoff = (stamp - timedelta(days=8)).replace(tzinfo=None).isoformat()
    for c in cities:
        pts = [p for p in hist.get(c["slug"], []) if p[0] >= cutoff and p[0] != key]
        pts.append([key, c["aqi"]])
        hist[c["slug"]] = sorted(pts)
    if path:
        with open(path, "w") as fh:
            json.dump(hist, fh, separators=(",", ":"))
    return hist


def main(raw_path, site, hist_path=None, manifest_path=None):
    rows = json.load(open(raw_path, encoding="utf-8"))
    m = build_model(rows)
    SOURCE_NOTE[0] = (
        'Data: Central Pollution Control Board (CPCB) monitoring stations, via '
        '<a href="https://openaq.org" rel="noopener">OpenAQ</a>. AQI uses CPCB breakpoints on recent hourly readings '
        '(24-hour average, 8-hour for CO and ozone) and may differ slightly from official figures.'
        if m["source"] == "openaq" else
        'Data: Central Pollution Control Board (CPCB) real-time AQI via <a href="https://data.gov.in" rel="noopener">'
        'data.gov.in</a>, used under the Government Open Data License – India. Readings are 24-hour averages per '
        'pollutant and may differ from other apps.')
    if len(m["cities"]) < 20:
        sys.exit(f"Only {len(m['cities'])} cities parsed; not publishing")
    for c in m["cities"]:
        if c["slug"] in RESERVED:
            c["slug"] += "-city"
        c["state_slug"] = next(s["slug"] for s in m["states"] if s["name"] == c["state"])
    times = [c["time"] for c in m["cities"] if c["time"]]
    stamp = max(times).replace(tzinfo=IST) if times else now_ist()
    hist = update_history(hist_path, m["cities"], stamp)

    if os.path.exists(site):
        shutil.rmtree(site)
    os.makedirs(site)
    manifest = {}
    day = stamp.strftime("%Y-%m-%d")

    def add(rel, html_, aqi):
        write(site, rel, html_)
        manifest[f"{SITE_URL}{rel}"] = hashlib.sha1(f"{day}:{band(aqi)['level']}".encode()).hexdigest()[:12]

    add("/", home_page(m, stamp), m["cities"][0]["aqi"])
    for c in m["cities"]:
        add(f"/{c['slug']}/", city_page(c, hist), c["aqi"])
        for s in c["stations"]:
            add(f"/{c['slug']}/{s['slug']}/", station_page(s, c), s["aqi"])
    for st in m["states"]:
        add(f"/{st['slug']}/", state_page(st), st["aqi"])
    write(site, "/about/", about_page())
    with open(os.path.join(site, "404.html"), "w", encoding="utf-8") as fh:
        fh.write(page("/404", "Page not found – Saans", "Page not found", '<div class="card"><h1>That page drifted away</h1>'
                      '<p>Stations are sometimes renamed. <a href="/">Find your city</a>.</p></div>', 1))

    # static assets
    assets = os.path.join(ROOT, "assets")
    if os.path.isdir(assets):
        shutil.copytree(assets, site, dirs_exist_ok=True)
    if INDEXNOW_KEY:
        open(os.path.join(site, f"{INDEXNOW_KEY}.txt"), "w").write(INDEXNOW_KEY)
    write_post_feed(site, m["cities"], stamp)
    lastmod = stamp.strftime("%Y-%m-%d")
    urls = list(manifest) + [f"{SITE_URL}/about/"]
    with open(os.path.join(site, "sitemap.xml"), "w") as fh:
        fh.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        fh.writelines(f"<url><loc>{u}</loc><lastmod>{lastmod}</lastmod><changefreq>hourly</changefreq></url>\n" for u in urls)
        fh.write("</urlset>\n")
    with open(os.path.join(site, "robots.txt"), "w") as fh:
        fh.write(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")
    with open(os.path.join(site, "_headers"), "w") as fh:
        fh.write("/*\n  Cache-Control: public, max-age=600\n/og/*\n  Cache-Control: public, max-age=86400\n")
    if manifest_path:
        with open(manifest_path, "w") as fh:
            json.dump(manifest, fh)
    print(f"{len(m['cities'])} cities, {len(m['stations'])} stations, {len(m['states'])} states, "
          f"{len(manifest) + 2} pages{' (converted concentrations)' if m['raw_conc'] else ''}")


if __name__ == "__main__":
    main(*sys.argv[1:5])

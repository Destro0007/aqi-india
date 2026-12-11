"""Turn CPCB rows into stations, cities and states with an AQI each.

Each row is one pollutant at one station: min/avg/max for the last 24 hours.
The National AQI of a station is the highest pollutant sub-index, and needs PM2.5
or PM10 (CPCB rule). A city's AQI is the average of its stations.
The feed's values are sub-indices; if a run ever looks like raw concentrations
(CO in mg/m3 is a single digit), the CPCB breakpoints convert them.
"""
import re, statistics, unicodedata
from datetime import datetime

POLLUTANTS = {
    "PM2.5": ("PM2.5", "Fine dust (PM2.5)", "धूल के बारीक कण"),
    "PM10": ("PM10", "Dust (PM10)", "धूल (PM10)"),
    "NO2": ("NO₂", "Nitrogen dioxide (traffic)", "नाइट्रोजन डाइऑक्साइड"),
    "SO2": ("SO₂", "Sulphur dioxide (industry)", "सल्फर डाइऑक्साइड"),
    "CO": ("CO", "Carbon monoxide", "कार्बन मोनोऑक्साइड"),
    "OZONE": ("O₃", "Ozone", "ओज़ोन"),
    "NH3": ("NH₃", "Ammonia", "अमोनिया"),
}

# (upper AQI, name, Hindi, colour, text colour, advice)
BANDS = [
    (50, "Good", "अच्छा", "#3f9b4f", "#fff", "Air is clean. A great day for a walk, a run or opening the windows."),
    (100, "Satisfactory", "संतोषजनक", "#8cbf3f", "#1d2a12", "Fine for most people. Very sensitive people may feel minor breathing discomfort."),
    (200, "Moderate", "मध्यम", "#e9b72f", "#2d2208", "People with asthma, lung or heart disease, children and elders may feel discomfort. Keep long outdoor exercise short."),
    (300, "Poor", "खराब", "#e7792b", "#fff", "Most people may feel breathing discomfort on long exposure. Wear an N95 mask outside and avoid morning walks near traffic."),
    (400, "Very Poor", "बहुत खराब", "#d1403a", "#fff", "Breathing illness is likely on long exposure. Stay indoors when you can, keep windows shut, run a purifier and wear an N95 outside."),
    (10**9, "Severe", "गंभीर", "#7b2342", "#fff", "Affects healthy people and seriously hurts those with illness. Avoid all outdoor activity; schools often close at this level."),
]

# CPCB concentration breakpoints (used only if a feed ever sends concentrations)
BREAKPOINTS = {
    "PM10": [0, 50, 100, 250, 350, 430, 510], "PM2.5": [0, 30, 60, 90, 120, 250, 380],
    "NO2": [0, 40, 80, 180, 280, 400, 520], "OZONE": [0, 50, 100, 168, 208, 748, 940],
    "CO": [0, 1, 2, 10, 17, 34, 46], "SO2": [0, 40, 80, 380, 800, 1600, 2100],
    "NH3": [0, 200, 400, 800, 1200, 1800, 2400],
}
AQI_STEPS = [0, 50, 100, 200, 300, 400, 500]


def band(aqi):
    for b in BANDS:
        if aqi <= b[0]:
            return {"max": b[0], "name": b[1], "hi": b[2], "color": b[3], "ink": b[4], "advice": b[5],
                    "level": BANDS.index(b)}


def conc_to_index(pid, c):
    bp = BREAKPOINTS.get(pid)
    if not bp:
        return c
    for i in range(1, len(bp)):
        if c <= bp[i]:
            lo, hi = bp[i - 1], bp[i]
            return AQI_STEPS[i - 1] + (c - lo) * (AQI_STEPS[i] - AQI_STEPS[i - 1]) / (hi - lo)
    return 500


def index_to_pm25(idx):
    """Approximate PM2.5 in µg/m³ from its sub-index (inverse of the breakpoints)."""
    bp = BREAKPOINTS["PM2.5"]
    for i in range(1, len(AQI_STEPS)):
        if idx <= AQI_STEPS[i]:
            lo, hi = AQI_STEPS[i - 1], AQI_STEPS[i]
            return bp[i - 1] + (idx - lo) * (bp[i] - bp[i - 1]) / (hi - lo)
    return bp[-1]


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "x"


FIX = {"TamilNadu": "Tamil Nadu", "Tamil nadu": "Tamil Nadu", "Bengaluru": "Bengaluru", "Delhi NCR": "Delhi"}


def clean_name(s):
    s = re.sub(r"\s+", " ", str(s or "").replace("_", " ")).strip()
    return FIX.get(s, s)


def num(v):
    try:
        f = float(str(v).strip())
        return f if f == f else None
    except (TypeError, ValueError):
        return None


def parse_time(s):
    for fmt in ("%d-%m-%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%d-%m-%Y %H:%M"):
        try:
            return datetime.strptime(str(s).strip(), fmt)
        except ValueError:
            pass
    return None


def field(r, *names):
    for n in names:
        if n in r and r[n] not in (None, "", "NA"):
            return r[n]
    return None


def build_model(rows):
    stations = {}
    for r in rows:
        pid = str(field(r, "pollutant_id") or "").strip().upper().replace("OZONE", "OZONE")
        if pid == "O3":
            pid = "OZONE"
        if pid not in POLLUTANTS:
            continue
        city, state, name = clean_name(field(r, "city")), clean_name(field(r, "state")), clean_name(field(r, "station"))
        if not (city and state and name):
            continue
        avg = num(field(r, "avg_value", "pollutant_avg"))
        if avg is None:
            continue
        key = (state, city, name)
        st = stations.setdefault(key, {"name": name, "city": city, "state": state, "p": {}, "time": None,
                                       "lat": num(field(r, "latitude")), "lon": num(field(r, "longitude"))})
        st["p"][pid] = {"avg": avg, "min": num(field(r, "min_value", "pollutant_min")),
                        "max": num(field(r, "max_value", "pollutant_max"))}
        t = parse_time(field(r, "last_update"))
        if t and (st["time"] is None or t > st["time"]):
            st["time"] = t

    co = [s["p"]["CO"]["avg"] for s in stations.values() if "CO" in s["p"]]
    raw_conc = bool(co) and statistics.median(co) < 6 and not any(r.get("source") == "openaq" for r in rows)  # CO sub-index is rarely that low everywhere
    if raw_conc:
        for s in stations.values():
            for pid, v in s["p"].items():
                for k in ("avg", "min", "max"):
                    if v[k] is not None:
                        v[k] = conc_to_index(pid, v[k])

    out = []
    for s in stations.values():
        if not ({"PM2.5", "PM10"} & set(s["p"])):
            continue
        dom = max(s["p"], key=lambda k: s["p"][k]["avg"])
        s["aqi"] = int(round(min(s["p"][dom]["avg"], 500)))
        s["dominant"] = dom
        s["slug"] = slug(s["name"])
        out.append(s)

    cities, states = {}, {}
    for s in out:
        c = cities.setdefault((s["state"], s["city"]), {"name": s["city"], "state": s["state"], "stations": []})
        c["stations"].append(s)
    used = {}
    for c in sorted(cities.values(), key=lambda c: (-len(c["stations"]), c["name"])):
        sl = slug(c["name"])
        if sl in used:  # same city name in two states
            sl = f"{sl}-{slug(c['state'])}"
        used[sl] = 1
        c["slug"] = sl
        c["stations"].sort(key=lambda s: -s["aqi"])
        seen = {}
        for s in c["stations"]:
            if s["slug"] in seen:
                s["slug"] += f"-{len(seen)}"
            seen[s["slug"]] = 1
        c["aqi"] = int(round(sum(s["aqi"] for s in c["stations"]) / len(c["stations"])))
        doms = [s["dominant"] for s in c["stations"]]
        c["dominant"] = max(set(doms), key=doms.count)
        c["time"] = max((s["time"] for s in c["stations"] if s["time"]), default=None)
        st = states.setdefault(c["state"], {"name": c["state"], "slug": "state-" + slug(c["state"]), "cities": []})
        st["cities"].append(c)
    for st in states.values():
        st["cities"].sort(key=lambda c: -c["aqi"])
        n = sum(len(c["stations"]) for c in st["cities"])
        st["aqi"] = int(round(sum(s["aqi"] for c in st["cities"] for s in c["stations"]) / n))
    return {"stations": out, "cities": sorted(cities.values(), key=lambda c: -c["aqi"]),
            "states": sorted(states.values(), key=lambda s: s["name"]), "raw_conc": raw_conc,
            "source": "openaq" if any(r.get("source") == "openaq" for r in rows) else "datagov"}

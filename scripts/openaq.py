"""Fetch India's CPCB reference-monitor readings from the OpenAQ API (v3).

data.gov.in refuses connections from GitHub's servers, so the live build uses
OpenAQ, which republishes the same CPCB stations. Needs OPENAQ_API_KEY.

OpenAQ gives the latest hourly concentration per sensor. We keep a rolling
24-hour store of readings between runs (readings.json, cached by the workflow)
and turn their average into CPCB sub-indices (8-hour window for CO and ozone),
so the AQI follows the CPCB method as closely as the data allows.

Output rows match the data.gov.in shape that build.py reads, with avg_value
already a sub-index.
"""
import json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from aqi import conc_to_index  # noqa: E402
from common import setting  # noqa: E402

API = "https://api.openaq.org/v3"
HERE = os.path.dirname(os.path.abspath(__file__))
CITY_STATES = json.load(open(os.path.join(HERE, "city_states.json"), encoding="utf-8"))

# OpenAQ parameter name -> CPCB pollutant id
PARAMS = {"pm25": "PM2.5", "pm10": "PM10", "no2": "NO2", "so2": "SO2", "co": "CO", "o3": "OZONE", "nh3": "NH3"}
PPB_TO_UG = {"NO2": 1.88, "SO2": 2.62, "OZONE": 1.96, "NH3": 0.70, "CO": 1.145}  # CO: ppm -> mg/m3

AGENCY_STATE = {
    "DPCC": "Delhi", "MPCB": "Maharashtra", "KSPCB": "Karnataka", "TNPCB": "Tamil Nadu", "UPPCB": "Uttar Pradesh",
    "HSPCB": "Haryana", "RSPCB": "Rajasthan", "BSPCB": "Bihar", "WBPCB": "West Bengal", "GPCB": "Gujarat",
    "MPPCB": "Madhya Pradesh", "PPCB": "Punjab", "APPCB": "Andhra Pradesh", "TSPCB": "Telangana", "OSPCB": "Odisha",
    "KSPCB-K": "Kerala", "Kerala PCB": "Kerala", "JSPCB": "Jharkhand", "CECB": "Chhattisgarh", "ASPCB": "Assam",
    "PCBA": "Assam", "HPPCB": "Himachal Pradesh", "UKPCB": "Uttarakhand", "MSPCB": "Meghalaya", "NPCB": "Nagaland",
    "TSPCB-T": "Tripura", "SPCB-T": "Tripura", "Mizoram PCB": "Mizoram", "MiPCB": "Mizoram", "SSPCB": "Sikkim",
    "JKSPCB": "Jammu and Kashmir", "GSPCB": "Goa", "PPCC": "Puducherry", "CPCC": "Chandigarh", "BSPCB-B": "Bihar",
    "MoEFCC": "", "CPCB": "", "IMD": "", "IITM": "", "SAFAR": "",
}
STATE_ABBR = {"UP": "Uttar Pradesh", "MP": "Madhya Pradesh", "HR": "Haryana", "RJ": "Rajasthan", "MH": "Maharashtra",
              "WB": "West Bengal", "TN": "Tamil Nadu", "AP": "Andhra Pradesh", "UK": "Uttarakhand", "HP": "Himachal Pradesh",
              "JK": "Jammu and Kashmir", "KA": "Karnataka", "GJ": "Gujarat", "PB": "Punjab", "BR": "Bihar", "OD": "Odisha"}
STATE_NAMES = {v.lower() for v in STATE_ABBR.values()} | {"kerala", "delhi", "assam", "telangana", "jharkhand",
               "chhattisgarh", "goa", "tripura", "mizoram", "meghalaya", "nagaland", "sikkim", "manipur", "puducherry"}
CITY_FIX = {"new delhi": "Delhi", "du": "Delhi", "gurgaon": "Gurugram", "bangalore": "Bengaluru", "bombay": "Mumbai",
            "calcutta": "Kolkata", "madras": "Chennai", "navi mumbai": "Navi Mumbai", "greater noida": "Greater Noida"}
STATE_FIX = {"Gurugram": "Haryana", "Bengaluru": "Karnataka", "Bhiwadi": "Rajasthan", "Greater Noida": "Uttar Pradesh",
             "Navi Mumbai": "Maharashtra", "Delhi": "Delhi", "Mysuru": "Karnataka", "Kalaburagi": "Karnataka",
             "Belagavi": "Karnataka", "Vijayapura": "Karnataka", "Prayagraj": "Uttar Pradesh", "Thoothukudi": "Tamil Nadu",
             "Puducherry": "Puducherry", "Panchgaon": "Haryana", "Pimpri-Chinchwad": "Maharashtra", "Thrissur": "Kerala", "Thiruvananthapuram": "Kerala", "Kochi": "Kerala", "Aizawl": "Mizoram"}


def get(path, params, key, tries=5):
    url = f"{API}{path}?" + urllib.parse.urlencode(params, doseq=True)
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"X-API-Key": key, "User-Agent": "aqi-site-builder/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                rem = r.headers.get("x-ratelimit-remaining")
                if rem is not None and rem.isdigit() and int(rem) < 3:
                    time.sleep(int(r.headers.get("x-ratelimit-reset", "10") or 10) + 1)
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429 or e.code >= 500:
                time.sleep(15 * (attempt + 1))
                continue
            raise SystemExit(f"OpenAQ {path}: HTTP {e.code} {e.read()[:300]!r}")
        except (urllib.error.URLError, TimeoutError) as e:
            print(f"retry {attempt + 1}: {e}")
            time.sleep(5 * (attempt + 1))
    raise SystemExit(f"OpenAQ {path}: gave up")


def pages(path, params, key, limit=1000, max_pages=80):
    for page in range(1, max_pages + 1):
        d = get(path, {**params, "limit": limit, "page": page}, key)
        res = d.get("results") or []
        yield from res
        if len(res) < limit:
            return


def split_name(name):
    """'Anand Vihar, Delhi - DPCC' -> ('Anand Vihar', 'Delhi', 'DPCC')."""
    agency = ""
    m = re.match(r"^(.*?)\s*-\s+([A-Za-z][A-Za-z .&-]{1,25})$", name.strip())
    if m:
        name, agency = m.group(1), m.group(2).strip()
    parts = [p.strip() for p in name.split(",") if p.strip()]
    if len(parts) > 2 and (parts[-1].upper() in STATE_ABBR or parts[-1].lower() in STATE_NAMES):
        agency = agency or parts[-1].upper()
        parts = parts[:-1]
    city = parts[-1] if parts else ""
    return name.strip(), city, agency


def place(loc):
    full, city, agency = split_name(loc.get("name") or "")
    city = city or (loc.get("locality") or "")
    city = re.sub(r"\s+", " ", city).strip()
    city = CITY_FIX.get(city.lower(), city.title() if city.isupper() or city.islower() else city)
    state = (STATE_FIX.get(city) or CITY_STATES.get(city.lower()) or STATE_ABBR.get(agency.upper(), "")
             or AGENCY_STATE.get(agency, "") or next((v for k, v in AGENCY_STATE.items() if k and k in agency), ""))
    return full, city, state


def fetch(key, store_path):
    locs, sensors = {}, {}
    for loc in pages("/locations", {"iso": "IN", "monitor": "true"}, key):
        prov = ((loc.get("provider") or {}).get("name") or "")
        last = ((loc.get("datetimeLast") or {}).get("utc") or "")
        if loc.get("isMobile") or not last or prov.lower() == "airnow":  # AirNow repeats US embassy monitors
            continue
        if datetime.fromisoformat(last.replace("Z", "+00:00")) < datetime.now(timezone.utc) - timedelta(days=2):
            continue
        full, city, state = place(loc)
        if not city:
            continue
        locs[loc["id"]] = {"station": full, "city": city, "state": state or "Other", "provider": prov,
                           "lat": (loc.get("coordinates") or {}).get("latitude"),
                           "lon": (loc.get("coordinates") or {}).get("longitude")}
        for s in loc.get("sensors") or []:
            p = s.get("parameter") or {}
            if p.get("name") in PARAMS:
                sensors[s["id"]] = (loc["id"], PARAMS[p["name"]], (p.get("units") or "").lower(), p.get("id"))
    provs = {}
    for v in locs.values():
        provs[v["provider"]] = provs.get(v["provider"], 0) + 1
    print(f"{len(locs)} active India monitor locations, {len(sensors)} sensors; providers: {provs}")
    print("sample names:", [v["station"] + " | " + v["city"] + " | " + v["state"] for v in list(locs.values())[:8]])
    no_state = sorted({v["city"] for v in locs.values() if v["state"] == "Other"})
    if no_state:
        print("cities without a state match:", no_state[:60])

    store = json.load(open(store_path)) if store_path and os.path.exists(store_path) else {}
    now = datetime.now(timezone.utc)
    pids = sorted({s[3] for s in sensors.values() if s[3]})
    got = 0
    for pid in pids:
        for r in pages(f"/parameters/{pid}/latest", {"iso": "IN"}, key):
            sid = r.get("sensorsId")
            if sid not in sensors or r.get("value") is None:
                continue
            t = ((r.get("datetime") or {}).get("utc") or "")
            if not t:
                continue
            rows = store.setdefault(str(sid), [])
            if not rows or rows[-1][0] != t:
                rows.append([t, r["value"]])
            got += 1
    print(f"{got} latest readings")
    cutoff = (now - timedelta(hours=24)).isoformat().replace("+00:00", "Z")
    for sid in list(store):
        store[sid] = [x for x in store[sid] if x[0] >= cutoff and x[1] is not None and x[1] >= 0]
        if not store[sid] or int(sid) not in sensors:
            del store[sid]
    if store_path:
        with open(store_path, "w") as fh:
            json.dump(store, fh, separators=(",", ":"))

    rows = []
    for sid, vals in store.items():
        lid, pol, units, _ = sensors[int(sid)]
        loc = locs[lid]
        window = 8 if pol in ("CO", "OZONE") else 24
        since = (now - timedelta(hours=window)).isoformat().replace("+00:00", "Z")
        recent = [v for t, v in vals if t >= since] or [vals[-1][1]]
        conc = [to_cpcb_units(pol, units, v) for v in recent]
        avg = sum(conc) / len(conc)
        last = max(t for t, _ in vals)
        local = datetime.fromisoformat(last.replace("Z", "+00:00")).astimezone(timezone(timedelta(hours=5, minutes=30)))
        rows.append({"source": "openaq", "country": "India", "state": loc["state"], "city": loc["city"], "station": loc["station"],
                     "last_update": local.strftime("%d-%m-%Y %H:%M:%S"), "latitude": loc["lat"], "longitude": loc["lon"],
                     "pollutant_id": pol, "avg_value": round(conc_to_index(pol, avg), 1),
                     "min_value": round(conc_to_index(pol, min(conc)), 1), "max_value": round(conc_to_index(pol, max(conc)), 1)})
    return rows


def to_cpcb_units(pol, units, v):
    """CPCB breakpoints use µg/m³, except CO in mg/m³."""
    if "ppb" in units:
        v = v * PPB_TO_UG.get(pol, 1)
        return v / 1000 if pol == "CO" else v
    if "ppm" in units:
        return v * PPB_TO_UG.get(pol, 1) if pol == "CO" else v * 1000 * PPB_TO_UG.get(pol, 1)
    if pol == "CO" and ("µg" in units or "ug" in units or "μg" in units):
        return v / 1000
    return v


if __name__ == "__main__":
    out, store = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else None)
    key = setting("OPENAQ_API_KEY")
    if not key:
        sys.exit("OPENAQ_API_KEY is not set")
    rows = fetch(key, store)
    if len(rows) < 100:
        sys.exit(f"Only {len(rows)} readings; keeping the old site")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(rows, fh, ensure_ascii=False)
    print(f"{len(rows)} pollutant readings written")

"""Download the latest CPCB station readings from data.gov.in.

Usage: python scripts/fetch.py data/raw.json

Source: "Real time Air Quality Index from various locations" (CPCB), published on
data.gov.in under the Government Open Data License - India, which allows
commercial use with attribution. The API key comes from DATA_GOV_IN_KEY (env or
config.json); without one, the public sample key is used, which returns 10 rows
per request, so we page through with offset.
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import setting  # noqa: E402

RESOURCE = "3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"
SAMPLE_KEY = "579b464db66ec23bdd000001cdd3946e44ce4aad7209ff7b23ac571b"
API = f"https://api.data.gov.in/resource/{RESOURCE}"


def get(params, tries=4):
    url = API + "?" + urllib.parse.urlencode(params)
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "aqi-site-builder/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            if attempt == tries - 1:
                raise
            print(f"retry {attempt + 1}: {e}")
            time.sleep(3 * (attempt + 1))


def fetch_all():
    key = setting("DATA_GOV_IN_KEY") or SAMPLE_KEY
    page = 1000 if key != SAMPLE_KEY else 10
    first = get({"api-key": key, "format": "json", "limit": page, "offset": 0})
    total = min(int(first.get("total") or 0), 20000)
    rows = list(first.get("records") or [])
    step = len(rows) or page
    from concurrent.futures import ThreadPoolExecutor

    def one(off):
        return get({"api-key": key, "format": "json", "limit": step, "offset": off}).get("records") or []

    with ThreadPoolExecutor(max_workers=6) as pool:
        for recs in pool.map(one, range(step, total, step)):
            rows += recs
    print(f"{len(rows)} rows of {total} (page size {step}, {'own' if key != SAMPLE_KEY else 'sample'} key)")
    return rows


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "data/raw.json"
    rows = fetch_all()
    if len(rows) < 100:
        sys.exit(f"Only {len(rows)} rows came back; keeping the old site rather than publishing a broken one")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(rows, fh, ensure_ascii=False)

"""Tell IndexNow search engines (Bing, Yandex, Seznam, Naver...) about new or changed pages.

Usage: python scripts/indexnow.py new-manifest.json sent.json
sent.json records what engines accepted; refused batches are retried on the next build.
Only URLs whose data changed since the last run are sent, as IndexNow asks.
Bing shares IndexNow URLs with its partners; Google does not use IndexNow (it reads the sitemap).
"""
import json, os, sys, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import INDEXNOW_KEY, SITE_URL  # noqa: E402

BATCH = 10000  # IndexNow maximum per request


def changed_urls(new, old):
    return [u for u, h in new.items() if old.get(u) != h]


def submit(urls):
    """Send URLs in batches; return the URLs the engines accepted."""
    accepted = []
    if not INDEXNOW_KEY:
        print("No INDEXNOW_KEY set, skipping")
        return accepted
    host = urllib.parse.urlparse(SITE_URL).netloc
    for i in range(0, len(urls), BATCH):
        body = json.dumps({"host": host, "key": INDEXNOW_KEY,
                           "keyLocation": f"{SITE_URL}/{INDEXNOW_KEY}.txt",
                           "urlList": urls[i:i + BATCH]}).encode()
        req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body,
                                     headers={"Content-Type": "application/json; charset=utf-8"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                print(f"Batch {i // BATCH + 1}: HTTP {r.status}, {len(urls[i:i + BATCH])} URLs")
                accepted += urls[i:i + BATCH]
        except urllib.error.HTTPError as e:  # never fail the deploy over this
            print(f"Batch {i // BATCH + 1}: HTTP {e.code} {e.read()[:200]!r} (will retry next build)")
    return accepted


if __name__ == "__main__":
    new = json.load(open(sys.argv[1]))
    sent_path = sys.argv[2]
    old = json.load(open(sent_path)) if os.path.exists(sent_path) else {}
    urls = changed_urls(new, old)
    if not old:
        urls = [f"{SITE_URL}/"] + urls
    print(f"{len(urls)} new or changed pages")
    for u in submit(urls):
        if u in new:
            old[u] = new[u]
    with open(sent_path, "w") as fh:
        json.dump(old, fh, separators=(",", ":"))

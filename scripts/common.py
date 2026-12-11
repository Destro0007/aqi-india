"""Settings from config.json (an environment variable with the same name wins)."""
import hashlib, html, json, os, re, urllib.parse

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
_CFG_PATH = os.environ.get("CONFIG_PATH") or os.path.join(ROOT, "config.json")
CFG = json.load(open(_CFG_PATH, encoding="utf-8")) if os.path.exists(_CFG_PATH) else {}


def setting(name):
    return (os.environ.get(name) or str(CFG.get(name, ""))).strip()


SITE_URL = (os.environ.get("SITE_URL") or "https://example.pages.dev").rstrip("/")
SITE_NAME = setting("SITE_NAME") or "India AQI Today"
INDEXNOW_KEY = setting("INDEXNOW_KEY")
UPI_ID = setting("UPI_ID")
UPI_NAME = setting("UPI_NAME") or SITE_NAME
REFERRAL_TEXT = setting("REFERRAL_TEXT") or "Today's deal"


def verify_meta():
    tags = []
    for name, key in (("google-site-verification", "GOOGLE_SITE_VERIFICATION"), ("msvalidate.01", "BING_SITE_VERIFICATION")):
        val = setting(key)
        m = re.search(r'content="([^"]+)"', val)
        val = m.group(1) if m else val
        if re.fullmatch(r"[A-Za-z0-9_\-]{10,100}", val or ""):
            tags.append(f'<meta name="{name}" content="{val}">')
    return "".join(tags)


def _offers():
    seen, good = set(), []
    for o in CFG.get("REFERRALS", []):
        o = {"url": o, "text": ""} if isinstance(o, str) else o
        url = str(o.get("url", "")).strip()
        if url.startswith("https://") and url not in seen:
            seen.add(url)
            good.append({"url": url, "text": str(o.get("text", "")).strip()})
    return good


OFFERS = _offers()
VERIFY = verify_meta()


def offer_for(key):
    """One offer per page; pages rotate evenly through all offers."""
    if not OFFERS:
        return None
    return OFFERS[int(hashlib.sha1(key.encode()).hexdigest(), 16) % len(OFFERS)]


def upi_link(note):
    if not UPI_ID:
        return ""
    q = urllib.parse.urlencode({"pa": UPI_ID, "pn": UPI_NAME, "cu": "INR", "tn": note[:40]})
    return "upi://pay?" + q


esc = html.escape

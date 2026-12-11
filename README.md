# Saans · India AQI today

Static site with a live air-quality page for every Indian city, CPCB monitoring
station and state, plus health advice, a cigarette-equivalent estimate and
WhatsApp sharing. No server, no database, no paid services.

**How it runs:** the "Deploy India AQI site" workflow in
`Destro0007/exam-photo-resizer` (which holds the Cloudflare token) runs every
3 hours. It checks out this repo, downloads the latest CPCB readings from
data.gov.in (`scripts/fetch.py`), builds the pages (`scripts/build.py`),
publishes them to Cloudflare Pages and pings IndexNow. A rolling 8-day history
of city AQI is kept in the Actions cache for the trend chart.

**Data:** CPCB monitoring stations via the OpenAQ API (`scripts/openaq.py`, needs `OPENAQ_API_KEY`; data.gov.in refuses GitHub's servers). `scripts/fetch.py` (data.gov.in, Government Open Data License – India) is kept as a fallback for runs from India.

## Settings (`config.json`)

| Key | What it does |
| --- | --- |
| `DATA_GOV_IN_KEY` | Your own free data.gov.in API key (optional; faster). Without it the public sample key is used, 10 rows per request. |
| `REFERRALS` | Affiliate links; each page shows one, rotating. |
| `UPI_ID`, `UPI_NAME` | "Tip via UPI" button. |
| `INDEXNOW_KEY` | IndexNow key file published at the site root. |
| `GOOGLE_SITE_VERIFICATION` | Code from Google Search Console's HTML-tag method. |

## Local build

```
python scripts/build.py tests/fixture.json site
python -m unittest discover -s tests
```

`assets/` is copied to the site root (favicon, share images per AQI level).

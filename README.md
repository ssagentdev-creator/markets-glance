# Markets glance

iPhone-friendly page: Nasdaq Composite, Gold (COMEX), Shanghai Composite, Bitcoin, Nifty 50 —
price, 1D / 1W / 1M change, 1W or 1M chart (touch to scrub), 52-week range.

- `scripts/fetch_markets.py` pulls Yahoo Finance data (stdlib only) into `site/data.json`.
- `.github/workflows/markets.yml` runs it every ~15 min and deploys `site/` to GitHub Pages.
  Only the `site/` folder is published.
- Bitcoin updates live in the browser every 30 s from Coinbase.

One-time setup: repo **Settings → Pages → Source: GitHub Actions**, then run the workflow once
from the Actions tab. On iPhone, open the Pages URL in Safari → Share → Add to Home Screen.

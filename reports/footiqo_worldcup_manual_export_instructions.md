# Footiqo World Cup manual export fallback

Use this only when the public page cannot be parsed cleanly without login, captcha, paywall, Cloudflare, or anti-bot bypass.

1. Open the public Footiqo site in a normal browser:
   - `https://www.footiqo.com/`
   - If search is available, search for `World Cup 2026` or `FIFA World Cup`.
2. Select football, international/world, and the World Cup / World Cup 2026 competition.
3. Open the Odds tab or the 1X2/Match Winner market view.
4. If an export button exists, use Export CSV or Export Excel. Do not log in and do not bypass captcha/paywall/anti-bot controls.
5. Save the exported file exactly here:
   - `data/raw/odds/international/manual_exports/footiqo_worldcup_export.csv`
6. Then run:
   - `.venv\Scripts\python.exe scripts\odds\build_international_odds_feature_store.py --competition-scope international`

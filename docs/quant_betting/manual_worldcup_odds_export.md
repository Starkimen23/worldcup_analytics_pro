# Manual World Cup Odds Export

Use this path when a public site allows browser export but does not expose a
stable CSV/XLSX/JSON link.

1. Open the public source in a browser.
2. Filter to FIFA World Cup, World Cup qualifiers, or international/national-team matches.
3. Export CSV/XLSX from the UI if the site provides an export control.
4. Do not bypass login, paywalls, captcha, Cloudflare, or anti-bot controls.
5. Save the file in:
   `data/raw/odds/international/manual_exports/`
6. Validate:

```powershell
.\.venv\Scripts\python.exe scripts\odds\validate_worldcup_manual_odds.py
```

7. Build the canonical store:

```powershell
.\.venv\Scripts\python.exe scripts\odds\build_international_odds_feature_store.py --competition-scope international
```

Use `data/templates/worldcup_odds_manual_template.csv` or
`data/templates/worldcup_odds_manual_template.xlsx` as the expected column guide.

Required fields for usable 1X2 odds:

- `match_date`
- `competition`
- `home_team`
- `away_team`
- `bookmaker`
- `market`
- `odds_home`
- `odds_draw`
- `odds_away`

Opening/closing odds and timestamps are strongly preferred for CLV. Without
settled results, reports must remain diagnostic-only and candidate-only.

"""Ingest men's international results for the v4 as-of pipeline.

Default source is a local World Cup-only seed because it is already present in
the repo and safe. A complete international source can be supplied later without
changing production v3.1.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import pandas as pd
import requests

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import (  # noqa: E402
    DEFAULT_ENCODING,
    DIAGNOSTICS_V4_DIR,
    PROCESSED_V4_DIR,
    PROJECT_ROOT,
    classify_match_importance,
    ensure_v4_dirs,
    now_utc,
    normalize_team,
    rel,
    write_csv,
    write_metadata,
)

OUTPUT_PATH = PROCESSED_V4_DIR / "international_matches_clean.csv"
MARTJ42_RESULTS_URL = "https://raw.githubusercontent.com/martj42/international_results/master/results.csv"
FACT_MATCHES_PATH = PROJECT_ROOT / "data" / "processed" / "canonical" / "fact_matches.csv"
LIVE_WORLDCUP_OPEN_RESULTS_PATH = PROJECT_ROOT / "data" / "processed" / "live" / "live_worldcup_open_results.csv"
CHANGE_AUDIT_PATH = DIAGNOSTICS_V4_DIR / "international_results_change_audit.csv"


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest v4 international results safely.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--source", default="local_worldcup_seed", choices=["local_worldcup_seed", "local_file", "martj42_github"])
    parser.add_argument("--source-path", help="Local CSV path when --source=local_file.")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    ensure_v4_dirs()
    if OUTPUT_PATH.exists() and not args.force and not args.dry_run:
        print(f"exists: {rel(OUTPUT_PATH)} (use --force to overwrite)")
        return

    if args.dry_run:
        print(
            {
                "dry_run": True,
                "source": args.source,
                "output": rel(OUTPUT_PATH),
                "would_download": args.source == "martj42_github",
                "source_path": args.source_path,
            }
        )
        return

    if args.source == "local_worldcup_seed":
        df = build_from_local_worldcup_seed()
        source_url = rel(FACT_MATCHES_PATH)
        notes = "World Cup-only local seed. Not complete international football; suitable for pipeline scaffolding only."
    elif args.source == "local_file":
        if not args.source_path:
            raise SystemExit("--source-path is required for --source=local_file")
        df = normalize_results(pd.read_csv(args.source_path, encoding=DEFAULT_ENCODING, low_memory=False), source="local_file")
        source_url = args.source_path
        notes = "Local external international results file supplied by operator."
    else:
        response = requests.get(MARTJ42_RESULTS_URL, timeout=30)
        response.raise_for_status()
        raw_path = PROJECT_ROOT / "data" / "raw" / "v4" / "martj42_results.csv"
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        raw_path.write_text(response.text, encoding=DEFAULT_ENCODING)
        df = normalize_results(pd.read_csv(raw_path, encoding=DEFAULT_ENCODING, low_memory=False), source="martj42_github")
        source_url = MARTJ42_RESULTS_URL
        notes = "Complete martj42 international_results source; verify latest license/source before production."

    df = append_live_worldcup_results(df)
    existing_results = read_existing_results()
    validate_clean_matches(df)
    audit = audit_existing_result_changes(existing_results, df, source=args.source)
    if not audit.empty:
        append_change_audit(audit, CHANGE_AUDIT_PATH)
    df = preserve_existing_updated_at(df, existing_results)
    if output_matches_existing(df, OUTPUT_PATH):
        print(f"no changes: {rel(OUTPUT_PATH)} rows={len(df)}")
        return
    write_csv(df, OUTPUT_PATH)
    write_metadata(
        dataset="international_matches_clean",
        output_path=OUTPUT_PATH,
        source=args.source,
        source_url=source_url,
        dry_run=False,
        rows=len(df),
        notes=notes,
        extra={"force": args.force, "change_audit_rows": len(audit), "change_audit_path": rel(CHANGE_AUDIT_PATH)},
    )


def build_from_local_worldcup_seed() -> pd.DataFrame:
    if not FACT_MATCHES_PATH.exists():
        raise FileNotFoundError(f"Missing local seed: {FACT_MATCHES_PATH}")
    fact = pd.read_csv(FACT_MATCHES_PATH, encoding=DEFAULT_ENCODING, low_memory=False)
    df = pd.DataFrame(
        {
            "match_date": fact["match_date"],
            "home_team": fact["home_team_name"],
            "away_team": fact["away_team_name"],
            "home_score": fact["home_team_score"],
            "away_score": fact["away_team_score"],
            "tournament": fact["tournament_name"],
            "neutral": pd.NA,
            "country": fact.get("country_name", pd.Series([pd.NA] * len(fact))),
            "city": fact.get("city_name", pd.Series([pd.NA] * len(fact))),
            "source": "local_worldcup_canonical_seed",
        }
    )
    return normalize_results(df, source="local_worldcup_seed")


def normalize_results(raw: pd.DataFrame, source: str) -> pd.DataFrame:
    rename_map = {
        "date": "match_date",
        "home_team": "home_team",
        "away_team": "away_team",
        "home_score": "home_score",
        "away_score": "away_score",
        "tournament": "tournament",
        "neutral": "neutral",
        "country": "country",
        "city": "city",
    }
    safe_renames = {
        key: value
        for key, value in rename_map.items()
        if key in raw.columns and (key == value or value not in raw.columns)
    }
    df = raw.rename(columns=safe_renames).copy()
    required = ["match_date", "home_team", "away_team", "home_score", "away_score", "tournament", "neutral", "country", "city"]
    for column in required:
        if column not in df.columns:
            df[column] = pd.NA
    df["match_date"] = pd.to_datetime(df["match_date"], errors="coerce").dt.date.astype(str)
    df["home_score"] = pd.to_numeric(df["home_score"], errors="coerce").astype("Int64")
    df["away_score"] = pd.to_numeric(df["away_score"], errors="coerce").astype("Int64")
    df = df.dropna(subset=["match_date", "home_team", "away_team", "home_score", "away_score"]).copy()
    if "source" in df.columns:
        df["source"] = df["source"].fillna(source)
    else:
        df["source"] = source
    df["match_importance"] = df["tournament"].map(classify_match_importance)
    df["is_friendly"] = df["match_importance"].eq("friendly")
    df["is_qualifier"] = df["match_importance"].eq("qualifier")
    df["is_major_tournament"] = df["match_importance"].eq("major_tournament")
    df["team_name_normalized_home"] = df["home_team"].map(normalize_team)
    df["team_name_normalized_away"] = df["away_team"].map(normalize_team)
    df["competition"] = df["tournament"]
    df["date"] = df["match_date"]
    df["is_neutral"] = df["neutral"]
    df["venue"] = build_venue(df)
    base_match_id = (
        df["match_date"].astype(str)
        + "|"
        + df["team_name_normalized_home"].astype(str)
        + "|"
        + df["team_name_normalized_away"].astype(str)
        + "|"
        + df["tournament"].fillna("").astype(str).map(normalize_team)
        + "|"
        + df["venue"].fillna("").astype(str).map(normalize_team)
    )
    df["_base_match_id"] = base_match_id
    df["_match_id_ordinal"] = df.groupby("_base_match_id", sort=False).cumcount() + 1
    df["match_id"] = df["_base_match_id"] + "|" + df["_match_id_ordinal"].astype(str)
    df["match_key"] = (
        df["match_date"].astype(str)
        + "|"
        + df["team_name_normalized_home"].astype(str)
        + "|"
        + df["team_name_normalized_away"].astype(str)
        + "|"
        + df["home_score"].astype(str)
        + "|"
        + df["away_score"].astype(str)
    )
    if "updated_at" in df.columns:
        df["updated_at"] = df["updated_at"].fillna(now_utc())
    else:
        df["updated_at"] = now_utc()
    df = df.drop_duplicates("match_key").sort_values(["match_date", "home_team", "away_team"]).reset_index(drop=True)
    return df[
        [
            "match_id",
            "date",
            "match_date",
            "home_team",
            "away_team",
            "home_score",
            "away_score",
            "competition",
            "tournament",
            "is_neutral",
            "neutral",
            "venue",
            "country",
            "city",
            "source",
            "updated_at",
            "match_importance",
            "is_friendly",
            "is_qualifier",
            "is_major_tournament",
            "team_name_normalized_home",
            "team_name_normalized_away",
            "match_key",
        ]
    ]


def build_venue(df: pd.DataFrame) -> pd.Series:
    country = df["country"].fillna("").astype(str).str.strip()
    city = df["city"].fillna("").astype(str).str.strip()
    venue = city.where(city.ne(""), country)
    with_country = city.ne("") & country.ne("")
    venue.loc[with_country] = city.loc[with_country] + ", " + country.loc[with_country]
    return venue.replace("", pd.NA)


def append_live_worldcup_results(df: pd.DataFrame) -> pd.DataFrame:
    """Append current WC2026 open-data scores when available."""
    if not LIVE_WORLDCUP_OPEN_RESULTS_PATH.exists() or LIVE_WORLDCUP_OPEN_RESULTS_PATH.stat().st_size == 0:
        return df
    live = pd.read_csv(LIVE_WORLDCUP_OPEN_RESULTS_PATH, encoding=DEFAULT_ENCODING, low_memory=False)
    if live.empty:
        return df
    required = {"match_date", "home_team", "away_team", "home_score", "away_score"}
    if not required.issubset(live.columns):
        return df
    live_raw = pd.DataFrame(
        {
            "match_date": live["match_date"],
            "home_team": live["home_team"],
            "away_team": live["away_team"],
            "home_score": live["home_score"],
            "away_score": live["away_score"],
            "tournament": live.get("tournament", pd.Series(["FIFA World Cup"] * len(live))),
            "neutral": True,
            "country": pd.NA,
            "city": pd.NA,
        }
    )
    live_clean = normalize_results(live_raw, source="wikipedia_wc2026_open_results")
    combined = pd.concat([df, live_clean], ignore_index=True)
    return combined.drop_duplicates("match_key", keep="last").sort_values(["match_date", "home_team", "away_team"]).reset_index(drop=True)


def validate_clean_matches(df: pd.DataFrame) -> None:
    required_columns = (
        "match_id",
        "date",
        "match_date",
        "home_team",
        "away_team",
        "home_score",
        "away_score",
        "competition",
        "is_neutral",
        "venue",
        "source",
        "updated_at",
    )
    missing = [column for column in required_columns if column not in df.columns]
    if missing:
        raise ValueError(f"Missing columns: {missing}")
    if df["match_id"].duplicated().any():
        duplicated = df.loc[df["match_id"].duplicated(), "match_id"].head(5).tolist()
        raise ValueError(f"Duplicate match_id values detected: {duplicated}")
    if df["match_key"].duplicated().any():
        raise ValueError("Duplicate match_key values detected.")
    dates = pd.to_datetime(df["match_date"], errors="coerce")
    if dates.isna().any():
        raise ValueError("Invalid match_date values detected.")
    tomorrow = pd.Timestamp.now(tz="UTC").normalize().tz_localize(None) + pd.Timedelta(days=1)
    if (dates >= tomorrow).any():
        examples = df.loc[dates >= tomorrow, ["match_date", "home_team", "away_team"]].head(5).to_dict("records")
        raise ValueError(f"Future dated finalized results detected: {examples}")
    if (pd.to_numeric(df["home_score"], errors="coerce") < 0).any() or (pd.to_numeric(df["away_score"], errors="coerce") < 0).any():
        raise ValueError("Negative scores detected.")
    if pd.to_numeric(df["home_score"], errors="coerce").isna().any() or pd.to_numeric(df["away_score"], errors="coerce").isna().any():
        raise ValueError("Null scores detected in finalized results.")
    if df["team_name_normalized_home"].astype(str).str.strip().eq("").any() or df["team_name_normalized_away"].astype(str).str.strip().eq("").any():
        raise ValueError("Blank normalized team names detected.")
    same_team = df["team_name_normalized_home"].eq(df["team_name_normalized_away"])
    if same_team.any():
        examples = df.loc[same_team, ["match_date", "home_team", "away_team"]].head(5).to_dict("records")
        raise ValueError(f"Matches with identical normalized teams detected: {examples}")


def read_existing_results() -> pd.DataFrame:
    if not OUTPUT_PATH.exists() or OUTPUT_PATH.stat().st_size == 0:
        return pd.DataFrame()
    return pd.read_csv(OUTPUT_PATH, encoding=DEFAULT_ENCODING, low_memory=False)


def preserve_existing_updated_at(new: pd.DataFrame, existing: pd.DataFrame) -> pd.DataFrame:
    if existing.empty or "updated_at" not in existing.columns or "match_key" not in existing.columns:
        return new
    updated = new.copy()
    existing_updated_at = existing.drop_duplicates("match_key", keep="last").set_index("match_key")["updated_at"].to_dict()
    same_match_key = updated["match_key"].astype(str).map(existing_updated_at)
    updated["updated_at"] = same_match_key.fillna(updated["updated_at"])
    return updated


def output_matches_existing(df: pd.DataFrame, path: Path) -> bool:
    if not path.exists() or path.stat().st_size == 0:
        return False
    existing = path.read_text(encoding=DEFAULT_ENCODING).replace("\r\n", "\n")
    candidate = df.to_csv(index=False).replace("\r\n", "\n")
    return existing == candidate


def audit_existing_result_changes(existing: pd.DataFrame, new: pd.DataFrame, source: str) -> pd.DataFrame:
    if existing.empty or "match_id" not in existing.columns or "match_id" not in new.columns:
        return pd.DataFrame()
    existing_by_id = existing.drop_duplicates("match_id", keep="last").set_index("match_id")
    new_by_id = new.drop_duplicates("match_id", keep="last").set_index("match_id")
    common_ids = sorted(set(existing_by_id.index).intersection(new_by_id.index))
    rows: list[dict[str, Any]] = []
    audited_fields = ["home_score", "away_score", "home_team", "away_team", "competition", "is_neutral", "venue"]
    detected_at = now_utc()
    for match_id in common_ids:
        old = existing_by_id.loc[match_id]
        updated = new_by_id.loc[match_id]
        changed_fields = [
            field
            for field in audited_fields
            if normalize_audit_value(old.get(field)) != normalize_audit_value(updated.get(field))
        ]
        if not changed_fields:
            continue
        rows.append(
            {
                "detected_at": detected_at,
                "source": source,
                "match_id": match_id,
                "match_date": updated.get("match_date"),
                "home_team": updated.get("home_team"),
                "away_team": updated.get("away_team"),
                "changed_fields": ",".join(changed_fields),
                "old_home_score": old.get("home_score"),
                "old_away_score": old.get("away_score"),
                "new_home_score": updated.get("home_score"),
                "new_away_score": updated.get("away_score"),
                "old_match_key": old.get("match_key"),
                "new_match_key": updated.get("match_key"),
            }
        )
    return pd.DataFrame(rows)


def append_change_audit(audit: pd.DataFrame, path: Path) -> None:
    existing = pd.read_csv(path, encoding=DEFAULT_ENCODING, low_memory=False) if path.exists() else pd.DataFrame()
    combined = pd.concat([existing, audit], ignore_index=True)
    write_csv(combined, path)


def normalize_audit_value(value: Any) -> str:
    if value is None or pd.isna(value):
        return ""
    return str(value).strip()


if __name__ == "__main__":
    main()

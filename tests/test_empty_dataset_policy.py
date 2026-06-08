import pandas as pd

from src.data_quality import find_empty_csv_datasets, remove_empty_csv_datasets
from src.enrichment_features.market_value_features import save_market_value_features
from src.enrichment_features.xg_features import save_xg_features


def test_empty_csv_detection_and_removal(tmp_path) -> None:
    empty = tmp_path / "empty.csv"
    empty.write_text("team_name,recent_xg_score\n", encoding="utf-8")
    non_empty = tmp_path / "non_empty.csv"
    non_empty.write_text("team_name,recent_xg_score\nFrance,99\n", encoding="utf-8")

    detected = find_empty_csv_datasets(tmp_path)
    removed = remove_empty_csv_datasets(tmp_path)

    assert [row.path for row in detected] == [empty]
    assert [row.path for row in removed] == [empty]
    assert not empty.exists()
    assert non_empty.exists()


def test_enrichment_savers_delete_empty_outputs(tmp_path) -> None:
    xg_output = tmp_path / "xg.csv"
    market_output = tmp_path / "market.csv"
    xg_output.write_text("team_name,recent_xg_score\n", encoding="utf-8")
    market_output.write_text("team_name,market_value_score\n", encoding="utf-8")

    save_xg_features(pd.DataFrame(), xg_output)
    save_market_value_features(pd.DataFrame(), market_output)

    assert not xg_output.exists()
    assert not market_output.exists()

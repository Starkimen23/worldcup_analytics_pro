from pathlib import Path

from src.artifact_manifest import MANIFEST_SCHEMA_VERSION, generate_artifact_manifest


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_manifest_contains_versions_hashes_and_data_asof() -> None:
    manifest = generate_artifact_manifest(
        PROJECT_ROOT,
        model_version="v4_1_weighted_softmax_elo_form",
    )
    assert manifest["schema_version"] == MANIFEST_SCHEMA_VERSION
    assert manifest["data_as_of"]
    assert manifest["feature_store_hash"]
    assert manifest["elo_hash"]
    assert manifest["form_hash"]
    assert "cutoff_validation" in manifest


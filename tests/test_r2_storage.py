from __future__ import annotations

import hashlib
from types import SimpleNamespace

import pytest

from backend.storage.r2_client import R2Config, load_r2_config
from backend.services import runtime_artifact_loader
from backend.storage.storage_service import (
    StorageError,
    StorageService,
    normalize_object_key,
    upsert_data_catalog,
)


def test_r2_config_builds_cloudflare_endpoint(monkeypatch) -> None:
    monkeypatch.setenv("R2_ACCOUNT_ID", "abc123")
    monkeypatch.setenv("R2_ACCESS_KEY_ID", "access")
    monkeypatch.setenv("R2_SECRET_ACCESS_KEY", "secret")
    monkeypatch.setenv("R2_BUCKET_DATA", "draft-data")
    monkeypatch.setenv("R2_BUCKET_ASSETS", "draft-assets")
    config = load_r2_config()
    assert config is not None
    assert config.endpoint_url == "https://abc123.r2.cloudflarestorage.com"
    assert config.bucket_name("data") == "draft-data"


def test_r2_config_accepts_single_bucket_and_endpoint_override(monkeypatch) -> None:
    monkeypatch.setenv("R2_ACCOUNT_ID", "abc123")
    monkeypatch.setenv("R2_ACCESS_KEY_ID", "access")
    monkeypatch.setenv("R2_SECRET_ACCESS_KEY", "secret")
    monkeypatch.setenv("R2_BUCKET_NAME", "draft-artifacts")
    monkeypatch.setenv("R2_ENDPOINT_URL", "https://custom.example.com")
    monkeypatch.delenv("R2_BUCKET_DATA", raising=False)
    monkeypatch.delenv("R2_BUCKET_ASSETS", raising=False)

    config = load_r2_config()

    assert config is not None
    assert config.endpoint_url == "https://custom.example.com"
    assert config.bucket_name("data") == "draft-artifacts"
    assert config.bucket_name("assets") == "draft-artifacts"


def test_runtime_artifact_loader_auto_downloads_when_r2_is_configured(monkeypatch) -> None:
    monkeypatch.setenv("R2_ACCOUNT_ID", "abc123")
    monkeypatch.setenv("R2_ACCESS_KEY_ID", "access")
    monkeypatch.setenv("R2_SECRET_ACCESS_KEY", "secret")
    monkeypatch.setenv("R2_BUCKET_NAME", "draft-artifacts")
    monkeypatch.delenv("ARTIFACT_STORAGE_MODE", raising=False)
    monkeypatch.delenv("R2_ARTIFACT_AUTO_DOWNLOAD", raising=False)

    assert runtime_artifact_loader.should_download_from_r2() is True

    monkeypatch.setenv("ARTIFACT_STORAGE_MODE", "local")
    assert runtime_artifact_loader.should_download_from_r2() is False


def test_storage_service_uses_local_fallback_and_checksum(tmp_path, monkeypatch) -> None:
    for name in (
        "R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY",
        "R2_BUCKET_DATA", "R2_BUCKET_ASSETS",
    ):
        monkeypatch.delenv(name, raising=False)
    source = tmp_path / "source.csv"
    source.write_bytes(b"team,rating\nMexico,1700\n")
    service = StorageService(local_root=tmp_path / "objects")
    stored = service.upload_file(
        source,
        logical_bucket="data",
        object_key="wc2026/snapshots/test.csv",
    )
    assert stored.storage_provider == "local"
    assert stored.checksum == hashlib.sha256(source.read_bytes()).hexdigest()
    assert service.read_bytes(
        logical_bucket="data", object_key="wc2026/snapshots/test.csv"
    ) == source.read_bytes()

    output = service.download_file(
        tmp_path / "download.csv",
        logical_bucket="data",
        object_key="wc2026/snapshots/test.csv",
    )
    assert output.read_bytes() == source.read_bytes()


def test_object_key_rejects_traversal() -> None:
    with pytest.raises(StorageError):
        normalize_object_key("../secret.txt")


def test_data_catalog_is_upserted() -> None:
    captured = {}

    class Query:
        def upsert(self, payload, on_conflict):
            captured.update(payload)
            assert on_conflict == "dataset_key"
            return self

        def execute(self):
            return SimpleNamespace(data=[captured])

    class Client:
        def table(self, name):
            assert name == "data_catalog"
            return Query()

    from backend.storage.storage_service import StoredObject

    result = upsert_data_catalog(
        dataset_key="wc2026_snapshot",
        stored=StoredObject("r2", "draft-data", "wc2026/snapshot.csv", "abc", 12),
        format="csv",
        version="v1",
        client=Client(),
    )
    assert result["checksum"] == "abc"
    assert result["metadata"]["size_bytes"] == 12

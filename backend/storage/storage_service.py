"""Storage facade with Cloudflare R2 and an explicit local fallback."""

from __future__ import annotations

import hashlib
import mimetypes
import os
import shutil
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from backend.db.supabase_client import get_supabase_admin_client
from backend.storage.r2_client import R2Config, create_r2_client, load_r2_config


class StorageError(RuntimeError):
    """Raised when a storage operation cannot complete safely."""


@dataclass(frozen=True)
class StoredObject:
    storage_provider: str
    bucket: str
    object_key: str
    checksum: str | None = None
    size: int | None = None


def normalize_object_key(object_key: str) -> str:
    """Return a portable object key and reject traversal/absolute paths."""
    value = str(object_key or "").strip().replace("\\", "/")
    path = PurePosixPath(value)
    if not value or value.startswith("/") or ".." in path.parts or ":" in value:
        raise StorageError("Object key must be a safe relative POSIX path.")
    return str(path)


def sha256_file(path: str | Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


class StorageService:
    """Read and write private objects through R2 or a local fallback root."""

    def __init__(
        self,
        *,
        r2_config: R2Config | None = None,
        r2_client: Any | None = None,
        local_root: str | Path | None = None,
    ) -> None:
        self.r2_config = r2_config if r2_config is not None else load_r2_config(required=False)
        self.r2_client = r2_client
        self.local_root = Path(
            local_root or os.getenv("LOCAL_STORAGE_ROOT", "data/storage")
        ).resolve()

    @property
    def uses_r2(self) -> bool:
        return self.r2_config is not None

    def upload_file(
        self,
        source: str | Path,
        *,
        logical_bucket: str,
        object_key: str,
    ) -> StoredObject:
        source_path = Path(source).resolve()
        if not source_path.is_file():
            raise StorageError(f"Source file does not exist: {source_path}")
        key = normalize_object_key(object_key)
        checksum = sha256_file(source_path)
        if self.r2_config:
            client = self.r2_client or create_r2_client(self.r2_config)
            bucket = self.r2_config.bucket_name(logical_bucket)
            content_type = mimetypes.guess_type(source_path.name)[0] or "application/octet-stream"
            with source_path.open("rb") as handle:
                client.upload_fileobj(
                    handle,
                    bucket,
                    key,
                    ExtraArgs={"ContentType": content_type, "Metadata": {"sha256": checksum}},
                )
            return StoredObject("r2", bucket, key, checksum, source_path.stat().st_size)

        destination = self._local_path(logical_bucket, key)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_path, destination)
        return StoredObject("local", logical_bucket, key, checksum, source_path.stat().st_size)

    def download_file(
        self,
        destination: str | Path,
        *,
        logical_bucket: str,
        object_key: str,
    ) -> Path:
        key = normalize_object_key(object_key)
        destination_path = Path(destination).resolve()
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        if self.r2_config:
            client = self.r2_client or create_r2_client(self.r2_config)
            bucket = self.r2_config.bucket_name(logical_bucket)
            with destination_path.open("wb") as handle:
                client.download_fileobj(bucket, key, handle)
            return destination_path

        source = self._local_path(logical_bucket, key)
        if not source.is_file():
            raise StorageError(f"Object is not available in local fallback: {key}")
        shutil.copyfile(source, destination_path)
        return destination_path

    def read_bytes(self, *, logical_bucket: str, object_key: str) -> bytes:
        key = normalize_object_key(object_key)
        if self.r2_config:
            client = self.r2_client or create_r2_client(self.r2_config)
            response = client.get_object(
                Bucket=self.r2_config.bucket_name(logical_bucket),
                Key=key,
            )
            return response["Body"].read()
        return self._local_path(logical_bucket, key).read_bytes()

    def delete(self, *, logical_bucket: str, object_key: str) -> None:
        key = normalize_object_key(object_key)
        if self.r2_config:
            client = self.r2_client or create_r2_client(self.r2_config)
            client.delete_object(
                Bucket=self.r2_config.bucket_name(logical_bucket),
                Key=key,
            )
            return
        self._local_path(logical_bucket, key).unlink(missing_ok=True)

    def _local_path(self, logical_bucket: str, object_key: str) -> Path:
        bucket = str(logical_bucket or "").strip().lower()
        if bucket not in {"data", "assets"}:
            raise StorageError("Logical bucket must be 'data' or 'assets'.")
        destination = (self.local_root / bucket / object_key).resolve()
        expected_root = (self.local_root / bucket).resolve()
        if destination != expected_root and expected_root not in destination.parents:
            raise StorageError("Resolved object path escaped the local storage root.")
        return destination


def upsert_data_catalog(
    *,
    dataset_key: str,
    stored: StoredObject,
    format: str | None = None,
    version: str | None = None,
    row_count: int | None = None,
    metadata: dict[str, Any] | None = None,
    client: Any | None = None,
) -> dict[str, Any]:
    """Record object metadata in Supabase; object bytes remain outside Postgres."""
    row = {
        "dataset_key": str(dataset_key).strip(),
        "storage_provider": stored.storage_provider,
        "bucket": stored.bucket,
        "object_key": stored.object_key,
        "format": format or None,
        "version": version or None,
        "checksum": stored.checksum,
        "row_count": row_count,
        "metadata": {**(metadata or {}), "size_bytes": stored.size},
    }
    if not row["dataset_key"]:
        raise StorageError("dataset_key is required.")
    client = client or get_supabase_admin_client()
    response = client.table("data_catalog").upsert(row, on_conflict="dataset_key").execute()
    rows = list(response.data or [])
    return dict(rows[0]) if rows else row


def get_data_catalog_entry(dataset_key: str, *, client: Any | None = None) -> dict[str, Any] | None:
    client = client or get_supabase_admin_client()
    response = (
        client.table("data_catalog")
        .select("*")
        .eq("dataset_key", str(dataset_key).strip())
        .limit(1)
        .execute()
    )
    rows = list(response.data or [])
    return dict(rows[0]) if rows else None

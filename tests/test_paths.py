from pathlib import Path

from src.paths import (
    DATA_DIR,
    EXTERNAL_DATA_DIR,
    PROCESSED_DATA_DIR,
    PROJECT_ROOT,
    RATINGS_DATA_DIR,
    RAW_DATA_DIR,
    REPORTS_DIR,
    ensure_directories,
)


def test_project_root_exists() -> None:
    assert PROJECT_ROOT.exists()
    assert PROJECT_ROOT.is_dir()


def test_main_paths_are_path_instances() -> None:
    for path in (
        PROJECT_ROOT,
        DATA_DIR,
        RAW_DATA_DIR,
        PROCESSED_DATA_DIR,
        EXTERNAL_DATA_DIR,
        RATINGS_DATA_DIR,
        REPORTS_DIR,
    ):
        assert isinstance(path, Path)


def test_ensure_directories_creates_expected_directories() -> None:
    ensure_directories()

    for path in (
        DATA_DIR,
        RAW_DATA_DIR,
        PROCESSED_DATA_DIR,
        EXTERNAL_DATA_DIR,
        RATINGS_DATA_DIR,
        REPORTS_DIR,
    ):
        assert path.exists()
        assert path.is_dir()

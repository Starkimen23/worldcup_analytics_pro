import pytest

from src.data_loader import (
    list_available_raw_files,
    list_missing_raw_files,
    load_csv,
)


def test_list_available_raw_files_returns_list() -> None:
    assert isinstance(list_available_raw_files(), list)


def test_list_missing_raw_files_returns_list() -> None:
    assert isinstance(list_missing_raw_files(), list)


def test_load_csv_raises_file_not_found_for_missing_file() -> None:
    with pytest.raises(FileNotFoundError):
        load_csv("__missing_file_for_test__.csv")

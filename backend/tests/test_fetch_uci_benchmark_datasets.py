import zipfile

import pytest

from experiments.fetch_uci_benchmark_datasets import (
    DATASETS,
    _safe_extract,
)


def test_dataset_catalog_has_ten_cited_official_sources():
    assert len(DATASETS) == 10
    assert len({dataset["id"] for dataset in DATASETS}) == 10

    for dataset in DATASETS:
        assert dataset["source_url"].startswith(
            f"https://archive.ics.uci.edu/static/public/{dataset['id']}/"
        )
        assert dataset["repository_url"].startswith(
            f"https://archive.ics.uci.edu/dataset/{dataset['id']}/"
        )
        assert dataset["doi"]
        assert dataset["citation"]
        assert dataset["kind"]


def test_safe_extract_rejects_parent_directory_members(tmp_path):
    archive_path = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("../outside.txt", "not allowed")

    with pytest.raises(ValueError, match="Unsafe archive member path"):
        _safe_extract(archive_path, tmp_path / "extracted")

    assert not (tmp_path / "outside.txt").exists()


def test_safe_extract_keeps_files_inside_destination(tmp_path):
    archive_path = tmp_path / "safe.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("source/data.csv", "x,y\n1,2\n")

    extracted = _safe_extract(archive_path, tmp_path / "extracted")

    assert extracted == ["source/data.csv"]
    assert (tmp_path / "extracted" / "source" / "data.csv").read_text() == "x,y\n1,2\n"


def test_safe_extract_does_not_overwrite_existing_files(tmp_path):
    archive_path = tmp_path / "source.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("data.csv", "official\n")
    destination = tmp_path / "extracted"
    destination.mkdir()
    (destination / "data.csv").write_text("local edits\n")

    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        _safe_extract(archive_path, destination)

    assert (destination / "data.csv").read_text() == "local edits\n"

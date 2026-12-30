from __future__ import annotations

import dataclasses
import zipfile
from pathlib import Path

import pytest

from app.core.config import settings
from app.services.zip_extractor import ZipExtractionError, extract_zip


def _make_zip(path: Path, files: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return path


def test_extracts_source_files_and_skips_noise(tmp_path: Path) -> None:
    archive = _make_zip(
        tmp_path / "source.zip",
        {
            "project/app.py": b"print('hello')",
            "project/.env": b"SECRET=value",
            "project/.env.example": b"KEY=replace-me",
            "project/node_modules/pkg/index.js": b"ignored",
            "project/image.png": b"not source",
        },
    )

    result = extract_zip(archive, tmp_path / "extracted")

    assert result.extracted_files == (
        "project/app.py",
        "project/.env.example",
    )
    assert (tmp_path / "extracted/project/app.py").read_bytes() == b"print('hello')"
    assert not (tmp_path / "extracted/project/.env").exists()
    assert len(result.skipped_files) == 3


def test_rejects_path_traversal(tmp_path: Path) -> None:
    archive = _make_zip(tmp_path / "malicious.zip", {"../outside.txt": b"bad"})

    with pytest.raises(ZipExtractionError, match="unsafe path"):
        extract_zip(archive, tmp_path / "extracted")

    assert not (tmp_path / "outside.txt").exists()
    assert not (tmp_path / "extracted").exists()


def test_rejects_absolute_paths(tmp_path: Path) -> None:
    archive = _make_zip(tmp_path / "absolute.zip", {"/etc/passwd": b"bad"})

    with pytest.raises(ZipExtractionError, match="absolute path"):
        extract_zip(archive, tmp_path / "extracted")


def test_rejects_existing_destination(tmp_path: Path) -> None:
    archive = _make_zip(tmp_path / "source.zip", {"app.py": b"pass"})
    destination = tmp_path / "extracted"
    destination.mkdir()

    with pytest.raises(ZipExtractionError, match="already exists"):
        extract_zip(archive, destination)


def test_rejects_corrupt_archive(tmp_path: Path) -> None:
    archive = tmp_path / "broken.zip"
    archive.write_bytes(b"not a zip")

    with pytest.raises(ZipExtractionError, match="not a valid ZIP"):
        extract_zip(archive, tmp_path / "extracted")


def test_rejects_archive_with_too_many_entries(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    archive = _make_zip(
        tmp_path / "many_files.zip",
        {f"file_{i}.py": b"print('hello')" for i in range(10)},
    )

    monkeypatch.setattr(
        "app.services.zip_extractor.settings",
        dataclasses.replace(
            settings,
            max_archive_entries=5,
        ),
    )

    with pytest.raises(
        ZipExtractionError,
        match="Maximum allowed is 5",
    ):
        extract_zip(archive, tmp_path / "extracted")


def test_rejects_duplicate_archive_paths(tmp_path: Path) -> None:
    archive = tmp_path / "duplicate.zip"

    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("project/app.py", b"first")
        zf.writestr("project/app.py", b"second")

    with pytest.raises(
        ZipExtractionError,
        match="duplicate paths",
    ):
        extract_zip(archive, tmp_path / "extracted")

    assert not (tmp_path / "extracted").exists()


def test_rejects_case_insensitive_duplicate_paths(
    tmp_path: Path,
) -> None:
    archive = tmp_path / "case_duplicate.zip"

    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("project/App.py", b"first")
        zf.writestr("project/app.py", b"second")

    with pytest.raises(
        ZipExtractionError,
        match="duplicate paths",
    ):
        extract_zip(archive, tmp_path / "extracted")

    assert not (tmp_path / "extracted").exists()

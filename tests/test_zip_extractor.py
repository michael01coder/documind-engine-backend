from __future__ import annotations

import dataclasses
import stat
import struct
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


def _corrupt_member_payload(archive_path: Path, member_name: str) -> None:
    """Corrupt a stored ZIP member without changing its metadata."""
    with zipfile.ZipFile(archive_path) as archive:
        info = archive.getinfo(member_name)
        header_offset = info.header_offset

    data = bytearray(archive_path.read_bytes())

    filename_length, extra_length = struct.unpack_from(
        "<HH",
        data,
        header_offset + 26,
    )

    data_offset = header_offset + 30 + filename_length + extra_length

    # Change the first payload byte, causing a CRC validation failure.
    data[data_offset] ^= 0xFF

    archive_path.write_bytes(data)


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


def test_cleans_up_staging_after_extraction_failure(
    tmp_path: Path,
) -> None:
    archive = tmp_path / "partially_corrupted.zip"

    with zipfile.ZipFile(
        archive,
        "w",
        compression=zipfile.ZIP_STORED,
    ) as zf:
        zf.writestr("project/a.py", b"print('valid')")
        zf.writestr("project/b.py", b"print('will be corrupted')")

    _corrupt_member_payload(archive, "project/b.py")

    destination = tmp_path / "extracted"

    with pytest.raises(
        zipfile.BadZipFile,
        match="Bad CRC-32",
    ):
        extract_zip(archive, destination)

    # The partially extracted project must not be published.
    assert not destination.exists()

    # The temporary staging directory must also be removed.
    assert not list(tmp_path.glob(".extracted-extract-*"))


def test_rejects_symlink_entries(tmp_path: Path) -> None:
    archive = tmp_path / "symlink.zip"

    with zipfile.ZipFile(archive, "w") as zf:
        info = zipfile.ZipInfo("project/link.py")
        info.create_system = 3
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        zf.writestr(info, "target.py")

    with pytest.raises(ZipExtractionError, match="link or special file"):
        extract_zip(archive, tmp_path / "extracted")

    assert not (tmp_path / "extracted").exists()


def test_rejects_windows_style_path_traversal(tmp_path: Path) -> None:
    archive = _make_zip(
        tmp_path / "windows_traversal.zip",
        {r"..\outside.txt": b"bad"},
    )

    with pytest.raises(ZipExtractionError, match="unsafe path"):
        extract_zip(archive, tmp_path / "extracted")

    assert not (tmp_path / "outside.txt").exists()


def test_rejects_excessive_directory_depth(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    archive = _make_zip(
        tmp_path / "deep.zip",
        {"a/b/c/app.py": b"pass"},
    )

    monkeypatch.setattr(
        "app.services.zip_extractor.settings",
        dataclasses.replace(settings, max_directory_depth=2),
    )

    with pytest.raises(ZipExtractionError, match="directory-depth limit"):
        extract_zip(archive, tmp_path / "extracted")


def test_rejects_too_many_selected_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    archive = _make_zip(
        tmp_path / "file_count.zip",
        {
            "app.py": b"pass",
            "main.py": b"pass",
        },
    )

    monkeypatch.setattr(
        "app.services.zip_extractor.settings",
        dataclasses.replace(settings, max_file_count=1),
    )

    with pytest.raises(ZipExtractionError, match="file limit"):
        extract_zip(archive, tmp_path / "extracted")


def test_rejects_excessive_compression_ratio(tmp_path: Path) -> None:
    archive = _make_zip(
        tmp_path / "high_ratio.zip",
        {"large.py": b"A" * 100_000},
    )

    with pytest.raises(ZipExtractionError, match="Suspicious compression ratio"):
        extract_zip(archive, tmp_path / "extracted")


def test_rejects_excessive_total_extracted_size(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    archive = _make_zip(
        tmp_path / "total_size.zip",
        {"app.py": b"content"},
    )

    monkeypatch.setattr(
        "app.services.zip_extractor.settings",
        dataclasses.replace(settings, max_extracted_mb=0),
    )

    with pytest.raises(ZipExtractionError, match="extracted-size limit"):
        extract_zip(archive, tmp_path / "extracted")


def test_skips_file_exceeding_individual_size_limit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    archive = _make_zip(
        tmp_path / "single_file_limit.zip",
        {"large.py": b"content"},
    )

    monkeypatch.setattr(
        "app.services.zip_extractor.settings",
        dataclasses.replace(settings, max_single_file_mb=0),
    )

    result = extract_zip(archive, tmp_path / "extracted")

    assert result.extracted_files == ()
    assert result.skipped_files == (("large.py", "file exceeds individual size limit"),)
    assert result.extracted_bytes == 0

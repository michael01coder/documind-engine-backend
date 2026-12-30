"""Secure extraction of untrusted source-code ZIP archives."""

from __future__ import annotations

import shutil
import stat
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from app.core.config import settings

IGNORED_DIRECTORIES = {
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "env",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".tox",
    ".next",
    ".nuxt",
    "dist",
    "build",
    "coverage",
    "target",
    "bin",
    "obj",
}

IGNORED_SUFFIXES = {
    ".7z",
    ".a",
    ".apk",
    ".app",
    ".avi",
    ".bin",
    ".bmp",
    ".class",
    ".dll",
    ".dylib",
    ".exe",
    ".gif",
    ".ico",
    ".jar",
    ".jpeg",
    ".jpg",
    ".lib",
    ".mp3",
    ".mp4",
    ".o",
    ".obj",
    ".pdf",
    ".png",
    ".so",
    ".sqlite",
    ".tar",
    ".tif",
    ".tiff",
    ".war",
    ".webp",
    ".woff",
    ".woff2",
    ".zip",
}

IGNORED_FILENAMES = {
    ".ds_store",
    "thumbs.db",
    "desktop.ini",
}

ALLOWED_ENV_EXAMPLES = {".env.example", ".env.sample", ".env.template"}
SECRET_FILENAMES = {
    "id_rsa",
    "id_dsa",
    "id_ecdsa",
    "id_ed25519",
    "credentials",
    "credentials.json",
    "secrets.json",
}
SECRET_SUFFIXES = {".pem", ".key", ".p12", ".pfx", ".keystore"}


class ZipExtractionError(ValueError):
    """Raised when an archive is invalid or violates extraction limits."""


@dataclass(frozen=True)
class ZipExtractionResult:
    destination: Path
    extracted_files: tuple[str, ...]
    skipped_files: tuple[tuple[str, str], ...]
    extracted_bytes: int

    @property
    def extracted_file_count(self) -> int:
        return len(self.extracted_files)


@dataclass(frozen=True)
class _ArchiveEntry:
    info: zipfile.ZipInfo
    relative_path: Path


def _archive_relative_path(name: str) -> Path:
    """Convert a ZIP member name to a safe, platform-independent relative path."""
    if not name or "\x00" in name:
        raise ZipExtractionError("Archive contains an empty or invalid path.")

    normalized = name.replace("\\", "/")
    pure_path = PurePosixPath(normalized)
    if pure_path.is_absolute() or normalized.startswith("/"):
        raise ZipExtractionError(f"Archive contains an absolute path: {name!r}")
    if pure_path.parts and ":" in pure_path.parts[0]:
        raise ZipExtractionError(f"Archive contains a drive-qualified path: {name!r}")
    if any(part in {"", ".", ".."} for part in pure_path.parts):
        raise ZipExtractionError(f"Archive contains an unsafe path: {name!r}")

    return Path(*pure_path.parts)


def _is_symlink_or_special_file(info: zipfile.ZipInfo) -> bool:
    unix_mode = info.external_attr >> 16
    file_type = stat.S_IFMT(unix_mode)
    return file_type not in {0, stat.S_IFREG, stat.S_IFDIR}


def _skip_reason(relative_path: Path, is_directory: bool) -> str | None:
    parts = relative_path.parts
    lowered_parts = tuple(part.lower() for part in parts)

    if any(
        part in IGNORED_DIRECTORIES for part in lowered_parts[:-1] if not is_directory
    ):
        return "ignored directory"
    if is_directory and any(part in IGNORED_DIRECTORIES for part in lowered_parts):
        return "ignored directory"
    if is_directory:
        return None

    filename = relative_path.name.lower()
    suffix = relative_path.suffix.lower()

    if filename in IGNORED_FILENAMES:
        return "system metadata file"
    if filename.startswith(".env") and filename not in ALLOWED_ENV_EXAMPLES:
        return "environment file may contain secrets"
    if filename in SECRET_FILENAMES or suffix in SECRET_SUFFIXES:
        return "potential secret or private-key file"
    if suffix in IGNORED_SUFFIXES:
        return "binary or generated artifact"
    if filename.endswith(".designer.vb"):
        return "generated designer file"

    return None


def extract_zip(
    archive_path: str | Path,
    destination: str | Path,
) -> ZipExtractionResult:
    """Validate and extract a ZIP into a new destination directory.

    Extraction is staged in a temporary sibling directory. The destination is
    only created after every selected member has been written successfully.
    """
    archive = Path(archive_path)
    target = Path(destination).resolve()

    if not archive.is_file():
        raise ZipExtractionError(f"ZIP archive does not exist: {archive}")
    if archive.stat().st_size > settings.max_zip_mb * 1024 * 1024:
        raise ZipExtractionError(
            f"ZIP archive exceeds the {settings.max_zip_mb} MB upload limit."
        )
    if target.exists():
        raise ZipExtractionError(f"Destination already exists: {target}")

    target.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(
        tempfile.mkdtemp(prefix=f".{target.name}-extract-", dir=target.parent)
    )

    extracted_files: list[str] = []
    skipped_files: list[tuple[str, str]] = []
    extracted_bytes = 0

    try:
        try:
            zip_file = zipfile.ZipFile(archive)
        except (OSError, zipfile.BadZipFile) as exc:
            raise ZipExtractionError(
                "Uploaded file is not a valid ZIP archive."
            ) from exc

        with zip_file:
            entries: list[_ArchiveEntry] = []
            selected_total = 0
            selected_file_count = 0

            archive_entries = zip_file.infolist()

            # Limit all entries, including directories and ignored files.
            if len(archive_entries) > settings.max_archive_entries:
                raise ZipExtractionError(
                    f"Archive contains {len(archive_entries)} entries. "
                    f"Maximum allowed is {settings.max_archive_entries}."
                )

            # Track normalized paths to prevent duplicate archive members.
            seen_paths: set[str] = set()

            for info in archive_entries:
                relative_path = _archive_relative_path(info.filename)

                # Normalize separators and case for cross-platform comparison.
                normalized_path = relative_path.as_posix().casefold()

                if normalized_path in seen_paths:
                    raise ZipExtractionError(
                        f"Archive contains duplicate paths: {info.filename!r}"
                    )

                seen_paths.add(normalized_path)

                is_directory = info.is_dir() or info.filename.endswith(("/", "\\"))

                if info.flag_bits & 0x1:
                    raise ZipExtractionError(
                        f"Encrypted ZIP members are not supported: {info.filename!r}"
                    )
                if _is_symlink_or_special_file(info):
                    raise ZipExtractionError(
                        f"Archive contains a link or special file: {info.filename!r}"
                    )
                if len(relative_path.parts) > settings.max_directory_depth:
                    raise ZipExtractionError(
                        f"Archive exceeds the {settings.max_directory_depth}-level directory-depth limit."
                    )

                reason = _skip_reason(relative_path, is_directory)
                if reason:
                    skipped_files.append((relative_path.as_posix(), reason))
                    continue

                if is_directory:
                    entries.append(_ArchiveEntry(info, relative_path))
                    continue

                if info.file_size > settings.max_single_file_mb * 1024 * 1024:
                    skipped_files.append(
                        (relative_path.as_posix(), "file exceeds individual size limit")
                    )
                    continue

                compression_ratio = info.file_size / max(info.compress_size, 1)
                if compression_ratio > settings.max_compression_ratio:
                    raise ZipExtractionError(
                        f"Suspicious compression ratio for {info.filename!r}."
                    )

                selected_file_count += 1
                selected_total += info.file_size
                if selected_file_count > settings.max_file_count:
                    raise ZipExtractionError(
                        f"Archive exceeds the {settings.max_file_count}-file limit."
                    )
                if selected_total > settings.max_extracted_mb * 1024 * 1024:
                    raise ZipExtractionError(
                        f"Archive exceeds the {settings.max_extracted_mb} MB extracted-size limit."
                    )

                entries.append(_ArchiveEntry(info, relative_path))

            for entry in entries:
                output_path = staging.joinpath(entry.relative_path)
                resolved_output = output_path.resolve()
                if not resolved_output.is_relative_to(staging.resolve()):
                    raise ZipExtractionError(
                        f"Archive member escapes the extraction directory: {entry.info.filename!r}"
                    )

                if entry.info.is_dir() or entry.info.filename.endswith(("/", "\\")):
                    output_path.mkdir(parents=True, exist_ok=True)
                    continue

                output_path.parent.mkdir(parents=True, exist_ok=True)
                bytes_written = 0
                with (
                    zip_file.open(entry.info, "r") as source,
                    output_path.open("xb") as target_file,
                ):
                    while chunk := source.read(1024 * 1024):
                        bytes_written += len(chunk)
                        if bytes_written > entry.info.file_size:
                            raise ZipExtractionError(
                                f"Member expanded beyond its declared size: {entry.info.filename!r}"
                            )
                        target_file.write(chunk)

                if bytes_written != entry.info.file_size:
                    raise ZipExtractionError(
                        f"Member size did not match its ZIP metadata: {entry.info.filename!r}"
                    )

                extracted_bytes += bytes_written
                extracted_files.append(entry.relative_path.as_posix())

        staging.rename(target)
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise

    return ZipExtractionResult(
        destination=target,
        extracted_files=tuple(extracted_files),
        skipped_files=tuple(skipped_files),
        extracted_bytes=extracted_bytes,
    )

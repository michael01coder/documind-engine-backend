"""Unified multi-language AST integration and per-file failure isolation."""

from __future__ import annotations

import hashlib
import posixpath
from collections.abc import Iterable
from dataclasses import dataclass, replace

from app.services.ast.base import CodeSymbol, ParseResult
from app.services.ast.chunker import parse_source


@dataclass(frozen=True, slots=True)
class ParseFailure:
    """A source file that could not be parsed."""

    file_path: str
    error_type: str
    message: str


@dataclass(frozen=True, slots=True)
class ProjectParseResult:
    """Unified results from parsing a collection of source files."""

    results: tuple[ParseResult, ...]
    failures: tuple[ParseFailure, ...]

    @property
    def symbols(self) -> tuple[CodeSymbol, ...]:
        return tuple(symbol for result in self.results for symbol in result.symbols)


def _normalize_file_path(file_path: str) -> str:
    """Normalize separators and redundant path segments for stable references."""
    normalized = file_path.replace("\\", "/")
    # Preserve a leading slash while normalizing the remaining path.
    if normalized.startswith("/"):
        return "/" + posixpath.normpath(normalized).lstrip("/")
    return posixpath.normpath(normalized)


def normalize_parse_result(
    result: ParseResult,
    source: str,
    requested_path: str,
) -> ParseResult:
    """Validate and normalize parser output without changing symbol identity."""
    canonical_path = _normalize_file_path(requested_path)
    line_count = max(1, len(source.splitlines()))
    normalized_symbols: list[CodeSymbol] = []

    for symbol in result.symbols:
        if symbol.line_start < 1:
            raise ValueError(f"{symbol.symbol_name}: line_start must be at least 1")
        if symbol.line_end < symbol.line_start:
            raise ValueError(f"{symbol.symbol_name}: line_end precedes line_start")
        if symbol.line_end > line_count:
            raise ValueError(
                f"{symbol.symbol_name}: line_end {symbol.line_end} "
                f"exceeds source line count {line_count}"
            )
        if not symbol.symbol_name.strip():
            raise ValueError("Parser returned a symbol with an empty name")
        if not symbol.symbol_type.strip():
            raise ValueError(f"{symbol.symbol_name}: symbol_type cannot be empty")

        metadata = dict(symbol.metadata)
        short_name = metadata.get("name")
        if not isinstance(short_name, str) or not short_name:
            short_name = symbol.symbol_name.rsplit(".", 1)[-1]

        metadata.setdefault("name", short_name)
        metadata["qualified_name"] = symbol.symbol_name
        metadata.setdefault("node_type", None)
        metadata["source_line_count"] = line_count
        metadata["schema_version"] = 1

        normalized_symbols.append(
            replace(
                symbol,
                file_path=canonical_path,
                language=result.language,
                content_hash=hashlib.sha256(symbol.content.encode("utf-8")).hexdigest(),
                metadata=metadata,
            )
        )

    return ParseResult(
        file_path=canonical_path,
        language=result.language,
        symbols=tuple(normalized_symbols),
        has_syntax_errors=result.has_syntax_errors,
    )


def parse_sources(
    sources: Iterable[tuple[str, str]],
) -> ProjectParseResult:
    """Parse multiple language files, isolating failures to individual files.

    Each item is a (file_path, source_text) pair. Unsupported extensions and
    parser/normalization errors are recorded without stopping other files.
    """
    results: list[ParseResult] = []
    failures: list[ParseFailure] = []

    for file_path, source in sources:
        try:
            parsed = parse_source(source, file_path)
            results.append(normalize_parse_result(parsed, source, file_path))
        except Exception as exc:  # noqa: BLE001 # A single malformed file must not stop a project.
            failures.append(
                ParseFailure(
                    file_path=_normalize_file_path(file_path),
                    error_type=type(exc).__name__,
                    message=str(exc),
                )
            )

    return ProjectParseResult(
        results=tuple(results),
        failures=tuple(failures),
    )

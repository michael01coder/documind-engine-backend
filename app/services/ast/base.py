from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True, slots=True)
class CodeSymbol:
    """A syntax-aware code unit ready to be persisted as a code chunk."""

    file_path: str
    language: str
    symbol_name: str
    symbol_type: str
    line_start: int
    line_end: int
    content: str
    content_hash: str
    parent_symbol: str | None = None
    metadata: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ParseResult:
    file_path: str
    language: str
    symbols: tuple[CodeSymbol, ...]
    has_syntax_errors: bool = False


class LanguageParser(Protocol):
    language: str
    extensions: tuple[str, ...]

    def parse(self, source: str, file_path: str) -> ParseResult: ...

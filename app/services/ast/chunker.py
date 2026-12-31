from pathlib import Path

from app.services.ast.base import ParseResult
from app.services.ast.registry import registry


def parse_source(source: str, file_path: str) -> ParseResult:
    """Parse source text using the parser registered for its file extension."""
    parser = registry.get_for_path(file_path)
    return parser.parse(source, file_path)


def parse_file(file_path: str | Path) -> ParseResult:
    """Read and parse a UTF-8 source file."""
    path = Path(file_path)
    source = path.read_text(encoding="utf-8")
    return parse_source(source, path.as_posix())

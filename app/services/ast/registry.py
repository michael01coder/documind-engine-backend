from pathlib import Path

from app.services.ast.base import LanguageParser


class UnsupportedLanguageError(ValueError):
    """Raised when no parser is registered for a source file."""


class ParserRegistry:
    """Maps source extensions to language parsers."""

    def __init__(self) -> None:
        self._parsers_by_extension: dict[str, LanguageParser] = {}

    def register(self, parser: LanguageParser) -> None:
        for extension in parser.extensions:
            normalized = extension.lower()
            if not normalized.startswith("."):
                normalized = f".{normalized}"
            existing = self._parsers_by_extension.get(normalized)
            if existing is not None and existing.language != parser.language:
                raise ValueError(
                    f"Extension {normalized!r} is already registered "
                    f"for {existing.language!r}."
                )
            self._parsers_by_extension[normalized] = parser

    def get_for_path(self, file_path: str | Path) -> LanguageParser:
        extension = Path(file_path).suffix.lower()
        parser = self._parsers_by_extension.get(extension)
        if parser is None:
            raise UnsupportedLanguageError(
                f"No AST parser is registered for extension {extension or '<none>'!r}."
            )
        return parser

    def supported_extensions(self) -> tuple[str, ...]:
        return tuple(sorted(self._parsers_by_extension))


def _build_default_registry() -> ParserRegistry:
    from app.services.ast.parsers.csharp import CSharpParser
    from app.services.ast.parsers.java import JavaParser
    from app.services.ast.parsers.javascript import (
        JavaScriptParser,
        TypeScriptParser,
    )
    from app.services.ast.parsers.python import PythonParser
    from app.services.ast.parsers.vbnet import VBNetParser

    result = ParserRegistry()
    result.register(PythonParser())
    result.register(JavaScriptParser())
    result.register(TypeScriptParser())
    result.register(JavaParser())
    result.register(CSharpParser())
    result.register(VBNetParser())
    return result


registry = _build_default_registry()

import pytest

from app.services.ast.chunker import parse_source
from app.services.ast.registry import UnsupportedLanguageError


def test_parse_source_uses_file_extension():
    result = parse_source("def run():\n    return 1\n", "run.py")

    assert result.language == "python"
    assert result.symbols[0].symbol_name == "run"


def test_parse_source_rejects_unsupported_extension():
    with pytest.raises(UnsupportedLanguageError):
        parse_source("some text", "notes.txt")

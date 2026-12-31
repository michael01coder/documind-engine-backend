from pathlib import Path

import pytest

from app.services.ast.registry import (
    ParserRegistry,
    UnsupportedLanguageError,
    registry,
)


def test_python_extensions_are_registered():
    assert registry.get_for_path("src/main.py").language == "python"
    assert registry.get_for_path("src/legacy.pyw").language == "python"


def test_unknown_extension_is_rejected():
    with pytest.raises(UnsupportedLanguageError):
        registry.get_for_path("README.md")


def test_registry_normalizes_extension():
    class FakeParser:
        language = "fake"
        extensions = ("FAKE",)

        def parse(self, source: str, file_path: str):
            raise NotImplementedError

    local_registry = ParserRegistry()
    local_registry.register(FakeParser())
    assert local_registry.get_for_path(Path("example.fake")).language == "fake"


def test_registry_rejects_conflicting_extension():
    class ParserA:
        language = "a"
        extensions = (".shared",)

        def parse(self, source: str, file_path: str):
            raise NotImplementedError

    class ParserB:
        language = "b"
        extensions = (".shared",)

        def parse(self, source: str, file_path: str):
            raise NotImplementedError

    local_registry = ParserRegistry()
    local_registry.register(ParserA())
    with pytest.raises(ValueError):
        local_registry.register(ParserB())


def test_java_and_csharp_extensions_are_registered():
    assert registry.get_for_path("src/Main.java").language == "java"
    assert registry.get_for_path("src/Service.cs").language == "csharp"

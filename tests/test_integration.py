import hashlib

from app.services.ast.chunker import parse_source
from app.services.ast.integration import normalize_parse_result, parse_sources


def test_mixed_language_sources_use_one_integration_pipeline():
    sources = [
        ("src/main.py", "def run():\n    return 1\n"),
        ("src/app.js", "function start() { return true; }\n"),
        ("src/app.ts", "class Service { run(): void {} }\n"),
        ("src/Main.java", "class Main { void run() {} }\n"),
        ("src/Service.cs", "class Service { void Run() {} }\n"),
        (
            "src/Module.vb",
            "Public Class VbService\n Public Sub Run()\n End Sub\nEnd Class\n",
        ),
    ]

    result = parse_sources(sources)

    assert result.failures == ()
    assert len(result.results) == 6
    assert {item.language for item in result.results} == {
        "python",
        "javascript",
        "typescript",
        "java",
        "csharp",
        "vbnet",
    }
    assert all(item.symbols for item in result.results)
    assert all(symbol.metadata["schema_version"] == 1 for symbol in result.symbols)


def test_one_unsupported_file_does_not_stop_other_files():
    result = parse_sources(
        [
            ("src/good.py", "def run():\n    return True\n"),
            ("src/readme.txt", "not source code"),
            ("src/also_good.js", "function start() { return true; }\n"),
        ]
    )

    assert len(result.results) == 2
    assert len(result.failures) == 1
    assert result.failures[0].file_path == "src/readme.txt"
    assert result.failures[0].error_type == "UnsupportedLanguageError"


def test_paths_and_symbol_hashes_are_normalized_consistently():
    source = "def run():\n    return 1\n"
    parsed = parse_source(source, r"src\.\nested\main.py")
    normalized = normalize_parse_result(parsed, source, r"src\.\nested\main.py")

    assert normalized.file_path == "src/nested/main.py"
    assert normalized.symbols[0].file_path == normalized.file_path
    assert (
        normalized.symbols[0].content_hash
        == hashlib.sha256(normalized.symbols[0].content.encode("utf-8")).hexdigest()
    )
    assert normalized.symbols[0].metadata["qualified_name"] == "run"
    assert normalized.symbols[0].metadata["source_line_count"] == 2


def test_parse_sources_returns_empty_result_for_empty_input():
    result = parse_sources([])

    assert result.results == ()
    assert result.failures == ()
    assert result.symbols == ()

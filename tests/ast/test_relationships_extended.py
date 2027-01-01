"""Additional relationship extraction regression tests."""

from app.services.ast.relationships import extract_relationships


def test_python_calls_keep_enclosing_symbol_and_lines():
    source = (
        "class Service:\n"
        "    def run(self):\n"
        "        helper()\n"
        "        self.save(1)\n"
        "\n"
        "async def load():\n"
        "    await fetch()\n"
    )
    result = extract_relationships([("src\\service.py", source)])
    assert result.failures == ()
    calls = [r for r in result.relationships if r.kind == "calls"]
    assert [(r.source_symbol, r.target, r.line_start) for r in calls] == [
        ("Service.run", "helper", 3),
        ("Service.run", "self.save", 4),
        ("load", "fetch", 7),
    ]
    assert all(not r.resolved and r.file_path == "src/service.py" for r in calls)


def test_dynamic_python_calls_not_guessed():
    result = extract_relationships([("main.py", "def run():\n    factory()()\n")])
    calls = [r for r in result.relationships if r.kind == "calls"]
    assert [(r.target, r.source_symbol) for r in calls] == [("factory", "run")]


def test_java_and_csharp_heritage_is_unresolved_evidence():
    result = extract_relationships(
        [
            ("src/Child.java", "class Child extends Parent implements Runnable {}"),
            ("src/Child.cs", "class Child : Parent, IDisposable {}"),
        ]
    )
    assert result.failures == ()
    heritage = [r for r in result.relationships if r.kind == "inherits"]
    assert {r.language for r in heritage} == {"java", "csharp"}
    assert all(r.source_symbol == "Child" and not r.resolved for r in heritage)
    assert any("Parent" in r.target for r in heritage)


def test_existing_imports_remain_supported():
    result = extract_relationships(
        [
            ("app.js", 'import { x } from "./util.js";'),
            ("app.py", "import os\n"),
        ]
    )
    assert result.failures == ()
    assert [r.kind for r in result.relationships] == ["import", "import"]

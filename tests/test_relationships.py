from app.services.ast.relationships import extract_relationships


def test_python_imports_and_inheritance_preserve_line_references():
    source = "import os\nfrom pkg.service import Service\nclass Handler(Service):\n    pass\n"
    result = extract_relationships([("src\\handler.py", source)])
    assert result.failures == ()
    assert [(r.kind, r.target, r.line_start) for r in result.relationships] == [
        ("import", "os", 1),
        ("import", "pkg.service.Service", 2),
        ("inherits", "Service", 3),
    ]
    assert result.relationships[2].source_symbol == "Handler"
    assert all(
        r.file_path == "src/handler.py" and not r.resolved for r in result.relationships
    )


def test_python_nested_class_and_relative_imports():
    source = "from .helpers import load\nclass Outer:\n    class Inner(Parent):\n        pass\n"
    result = extract_relationships([("main.py", source)])
    assert result.failures == ()
    assert result.relationships[0].target == ".helpers.load"
    assert result.relationships[1].source_symbol == "Outer.Inner"


def test_invalid_file_does_not_interrupt_valid_files():
    result = extract_relationships(
        [
            ("broken.py", "class Bad(:"),
            ("good.py", "import json\n"),
        ]
    )
    assert len(result.failures) == 1
    assert result.failures[0].file_path == "broken.py"
    assert len(result.relationships) == 1
    assert result.relationships[0].target == "json"


def test_unsupported_extension_is_isolated():
    result = extract_relationships([("README.txt", "hello"), ("ok.py", "import os")])
    assert len(result.failures) == 1
    assert result.relationships[0].target == "os"


def test_empty_project():
    result = extract_relationships([])
    assert result.relationships == ()
    assert result.failures == ()


def test_imports_in_other_supported_languages():
    sources = [
        ("src/app.js", 'import { x } from "./utils.js";'),
        ("src/app.ts", 'import { x } from "./utils";'),
        ("src/Main.java", "import java.util.List; class Main {}"),
        ("src/Service.cs", "using System.Collections; class Service {}"),
        (
            "src/Module.vb",
            "Imports System.Collections\nPublic Class Service\nEnd Class\n",
        ),
    ]
    result = extract_relationships(sources)
    assert result.failures == ()
    assert {r.language for r in result.relationships} == {
        "javascript",
        "typescript",
        "java",
        "csharp",
        "vbnet",
    }
    assert all(r.kind == "import" and not r.resolved for r in result.relationships)

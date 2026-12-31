from app.services.ast.parsers.javascript import JavaScriptParser


def test_extracts_javascript_functions_classes_and_methods():
    source = """export function greet(name) {
    return `Hello ${name}`;
}

class UserService {
    createUser(name) {
        return name;
    }
}
"""

    result = JavaScriptParser().parse(source, "src/users.js")

    assert [(item.symbol_name, item.symbol_type) for item in result.symbols] == [
        ("greet", "function"),
        ("UserService", "class"),
        ("UserService.createUser", "method"),
    ]
    assert result.symbols[0].line_start == 1
    assert result.symbols[0].content_hash
    assert not result.has_syntax_errors


def test_extracts_named_arrow_function():
    source = "const buildUser = (name) => ({ name });\n"

    result = JavaScriptParser().parse(source, "src/factory.js")

    assert result.symbols[0].symbol_name == "buildUser"
    assert result.symbols[0].symbol_type == "function"
    assert result.symbols[0].content.startswith("(name) =>")

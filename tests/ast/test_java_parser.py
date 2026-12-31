from app.services.ast.parsers.java import JavaParser


def test_extracts_java_types_methods_and_constructor():
    source = """package example;

public class UserService {
    public UserService() {
    }

    public User findUser(String id) {
        return null;
    }
}

interface Repository {
    User find(String id);
}

enum Status {
    ACTIVE, DISABLED
}
"""

    result = JavaParser().parse(source, "src/UserService.java")

    assert [(item.symbol_name, item.symbol_type) for item in result.symbols] == [
        ("UserService", "class"),
        ("UserService.UserService", "constructor"),
        ("UserService.findUser", "method"),
        ("Repository", "interface"),
        ("Repository.find", "method"),
        ("Status", "enum"),
    ]
    assert result.symbols[0].line_start == 3
    assert result.symbols[0].content_hash
    assert not result.has_syntax_errors


def test_java_parser_reports_syntax_errors_without_crashing():
    result = JavaParser().parse("public class Broken {", "Broken.java")

    assert result.has_syntax_errors

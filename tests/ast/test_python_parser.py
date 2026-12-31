from app.services.ast.parsers.python import PythonParser


def test_extracts_classes_functions_and_methods():
    source = """class UserService:
        def create_user(self, name):
            return name

        def delete_user(self, user_id):
            return user_id


    def helper():
        return True
    """

    result = PythonParser().parse(source, "services/users.py")

    assert [(item.symbol_name, item.symbol_type) for item in result.symbols] == [
        ("UserService", "class"),
        ("UserService.create_user", "method"),
        ("UserService.delete_user", "method"),
        ("helper", "function"),
    ]
    assert result.symbols[0].line_start == 1
    assert result.symbols[0].line_end == 6
    assert result.symbols[1].line_start == 2
    assert result.symbols[1].content_hash
    assert not result.has_syntax_errors


def test_includes_decorators_in_function_chunk():
    source = """@staticmethod
    def build():
        return object()
    """

    result = PythonParser().parse(source, "factory.py")

    assert result.symbols[0].line_start == 1
    assert result.symbols[0].content.startswith("@staticmethod")


def test_reports_syntax_errors_without_crashing():
    result = PythonParser().parse("def broken(:\n    pass\n", "broken.py")

    assert result.has_syntax_errors

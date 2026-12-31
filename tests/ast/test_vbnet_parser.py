from app.services.ast.parsers.vbnet import VBNetParser


def test_extracts_vbnet_types_methods_properties_and_constructor():
    source = """Namespace Example

Public Class UserService
    Public Property Name As String

    Public Sub New()
    End Sub

    Public Function FindUser(id As String) As String
        Return Nothing
    End Function
End Class

Public Interface IRepository
    Function Find(id As String) As String
End Interface

Public Module Helpers
    Public Sub LogMessage(message As String)
    End Sub
End Module

Public Enum Status
    Active
    Disabled
End Enum

End Namespace
"""
    result = VBNetParser().parse(source, "src/UserService.vb")

    assert result.has_syntax_errors is False
    assert [(item.symbol_name, item.symbol_type) for item in result.symbols] == [
        ("Example.UserService", "class"),
        ("Example.UserService.Name", "property"),
        ("Example.UserService.UserService", "constructor"),
        ("Example.UserService.FindUser", "method"),
        ("Example.IRepository", "interface"),
        ("Example.IRepository.Find", "method"),
        ("Example.Helpers", "module"),
        ("Example.Helpers.LogMessage", "method"),
        ("Example.Status", "enum"),
        ("Example.Status.Active", "enum_member"),
        ("Example.Status.Disabled", "enum_member"),
    ]


def test_extracts_sub_and_function_declaration_kinds():
    source = """Public Class Example
    Public Sub Execute()
    End Sub

    Public Function Calculate() As Integer
        Return 42
    End Function
End Class
"""
    result = VBNetParser().parse(source, "Example.vb")
    methods = [symbol for symbol in result.symbols if symbol.symbol_type == "method"]

    assert [item.symbol_name for item in methods] == [
        "Example.Execute",
        "Example.Calculate",
    ]
    assert [item.metadata["declaration_kind"] for item in methods] == [
        "sub",
        "function",
    ]


def test_extracts_nested_classes():
    source = """Public Class Outer
    Public Class Inner
        Public Sub Execute()
        End Sub
    End Class
End Class
"""
    result = VBNetParser().parse(source, "Nested.vb")

    assert [(item.symbol_name, item.symbol_type) for item in result.symbols] == [
        ("Outer", "class"),
        ("Outer.Inner", "class"),
        ("Outer.Inner.Execute", "method"),
    ]


def test_reports_syntax_errors_without_crashing():
    source = """Public Class Broken
    Public Sub Execute()
"""
    result = VBNetParser().parse(source, "Broken.vb")
    assert result.has_syntax_errors is True


def test_generates_content_hashes():
    source = """Public Class Example
End Class
"""
    result = VBNetParser().parse(source, "Example.vb")

    assert result.symbols
    for symbol in result.symbols:
        assert len(symbol.content_hash) == 64
        assert symbol.content
        assert symbol.line_start >= 1
        assert symbol.line_end >= symbol.line_start

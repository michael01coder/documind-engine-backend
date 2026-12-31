from app.services.ast.parsers.csharp import CSharpParser


def test_extracts_csharp_types_methods_properties_and_constructor():
    source = """namespace Example;

    public class UserService
    {
        public string Name { get; set; }

        public UserService()
        {
        }

        public User FindUser(string id)
        {
            return null;
        }
    }

    public interface IRepository
    {
        User Find(string id);
    }

    public record User(string Id);

    public enum Status
    {
        Active,
        Disabled
    }
    """

    result = CSharpParser().parse(source, "src/UserService.cs")

    assert [(item.symbol_name, item.symbol_type) for item in result.symbols] == [
        ("UserService", "class"),
        ("UserService.Name", "property"),
        ("UserService.UserService", "constructor"),
        ("UserService.FindUser", "method"),
        ("IRepository", "interface"),
        ("IRepository.Find", "method"),
        ("User", "record"),
        ("Status", "enum"),
    ]
    assert result.symbols[0].line_start == 3
    assert result.symbols[0].content_hash
    assert not result.has_syntax_errors


def test_csharp_parser_reports_syntax_errors_without_crashing():
    result = CSharpParser().parse("public class Broken {", "Broken.cs")

    assert result.has_syntax_errors

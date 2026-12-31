from app.services.ast.parsers.javascript import TypeScriptParser


def test_extracts_typescript_declarations_and_members():
    source = """export interface User {
    id: string;
}

export type UserId = string;

export class UserService {
    getUser(id: string): User {
        return { id };
    }
}
"""

    result = TypeScriptParser().parse(source, "src/users.ts")

    assert [(item.symbol_name, item.symbol_type) for item in result.symbols] == [
        ("User", "interface"),
        ("UserId", "type alias"),
        ("UserService", "class"),
        ("UserService.getUser", "method"),
    ]
    assert result.language == "typescript"
    assert not result.has_syntax_errors


def test_extracts_tsx_component():
    source = "const UserCard = ({ name }: Props) => <div>{name}</div>;\n"

    result = TypeScriptParser().parse(source, "src/UserCard.tsx")

    assert result.symbols[0].symbol_name == "UserCard"
    assert result.symbols[0].symbol_type == "function"

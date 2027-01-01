"""Syntax-derived, unresolved dependencies and Python inheritance relationships.

This module records evidence; it does not claim to resolve references across files.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass

from app.services.ast.integration import ProjectParseResult, _normalize_file_path
from app.services.ast.registry import registry


@dataclass(frozen=True, slots=True)
class CodeRelationship:
    file_path: str
    language: str
    kind: str
    source_symbol: str | None
    target: str
    line_start: int
    line_end: int
    resolved: bool = False


@dataclass(frozen=True, slots=True)
class RelationshipFailure:
    file_path: str
    error_type: str
    message: str


@dataclass(frozen=True, slots=True)
class RelationshipResult:
    relationships: tuple[CodeRelationship, ...]
    failures: tuple[RelationshipFailure, ...]


def _python_relationships(source: str, path: str) -> list[CodeRelationship]:
    tree = ast.parse(source, filename=path)
    relationships: list[CodeRelationship] = []

    def emit(kind: str, target: str, node: ast.AST, owner: str | None = None) -> None:
        relationships.append(
            CodeRelationship(
                path,
                "python",
                kind,
                owner,
                target,
                node.lineno,
                getattr(node, "end_lineno", node.lineno),
            )
        )

    def expression_name(expr: ast.expr) -> str | None:
        if isinstance(expr, ast.Name):
            return expr.id
        if isinstance(expr, ast.Attribute):
            prefix = expression_name(expr.value)
            return f"{prefix}.{expr.attr}" if prefix else None
        if isinstance(expr, ast.Subscript):
            return expression_name(expr.value)
        return None

    class Visitor(ast.NodeVisitor):
        def __init__(self) -> None:
            self.scope: list[str] = []

        def visit_Import(self, node: ast.Import) -> None:
            for alias in node.names:
                emit("import", alias.name, node)

        def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
            module = "." * node.level + (node.module or "")
            for alias in node.names:
                emit("import", f"{module}.{alias.name}" if module else alias.name, node)

        def visit_Call(self, node: ast.Call) -> None:
            target = expression_name(node.func)
            if target:
                owner = ".".join(self.scope) or None
                emit("calls", target, node.func, owner)
            self.generic_visit(node)

        def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
            self.scope.append(node.name)
            self.generic_visit(node)
            self.scope.pop()

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
            self.scope.append(node.name)
            self.generic_visit(node)
            self.scope.pop()

        def visit_ClassDef(self, node: ast.ClassDef) -> None:
            owner = ".".join((*self.scope, node.name))
            for base in node.bases:
                target = expression_name(base)
                if target:
                    emit("inherits", target, base, owner)
            self.scope.append(node.name)
            self.generic_visit(node)
            self.scope.pop()

    Visitor().visit(tree)
    return relationships


# Tree-sitter syntax nodes representing module imports. These are deliberately
# limited to dependency declarations; calls and inheritance need language-specific
# semantics before they can be reported reliably.
# Only declaration forms with recognizable grammar structure are extracted.
# These are syntax references, not resolved class identities.
_TYPE_DECLARATIONS = {
    "javascript": {"class_declaration"},
    "typescript": {"class_declaration", "abstract_class_declaration"},
    "java": {"class_declaration", "interface_declaration", "record_declaration"},
    "csharp": {
        "class_declaration",
        "interface_declaration",
        "struct_declaration",
        "record_declaration",
    },
    "vbnet": {"class_block", "interface_block"},
}
_HERITAGE_NODES = {
    "javascript": {"class_heritage"},
    "typescript": {"class_heritage"},
    "java": {"superclass", "super_interfaces", "extends_interfaces"},
    "csharp": {"base_list"},
    "vbnet": {"inherits_statement", "implements_statement"},
}

_IMPORT_NODES = {
    "javascript": {"import_statement"},
    "typescript": {"import_statement"},
    "java": {"import_declaration"},
    "csharp": {"using_directive"},
    "vbnet": {"imports_statement"},
}


def _other_relationships(
    source: str, path: str, language: str
) -> list[CodeRelationship]:
    parser = registry.get_for_path(path)
    # Use each registered parser's existing Tree-sitter interface.
    # JS/TS use Pack.parser(grammar); Java/C#/VB.NET expose _get_parser().
    if language in {"javascript", "typescript"}:
        tree_parser = parser._pack.parser(parser.grammar)
    else:
        tree_parser = parser._get_parser()
    tree = tree_parser.parse(source.encode("utf-8"))
    if tree is None:
        raise RuntimeError(f"Tree-sitter could not parse {path}")
    data = source.encode("utf-8")
    relationships: list[CodeRelationship] = []

    def node_text(node) -> str:
        return data[node.start_byte : node.end_byte].decode("utf-8").strip()

    def end_line(node) -> int:
        return max(
            node.start_point.row + 1,
            node.end_point.row + (1 if node.end_point.column else 0),
        )

    def visit(node, owner: str | None = None) -> None:
        if node.has_error and node.type in _IMPORT_NODES[language]:
            return
        if node.type in _IMPORT_NODES[language]:
            relationships.append(
                CodeRelationship(
                    file_path=path,
                    language=language,
                    kind="import",
                    source_symbol=None,
                    target=node_text(node),
                    line_start=node.start_point.row + 1,
                    line_end=end_line(node),
                )
            )
            return

        if node.type in _TYPE_DECLARATIONS[language]:
            # VB.NET type identifiers live in the opening declaration child.
            name_node = node.child_by_field_name("name")
            if name_node is None:
                name_node = next(
                    (
                        child
                        for child in node.named_children
                        if child.type in {"identifier", "type_identifier"}
                    ),
                    None,
                )
            if name_node is None and language == "vbnet":
                name_node = next(
                    (
                        grandchild
                        for child in node.named_children[:2]
                        for grandchild in child.named_children
                        if grandchild.type in {"identifier", "type_identifier"}
                    ),
                    None,
                )
            name = node_text(name_node) if name_node is not None else None
            owner = f"{owner}.{name}" if owner and name else (name or owner)

        if node.type in _HERITAGE_NODES[language] and owner and not node.has_error:
            # Preserve the declaration text as evidence; don't infer individual
            # base symbols from comma-separated lists or generic type arguments.
            target = node_text(node)
            if target:
                relationships.append(
                    CodeRelationship(
                        file_path=path,
                        language=language,
                        kind="implements"
                        if node.type == "implements_statement"
                        else "inherits",
                        source_symbol=owner,
                        target=target,
                        line_start=node.start_point.row + 1,
                        line_end=end_line(node),
                    )
                )
            return
        for child in node.named_children:
            visit(child, owner)

    visit(tree.root_node)
    return relationships


def extract_relationships(
    sources: list[tuple[str, str]],
    parsed: ProjectParseResult | None = None,
) -> RelationshipResult:
    """Extract per-file evidence without claiming cross-file resolution.

    Optionally restrict processing to successfully parsed files from Phase 3.6.
    """
    allowed = None if parsed is None else {item.file_path for item in parsed.results}
    relationships: list[CodeRelationship] = []
    failures: list[RelationshipFailure] = []
    for original_path, source in sources:
        path = _normalize_file_path(original_path)
        if allowed is not None and path not in allowed:
            continue
        try:
            language = registry.get_for_path(path).language
            if language == "python":
                relationships.extend(_python_relationships(source, path))
            else:
                relationships.extend(_other_relationships(source, path, language))
        except Exception as exc:  # noqa: BLE001 - preserve other files' relationships
            failures.append(RelationshipFailure(path, type(exc).__name__, str(exc)))
    return RelationshipResult(tuple(relationships), tuple(failures))

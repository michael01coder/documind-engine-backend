"""Tree-sitter parser for C# source files."""

import hashlib
from threading import local
from typing import ClassVar

from tree_sitter import Node
from tree_sitter_language_pack import Pack

from app.services.ast.base import CodeSymbol, ParseResult


class CSharpParser:
    """Extract C# type, callable, property, and event declarations."""

    language = "csharp"
    extensions = (".cs",)

    _TYPE_NODES: ClassVar[set[str]] = {
        "class_declaration": "class",
        "interface_declaration": "interface",
        "struct_declaration": "struct",
        "record_declaration": "record",
        "enum_declaration": "enum",
    }
    _MEMBER_NODES: ClassVar[set[str]] = {
        "method_declaration": "method",
        "constructor_declaration": "constructor",
        "destructor_declaration": "destructor",
        "property_declaration": "property",
        "indexer_declaration": "indexer",
        "event_declaration": "event",
        "delegate_declaration": "delegate",
        "operator_declaration": "operator",
        "conversion_operator_declaration": "conversion operator",
    }

    def __init__(self) -> None:
        self._pack = Pack.new()
        self._thread_local = local()

    def _get_parser(self):
        parser = getattr(self._thread_local, "parser", None)
        if parser is None:
            parser = self._pack.parser("csharp")
            self._thread_local.parser = parser
        return parser

    def parse(self, source: str, file_path: str) -> ParseResult:
        source_bytes = source.encode("utf-8")
        tree = self._get_parser().parse(source_bytes)
        root = tree.root_node
        symbols: list[CodeSymbol] = []

        def node_text(node: Node | None) -> str | None:
            if node is None:
                return None
            return source_bytes[node.start_byte : node.end_byte].decode("utf-8")

        def declaration_name(node: Node) -> str:
            name_node = node.child_by_field_name("name")
            if name_node is None:
                name_node = node.child_by_field_name("declarator")
            if name_node is None:
                name_node = next(
                    (
                        child
                        for child in node.named_children
                        if child.type in {"identifier", "type_identifier"}
                    ),
                    None,
                )
            return node_text(name_node) or "<anonymous>"

        def add_symbol(
            node: Node,
            name: str,
            symbol_type: str,
            parent: str | None,
            scope: tuple[str, ...],
        ) -> None:
            content = node_text(node) or ""
            start_line = node.start_point.row + 1
            end_line = node.end_point.row + (1 if node.end_point.column else 0)
            qualified_name = ".".join((*scope, name))
            symbols.append(
                CodeSymbol(
                    file_path=file_path,
                    language=self.language,
                    symbol_name=qualified_name,
                    symbol_type=symbol_type,
                    line_start=start_line,
                    line_end=max(start_line, end_line),
                    content=content,
                    content_hash=hashlib.sha256(content.encode("utf-8")).hexdigest(),
                    parent_symbol=parent,
                    metadata={
                        "name": name,
                        "qualified_name": qualified_name,
                        "node_type": node.type,
                    },
                )
            )

        def visit(node: Node, type_scope: tuple[str, ...] = ()) -> None:
            if node.type in self._TYPE_NODES:
                name = declaration_name(node)
                add_symbol(
                    node,
                    name,
                    self._TYPE_NODES[node.type],
                    type_scope[-1] if type_scope else None,
                    type_scope,
                )
                body = node.child_by_field_name("body")
                if body is not None:
                    for child in body.named_children:
                        visit(child, (*type_scope, name))
                return

            if node.type in self._MEMBER_NODES and type_scope:
                name = declaration_name(node)
                add_symbol(
                    node,
                    name,
                    self._MEMBER_NODES[node.type],
                    type_scope[-1],
                    type_scope,
                )
                # Inspect member bodies only for nested type declarations.
                body = node.child_by_field_name("body")
                if body is not None:
                    for child in body.named_children:
                        if child.type in self._TYPE_NODES:
                            visit(child, type_scope)
                return

            for child in node.named_children:
                visit(child, type_scope)

        visit(root)
        return ParseResult(
            file_path=file_path,
            language=self.language,
            symbols=tuple(symbols),
            has_syntax_errors=root.has_error,
        )

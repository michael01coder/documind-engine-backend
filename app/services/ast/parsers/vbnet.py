"""Tree-sitter parser for VB.NET source files."""

import hashlib
import re
from threading import local
from typing import ClassVar

import tree_sitter_vb_dotnet
from tree_sitter import Language, Node, Parser

from app.services.ast.base import CodeSymbol, ParseResult


class VBNetParser:
    """Extract VB.NET types, methods, properties and other declarations."""

    language = "vbnet"
    extensions = (".vb", ".vbnet")

    _TYPE_NODES: ClassVar[dict[str, str]] = {
        "class_block": "class",
        "interface_block": "interface",
        "module_block": "module",
        "structure_block": "struct",
        "enum_block": "enum",
    }

    _MEMBER_NODES: ClassVar[dict[str, str]] = {
        "property_declaration": "property",
        "event_declaration": "event",
        "delegate_declaration": "delegate",
        "constructor_declaration": "constructor",
    }

    def __init__(self) -> None:
        self._language = Language(tree_sitter_vb_dotnet.language())
        self._thread_local = local()

    def _get_parser(self) -> Parser:
        parser = getattr(self._thread_local, "parser", None)
        if parser is None:
            parser = Parser(self._language)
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

        def direct_identifier(node: Node) -> str:
            for child in node.named_children:
                if child.type in {"identifier", "type_identifier"}:
                    return node_text(child) or "<anonymous>"
            return "<anonymous>"

        def add_symbol(
            node: Node,
            name: str,
            symbol_type: str,
            scope: tuple[str, ...],
            metadata: dict[str, object] | None = None,
        ) -> None:
            content = node_text(node) or ""
            start_line = node.start_point.row + 1
            end_line = node.end_point.row + (1 if node.end_point.column else 0)
            qualified_name = ".".join((*scope, name))
            symbol_metadata: dict[str, object] = {
                "name": name,
                "qualified_name": qualified_name,
                "node_type": node.type,
            }
            if metadata:
                symbol_metadata.update(metadata)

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
                    parent_symbol=scope[-1] if scope else None,
                    metadata=symbol_metadata,
                )
            )

        def visit(node: Node, scope: tuple[str, ...] = ()) -> None:
            if node.type == "namespace_block":
                namespace_node = next(
                    (
                        child
                        for child in node.named_children
                        if child.type == "namespace_name"
                    ),
                    None,
                )
                namespace = node_text(namespace_node) or ""
                namespace_parts = tuple(
                    part.strip() for part in namespace.split(".") if part.strip()
                )
                namespace_scope = (*scope, *namespace_parts)
                for child in node.named_children:
                    if child.type != "namespace_name":
                        visit(child, namespace_scope)
                return

            if node.type in self._TYPE_NODES:
                name = direct_identifier(node)
                add_symbol(node, name, self._TYPE_NODES[node.type], scope)
                nested_scope = (*scope, name)
                for child in node.named_children:
                    if child.type not in {"identifier", "modifiers"}:
                        visit(child, nested_scope)
                return

            if node.type == "method_declaration":
                name = direct_identifier(node)
                declaration = node_text(node) or ""
                match = re.search(r"\b(Sub|Function)\b", declaration, re.IGNORECASE)
                method_kind = match.group(1).lower() if match else "method"
                add_symbol(
                    node,
                    name,
                    "method",
                    scope,
                    {"declaration_kind": method_kind},
                )
                return

            if node.type in self._MEMBER_NODES:
                name = (
                    scope[-1]
                    if node.type == "constructor_declaration" and scope
                    else direct_identifier(node)
                )
                add_symbol(node, name, self._MEMBER_NODES[node.type], scope)
                return

            if node.type == "enum_member":
                add_symbol(node, direct_identifier(node), "enum_member", scope)
                return

            for child in node.named_children:
                visit(child, scope)

        visit(root)
        return ParseResult(
            file_path=file_path,
            language=self.language,
            symbols=tuple(symbols),
            has_syntax_errors=root.has_error,
        )

"""Tree-sitter parsers for JavaScript and TypeScript source files."""

import hashlib
from typing import ClassVar

from tree_sitter import Node
from tree_sitter_language_pack import Pack

from app.services.ast.base import CodeSymbol, ParseResult


class _TreeSitterScriptParser:
    """Shared syntax-aware symbol extraction for JS, TS, and TSX."""

    language = "javascript"
    extensions: tuple[str, ...] = ()
    grammar = "javascript"

    _FUNCTION_TYPES: ClassVar[set[str]] = {
        "function_declaration",
        "generator_function_declaration",
        "function_expression",
        "generator_function",
        "arrow_function",
        "method_definition",
    }

    _CLASS_TYPES: ClassVar[set[str]] = {
        "class_declaration",
        "class",
    }

    _TYPE_TYPES: ClassVar[set[str]] = {
        "interface_declaration",
        "type_alias_declaration",
        "enum_declaration",
    }

    def __init__(self) -> None:
        self._pack = Pack.new()

    def parse(self, source: str, file_path: str) -> ParseResult:
        source_bytes = source.encode("utf-8")
        tree = self._pack.parser(self.grammar).parse(source_bytes)
        root = tree.root_node
        symbols: list[CodeSymbol] = []

        def text_for(node: Node | None) -> str | None:
            if node is None:
                return None
            return source_bytes[node.start_byte : node.end_byte].decode("utf-8")

        def node_name(node: Node) -> str:
            name_node = node.child_by_field_name("name")
            if name_node is None:
                name_node = node.child_by_field_name("property")
            if name_node is None and node.type == "method_definition":
                name_node = node.child_by_field_name("name")
            return text_for(name_node) or "<anonymous>"

        def add_symbol(
            node: Node,
            name: str,
            symbol_type: str,
            parent: str | None,
            qualified_prefix: tuple[str, ...],
        ) -> str:
            qualified_name = ".".join((*qualified_prefix, name))
            content = text_for(node) or ""
            start_line = node.start_point.row + 1
            end_line = start_line + content.count("\n")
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
                        "grammar": self.grammar,
                        "node_type": node.type,
                    },
                )
            )
            return qualified_name

        def visit(
            node: Node,
            class_stack: tuple[str, ...] = (),
            function_stack: tuple[str, ...] = (),
        ) -> None:
            if node.type in self._CLASS_TYPES:
                name = node_name(node)
                add_symbol(
                    node,
                    name,
                    "class",
                    class_stack[-1] if class_stack else None,
                    class_stack,
                )
                body = node.child_by_field_name("body")
                if body is not None:
                    for child in body.named_children:
                        visit(child, (*class_stack, name), ())
                return

            if node.type in self._TYPE_TYPES:
                name = node_name(node)
                add_symbol(
                    node,
                    name,
                    node.type.removesuffix("_declaration").replace("_", " "),
                    class_stack[-1] if class_stack else None,
                    class_stack,
                )
                return

            if node.type in self._FUNCTION_TYPES:
                name = node_name(node)
                is_method = node.type == "method_definition" or (
                    bool(class_stack) and not function_stack
                )
                symbol_type = "method" if is_method else "function"
                prefix = (*class_stack, *function_stack)
                add_symbol(
                    node,
                    name,
                    symbol_type,
                    prefix[-1] if prefix else None,
                    prefix,
                )
                body = node.child_by_field_name("body")
                if body is not None:
                    for child in body.named_children:
                        visit(child, class_stack, (*function_stack, name))
                return

            # Arrow/function expressions assigned to variables have their useful
            # public name on the enclosing variable_declarator.
            if node.type == "variable_declarator":
                value = node.child_by_field_name("value")
                name_node = node.child_by_field_name("name")
                if value is not None and value.type in {
                    "arrow_function",
                    "function_expression",
                    "generator_function",
                }:
                    name = text_for(name_node) or "<anonymous>"
                    prefix = (*class_stack, *function_stack)
                    add_symbol(
                        value,
                        name,
                        "method" if class_stack else "function",
                        prefix[-1] if prefix else None,
                        prefix,
                    )
                    body = value.child_by_field_name("body")
                    if body is not None:
                        for child in body.named_children:
                            visit(child, class_stack, (*function_stack, name))
                    return

            for child in node.named_children:
                visit(child, class_stack, function_stack)

        visit(root)
        return ParseResult(
            file_path=file_path,
            language=self.language,
            symbols=tuple(symbols),
            has_syntax_errors=root.has_error,
        )


class JavaScriptParser(_TreeSitterScriptParser):
    language = "javascript"
    extensions = (".js", ".mjs", ".cjs", ".jsx")
    grammar = "javascript"


class TypeScriptParser(_TreeSitterScriptParser):
    language = "typescript"
    extensions = (".ts", ".mts", ".cts", ".tsx")
    grammar = "tsx"  # TSX grammar accepts both TS and TSX syntax.

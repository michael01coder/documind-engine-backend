import hashlib
from collections.abc import Iterator
from threading import local

from tree_sitter import Node
from tree_sitter_language_pack import Pack

from app.services.ast.base import CodeSymbol, ParseResult


class PythonParser:
    language = "python"
    extensions = (".py", ".pyw")

    # Create one language pack and reuse it.
    _pack = Pack.new()
    _thread_local = local()

    def _get_parser(self):
        """Return a reusable parser for the current thread."""
        parser = getattr(self._thread_local, "parser", None)

        if parser is None:
            parser = self._pack.parser(self.language)
            self._thread_local.parser = parser

        return parser

    def parse(self, source: str, file_path: str) -> ParseResult:
        source_bytes = source.encode("utf-8")
        tree = self._get_parser().parse(source_bytes)

        if tree is None:
            raise RuntimeError(f"Tree-sitter failed to parse Python file: {file_path}")

        root = tree.root_node
        symbols: list[CodeSymbol] = []

        def visit(
            node: Node,
            class_stack: tuple[str, ...] = (),
            function_depth: int = 0,
        ) -> Iterator[None]:

            if node.type == "decorated_definition":
                definition = next(
                    (
                        child
                        for child in node.named_children
                        if child.type in {"class_definition", "function_definition"}
                    ),
                    None,
                )

                if definition is not None:
                    yield from process_definition(
                        definition,
                        node,
                        class_stack,
                        function_depth,
                    )
                    return

            if node.type in {"class_definition", "function_definition"}:
                yield from process_definition(
                    node,
                    node,
                    class_stack,
                    function_depth,
                )
                return

            for child in node.named_children:
                yield from visit(
                    child,
                    class_stack,
                    function_depth,
                )

        def process_definition(
            definition: Node,
            full_node: Node,
            class_stack: tuple[str, ...],
            function_depth: int,
        ) -> Iterator[None]:

            name_node = definition.child_by_field_name("name")

            name = (
                source_bytes[name_node.start_byte : name_node.end_byte].decode("utf-8")
                if name_node is not None
                else "<anonymous>"
            )

            is_class = definition.type == "class_definition"

            if is_class:
                symbol_type = "class"
                next_class_stack = (*class_stack, name)
                next_function_depth = 0
            else:
                symbol_type = (
                    "method" if class_stack and function_depth == 0 else "function"
                )
                next_class_stack = class_stack
                next_function_depth = function_depth + 1

            content = source_bytes[full_node.start_byte : full_node.end_byte].decode(
                "utf-8"
            )

            start_line = full_node.start_point.row + 1
            end_point = full_node.end_point

            end_line = end_point.row + (1 if end_point.column > 0 else 0)

            qualified_name = ".".join((*class_stack, name))
            parent_symbol = class_stack[-1] if class_stack else None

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
                    parent_symbol=parent_symbol,
                    metadata={
                        "name": name,
                        "qualified_name": qualified_name,
                        "decorated": (full_node.type == "decorated_definition"),
                    },
                )
            )

            body = definition.child_by_field_name("body")

            if body is not None:
                for child in body.named_children:
                    yield from visit(
                        child,
                        next_class_stack,
                        next_function_depth,
                    )

        list(visit(root))

        return ParseResult(
            file_path=file_path,
            language=self.language,
            symbols=tuple(symbols),
            has_syntax_errors=root.has_error,
        )

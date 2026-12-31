import tree_sitter_vb_dotnet
from tree_sitter import Language, Parser

language = Language(tree_sitter_vb_dotnet.language())
parser = Parser(language)

source = b"""
Namespace Example

    Public Class UserService

        Public Property Name As String

        Public Sub New()
        End Sub

        Public Function FindUser(id As String) As User
            Return Nothing
        End Function

    End Class

    Public Interface IRepository
        Function Find(id As String) As User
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

tree = parser.parse(source)


def print_tree(node, depth=0):
    print(
        "  " * depth
        + f"{node.type} [{node.start_point.row + 1}:{node.end_point.row + 1}]"
    )
    for child in node.named_children:
        print_tree(child, depth + 1)


print_tree(tree.root_node)
print("\nSyntax errors:", tree.root_node.has_error)

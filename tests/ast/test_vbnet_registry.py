from app.services.ast.registry import registry


def test_vbnet_extensions_are_registered():
    assert registry.get_for_path("Example.vb").language == "vbnet"
    assert registry.get_for_path("Example.vbnet").language == "vbnet"

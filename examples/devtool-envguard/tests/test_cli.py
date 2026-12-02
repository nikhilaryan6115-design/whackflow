def test_cli_module_imports() -> None:
    from envguard.cli import main
    assert main is not None

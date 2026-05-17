from typer.testing import CliRunner

from onchain_analytics.cli import app


def test_cli_help() -> None:
    result = CliRunner().invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "Onchain analytics CLI" in result.output or "verifiable onchain" in result.output


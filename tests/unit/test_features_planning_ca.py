from typer.testing import CliRunner

from qedge.cli.main import app


runner = CliRunner()


def test_features_build_outputs_include_ca_previews():
    result = runner.invoke(
        app,
        [
            "features",
            "build",
            "--set",
            "market",
            "--universe",
            "etf_core",
            "--timeframes",
            "1d",
        ],
    )
    assert result.exit_code == 0, result.output
    out = result.stdout
    # Ensure we surface the content-addressed previews
    assert "targets_preview_ca" in out
    assert "/_content/" in out
    assert "features.parquet" in out
    # Also ensure the set-level CA bucket appears
    assert "/_sets/" in out

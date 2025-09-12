from typer.testing import CliRunner

from qedge.cli.main import app


runner = CliRunner()


def test_ingest_planning_resolves_universe_symbols():
    result = runner.invoke(
        app,
        [
            "data",
            "ingest",
            "--provider",
            "tiingo",
            "--universe",
            "etf_core",
            "--timeframe",
            "1d",
        ],
    )
    assert result.exit_code == 0
    out = result.stdout
    # Expect symbols from configs/data/symbols.yaml
    assert "SPY" in out and "QQQ" in out
    # Plan payload includes base_url and key_env lookups
    assert "base_url" in out and "key_env" in out


def test_ingest_since_validation():
    result = runner.invoke(
        app,
        [
            "data",
            "ingest",
            "--provider",
            "tiingo",
            "--universe",
            "etf_core",
            "--timeframe",
            "1d",
            "--since",
            "2025/01/01",
        ],
    )
    assert result.exit_code != 0
    msg = (result.stderr or result.stdout).lower()
    assert "yyyy-mm-dd" in msg


def test_ingest_estimates_present():
    result = runner.invoke(
        app,
        [
            "data",
            "ingest",
            "--provider",
            "tiingo",
            "--universe",
            "etf_core",
            "--timeframe",
            "1d",
            "--since",
            "2025-01-01",
        ],
    )
    assert result.exit_code == 0
    out = result.stdout
    assert "estimated_days" in out
    assert "estimated_calls" in out


def test_ingest_recommended_chunk_and_rate_limit():
    result = runner.invoke(
        app,
        [
            "data",
            "ingest",
            "--provider",
            "polygon",
            "--universe",
            "etf_core",
            "--timeframe",
            "1min",
            "--since",
            "2025-01-01",
        ],
    )
    assert result.exit_code == 0
    out = result.stdout
    # Heuristic chunking for minute bars should be present
    assert "recommended_chunk_days" in out
    # Provider rate limit present per config
    assert "rate_limit_per_min" in out

import os
from typer.testing import CliRunner

from qedge.cli.main import app


runner = CliRunner()


def test_flow_function_import_and_run():
    # Prefer JSON logs if structlog is installed; should not raise if not
    os.environ["QEDGE_LOG_FORMAT"] = "json"
    from qedge.flows import features_hourly_plan

    out = features_hourly_plan({"log_level": "INFO", "run_id": "test-run"}, set="market", timeframes="1d", universe=None)
    assert isinstance(out, dict)
    # The planner returns identifiers like feature_set_id/plan_hash in the dict
    assert "plan_hash" in out


def test_cli_features_plan_flow_ok():
    os.environ["QEDGE_LOG_FORMAT"] = "json"
    result = runner.invoke(app, ["features", "plan-flow", "--set", "market", "--timeframes", "1d"])
    assert result.exit_code == 0
    assert result.stdout.strip().startswith("{")



def test_features_flow_writes_manifest():
    # Run the flow and assert a manifest with the flow action prefix exists
    os.environ["QEDGE_LOG_FORMAT"] = "json"
    from qedge.flows import features_hourly_plan
    _ = features_hourly_plan({"log_level": "INFO"}, set="market", timeframes="1d", universe=None)
    manifests = __import__('glob').glob("data_lake/registry/manifests/flow.features.plan.*.json")
    assert manifests, "Expected at least one flow.features.plan manifest"



def test_silver_flow_import_and_run():
    os.environ["QEDGE_LOG_FORMAT"] = "json"
    from qedge.flows import silver_build_plan

    out = silver_build_plan({"log_level": "INFO"}, market=True, macro=False, mixed=False, asof="backward", tolerance="≤release_ts")
    assert isinstance(out, dict)
    assert "plan_hash" in out



def test_cli_data_plan_silver_flow_ok():
    os.environ["QEDGE_LOG_FORMAT"] = "json"
    result = runner.invoke(app, ["data", "plan-silver-flow", "--market"]) 
    assert result.exit_code == 0
    assert "silver.build" in result.stdout



def test_cli_data_plan_silver_flow_policy_enforced():
    # asof must be backward
    result = runner.invoke(app, ["data", "plan-silver-flow", "--market", "--asof", "forward"]) 
    assert result.exit_code != 0

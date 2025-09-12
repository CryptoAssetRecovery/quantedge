from pathlib import Path

from typer.testing import CliRunner

from qedge.cli.main import app


runner = CliRunner()


def _write_cfg(tmp_path: Path, lake_root: Path) -> Path:
    cfg = tmp_path / "cfg.yaml"
    cfg.write_text(
        f"paths: {{lake_root: {lake_root.as_posix()} }}\n",
        encoding="utf-8",
    )
    return cfg


def test_registry_list_empty_ok(tmp_path: Path):
    lake_root = tmp_path / "lake"
    (lake_root / "registry" / "edges").mkdir(parents=True, exist_ok=True)
    cfg = _write_cfg(tmp_path, lake_root)
    res = runner.invoke(app, ["-c", str(cfg), "registry", "list"]) 
    assert res.exit_code == 0
    out = res.stdout
    assert "edges_dir" in out
    assert lake_root.as_posix() in out


def test_registry_show_parses_edge(tmp_path: Path):
    lake_root = tmp_path / "lake"
    edges_dir = lake_root / "registry" / "edges"
    edges_dir.mkdir(parents=True, exist_ok=True)
    (edges_dir / "e1.yaml").write_text(
        """
edge_id: e1
version: v0
status: draft
artifacts: {}
        """.strip()
        + "\n",
        encoding="utf-8",
    )
    cfg = _write_cfg(tmp_path, lake_root)
    res = runner.invoke(app, ["-c", str(cfg), "registry", "show", "--edge-id", "e1"]) 
    assert res.exit_code == 0
    out = res.stdout
    assert "edge_path" in out and "e1.yaml" in out
    assert "exists" in out
    assert "edge_id" in out


def test_registry_diff_surfaces_left_right(tmp_path: Path):
    lake_root = tmp_path / "lake"
    edges_dir = lake_root / "registry" / "edges"
    edges_dir.mkdir(parents=True, exist_ok=True)
    (edges_dir / "e1.yaml").write_text("edge_id: e1\nstatus: draft\n", encoding="utf-8")
    (edges_dir / "e2.yaml").write_text("edge_id: e2\nstatus: draft\n", encoding="utf-8")
    cfg = _write_cfg(tmp_path, lake_root)
    res = runner.invoke(app, ["-c", str(cfg), "registry", "diff", "--edge-id", "e1", "--other-id", "e2"]) 
    assert res.exit_code == 0
    out = res.stdout
    assert "left" in out and "right" in out


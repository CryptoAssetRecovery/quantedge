from pathlib import PurePosixPath

from qedge.utils.paths import ca_path


def test_ca_path_no_leaf():
    root = "/lake/silver/features_market/_sets"
    h = "0123456789abcdef"
    out = ca_path(root, h)
    assert out == "/lake/silver/features_market/_sets/01/0123456789abcdef"


def test_ca_path_with_leaf_and_ext():
    root = "/lake/silver/features_market/_content"
    h = "abcdef0123456789"
    out = ca_path(root, h, leaf_name="features", ext="parquet")
    assert out == "/lake/silver/features_market/_content/ab/abcdef0123456789/features.parquet"


def test_ca_path_ext_with_dot():
    root = "/lake/silver/features_market/_content"
    h = "aabbccddeeff0011"
    out = ca_path(root, h, leaf_name="manifest", ext=".jsonl")
    assert out.endswith("/aa/aabbccddeeff0011/manifest.jsonl")


def test_ca_path_accepts_pure_posix_path():
    root = PurePosixPath("data_lake/silver/features_market/_sets")
    h = "deadbeefcafebabe"
    out = ca_path(root, h)
    assert out == "data_lake/silver/features_market/_sets/de/deadbeefcafebabe"

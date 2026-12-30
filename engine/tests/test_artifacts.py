import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from wanimo_core.artifacts import build_manifest


def test_manifest_records_sizes_and_hashes(tmp_path: Path):
    (tmp_path / "weights").mkdir()
    (tmp_path / "weights" / "part.bin").write_bytes(b"wanimo-model")
    (tmp_path / "tokenizer.json").write_text("{}", encoding="utf-8")
    manifest = build_manifest(tmp_path, max_bytes=1024)
    assert manifest["package_size_bytes"] == 14
    assert [item["path"] for item in manifest["files"]] == ["tokenizer.json", "weights/part.bin"]
    assert all(len(item["sha256"]) == 64 for item in manifest["files"])


def test_manifest_rejects_package_over_budget(tmp_path: Path):
    (tmp_path / "weights.bin").write_bytes(b"123456")
    with pytest.raises(ValueError, match="configured limit"):
        build_manifest(tmp_path, max_bytes=5)


def test_manifest_excludes_runtime_caches(tmp_path: Path):
    cache = tmp_path / "__pycache__"
    cache.mkdir()
    (cache / "ignored.pyc").write_bytes(b"cache")
    (tmp_path / "weights.bin").write_bytes(b"weights")
    manifest = build_manifest(tmp_path)
    assert [item["path"] for item in manifest["files"]] == ["weights.bin"]

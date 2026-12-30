"""Build a reproducible, size-checked manifest for a Wanimo model package."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

DEFAULT_MAX_BYTES = 3 * 1024 * 1024 * 1024
EXCLUDED_DIRS = {".git", "__pycache__", ".pytest_cache", ".venv"}


def build_manifest(root: str | Path, max_bytes: int = DEFAULT_MAX_BYTES) -> dict[str, Any]:
    base = Path(root).resolve()
    if not base.is_dir():
        raise ValueError("artifact root must be an existing directory")
    if max_bytes <= 0:
        raise ValueError("max_bytes must be positive")
    entries: list[dict[str, Any]] = []
    total = 0
    for path in sorted(base.rglob("*")):
        if any(part in EXCLUDED_DIRS for part in path.relative_to(base).parts):
            continue
        if path.is_symlink():
            raise ValueError(f"symlinks are not allowed in model packages: {path}")
        if not path.is_file() or path.name == "manifest.json":
            continue
        size = path.stat().st_size
        total += size
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        entries.append({"path": path.relative_to(base).as_posix(), "size_bytes": size,
                        "sha256": digest.hexdigest()})
    if total > max_bytes:
        raise ValueError(f"package is {total} bytes; configured limit is {max_bytes} bytes")
    return {
        "schema_version": 1,
        "engine": "Wanimo",
        "package_budget_bytes": max_bytes,
        "package_size_bytes": total,
        "files": entries,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, help="directory containing model package files")
    parser.add_argument("--output", default="manifest.json")
    parser.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_BYTES)
    args = parser.parse_args()
    manifest = build_manifest(args.root, args.max_bytes)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(manifest, indent=2) + "\\n", encoding="utf-8")
    print(f"Manifest written: {output} ({manifest['package_size_bytes']} / {args.max_bytes} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

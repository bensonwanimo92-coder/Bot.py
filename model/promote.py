"""Validate and promote immutable Wanimo checkpoints into private Cloudflare R2.

R2 is an artifact registry, not an inference runtime. Candidate uploads never
change the production pointer. Production promotion requires an explicit CLI
flag plus a caller-supplied held-out loss threshold.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import time
from pathlib import Path
from typing import Any

PACKAGE_LIMIT = 3 * 1024 * 1024 * 1024


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_candidate(checkpoint_dir: str | Path, evaluation_path: str | Path,
                       max_validation_loss: float | None = None,
                       private_data: bool = False) -> dict[str, Any]:
    root = Path(checkpoint_dir)
    checkpoint = root / "latest.pt"
    config_path = root / "model_config.json"
    evaluation_file = Path(evaluation_path)
    for path in (checkpoint, config_path, evaluation_file):
        if not path.is_file():
            raise FileNotFoundError(f"Required model artifact is missing: {path}")

    import torch
    from model.config import ModelConfig
    from model.transformer import WanimooTransformer

    saved = torch.load(checkpoint, map_location="cpu", weights_only=False)
    if not isinstance(saved, dict) or not isinstance(saved.get("model_state"), dict):
        raise ValueError("Checkpoint does not contain a valid model_state")
    step = saved.get("step")
    if not isinstance(step, int) or step < 1:
        raise ValueError("Checkpoint must contain a positive completed training step")
    config_data = json.loads(config_path.read_text(encoding="utf-8"))
    if saved.get("model_config") != config_data:
        raise ValueError("Checkpoint and model_config.json do not match")
    config = ModelConfig(**config_data)
    model = WanimooTransformer(config)
    model.load_state_dict(saved["model_state"], strict=True)

    metrics = json.loads(evaluation_file.read_text(encoding="utf-8"))
    loss = metrics.get("mean_loss")
    tokens = metrics.get("tokens_scored")
    if not isinstance(loss, (int, float)) or not math.isfinite(loss) or loss < 0:
        raise ValueError("Evaluation must contain a finite, non-negative mean_loss")
    if not isinstance(tokens, int) or tokens < 1:
        raise ValueError("Evaluation must contain tokens_scored greater than zero")
    if max_validation_loss is not None and loss > max_validation_loss:
        raise ValueError(
            f"Validation loss {loss:.6f} exceeds promotion limit {max_validation_loss:.6f}"
        )

    files = [checkpoint, config_path, evaluation_file]
    total = sum(path.stat().st_size for path in files)
    if total > PACKAGE_LIMIT:
        raise ValueError(f"Candidate package is {total} bytes; limit is {PACKAGE_LIMIT}")
    corpus_hash = saved.get("corpus_sha256")
    if not isinstance(corpus_hash, str) or len(corpus_hash) != 64:
        raise ValueError("Checkpoint is missing its 64-character corpus SHA-256")
    checkpoint_hash = sha256_file(checkpoint)
    version = f"step-{step}-{checkpoint_hash[:12]}"
    return {
        "schema_version": 1,
        "engine": "Wanimo",
        "version": version,
        "step": step,
        "created_at_unix": int(time.time()),
        "private_data_included": private_data,
        "corpus_sha256": corpus_hash,
        "model_config": config_data,
        "evaluation": metrics,
        "package_size_bytes": total,
        "package_budget_bytes": PACKAGE_LIMIT,
        "files": {
            "latest.pt": {"size_bytes": checkpoint.stat().st_size, "sha256": checkpoint_hash},
            "model_config.json": {"size_bytes": config_path.stat().st_size,
                                  "sha256": sha256_file(config_path)},
            "evaluation.json": {"size_bytes": evaluation_file.stat().st_size,
                                "sha256": sha256_file(evaluation_file)},
        },
    }


def r2_client():
    import boto3
    account = os.environ["WANIMO_R2_ACCOUNT_ID"]
    return boto3.client(
        "s3",
        endpoint_url=f"https://{account}.r2.cloudflarestorage.com",
        aws_access_key_id=os.environ["WANIMO_R2_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["WANIMO_R2_SECRET_ACCESS_KEY"],
        region_name="auto",
    )


def upload_candidate(checkpoint_dir: str | Path, evaluation_path: str | Path,
                     channel: str, max_validation_loss: float | None = None,
                     production_approved: bool = False,
                     private_data: bool = False) -> dict[str, Any]:
    if channel not in {"candidate", "production"}:
        raise ValueError("channel must be candidate or production")
    if channel == "production" and (not production_approved or max_validation_loss is None):
        raise ValueError("Production requires --production-approved and --max-validation-loss")
    if channel == "production" and private_data:
        raise ValueError("Private/user-specific training data cannot be promoted to the shared production channel")
    manifest = validate_candidate(checkpoint_dir, evaluation_path, max_validation_loss, private_data)
    client = r2_client()
    bucket = os.environ["WANIMO_R2_BUCKET"]
    root = Path(checkpoint_dir)
    evaluation = Path(evaluation_path)
    version_prefix = f"models/versions/{manifest['version']}"
    assets = {
        "latest.pt": root / "latest.pt",
        "model_config.json": root / "model_config.json",
        "evaluation.json": evaluation,
    }
    for name, path in assets.items():
        client.upload_file(str(path), bucket, f"{version_prefix}/{name}")
    manifest_key = f"{version_prefix}/manifest.json"
    client.put_object(Bucket=bucket, Key=manifest_key,
                      Body=json.dumps(manifest, indent=2).encode("utf-8"),
                      ContentType="application/json")
    pointer_key = f"channels/{channel}.json"
    previous = None
    try:
        old = client.get_object(Bucket=bucket, Key=pointer_key)
        previous = json.loads(old["Body"].read()).get("version")
    except client.exceptions.NoSuchKey:
        pass
    pointer = {
        "schema_version": 1,
        "channel": channel,
        "version": manifest["version"],
        "manifest_key": manifest_key,
        "previous_version": previous,
        "updated_at_unix": int(time.time()),
    }
    client.put_object(Bucket=bucket, Key=pointer_key,
                      Body=json.dumps(pointer, indent=2).encode("utf-8"),
                      ContentType="application/json")
    return {"manifest": manifest, "pointer": pointer, "bucket": bucket}


def rollback_previous() -> dict[str, Any]:
    client = r2_client()
    bucket = os.environ["WANIMO_R2_BUCKET"]
    key = "channels/production.json"
    response = client.get_object(Bucket=bucket, Key=key)
    current = json.loads(response["Body"].read())
    previous = current.get("previous_version")
    if not previous:
        raise ValueError("No previous production version is recorded; rollback is unavailable")
    manifest_key = f"models/versions/{previous}/manifest.json"
    client.head_object(Bucket=bucket, Key=manifest_key)
    pointer = {
        "schema_version": 1,
        "channel": "production",
        "version": previous,
        "manifest_key": manifest_key,
        "previous_version": current["version"],
        "updated_at_unix": int(time.time()),
        "rollback": True,
    }
    client.put_object(Bucket=bucket, Key=key,
                      Body=json.dumps(pointer, indent=2).encode("utf-8"),
                      ContentType="application/json")
    return pointer


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint-dir")
    parser.add_argument("--evaluation")
    parser.add_argument("--channel", choices=("candidate", "production"), default="candidate")
    parser.add_argument("--production-approved", action="store_true")
    parser.add_argument("--max-validation-loss", type=float)
    parser.add_argument("--private-data", action="store_true", help="mark candidate as containing private/user-specific training data")
    parser.add_argument("--rollback-previous", action="store_true")
    args = parser.parse_args()
    if args.rollback_previous:
        print(json.dumps(rollback_previous(), indent=2))
        return
    if not args.checkpoint_dir or not args.evaluation:
        parser.error("--checkpoint-dir and --evaluation are required for upload")
    result = upload_candidate(args.checkpoint_dir, args.evaluation, args.channel,
                              args.max_validation_loss, args.production_approved, args.private_data)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

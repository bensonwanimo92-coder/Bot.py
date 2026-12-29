"""Publish an approved Ask Wanimoo checkpoint as a versioned GitHub Release.

Only non-private training runs may be published to this public repository.
Private/user-specific data must never be uploaded to public releases.
"""
import argparse
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path


REPO = "bensonwanimo92-coder/Bot.py"
API = "https://api.github.com"


def request_json(url, token, method="GET", payload=None):
    body = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        url, data=body, method=method,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "Ask-Wanimoo-Checkpoint-Publisher",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as response:
            raw = response.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        raise RuntimeError(f"GitHub API returned HTTP {exc.code}: {detail[:1000]}") from exc


def upload_asset(upload_url, token, path):
    url = upload_url.split("{", 1)[0] + "?name=" + path.name
    req = urllib.request.Request(
        url, data=path.read_bytes(), method="POST",
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/octet-stream",
            "Content-Length": str(path.stat().st_size),
            "User-Agent": "Ask-Wanimoo-Checkpoint-Publisher",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        raise RuntimeError(f"GitHub asset upload failed HTTP {exc.code}: {detail[:1000]}") from exc


def publish(checkpoint_dir, profile, token):
    if profile != "python-basics":
        raise ValueError(
            "Refusing to publish private or user-specific training data to a public release. "
            "Only --profile python-basics is permitted."
        )
    if not token:
        raise ValueError("Missing GitHub token. Add ASK_WANIMOO_GITHUB_TOKEN in Colab Secrets.")
    root = Path(checkpoint_dir)
    checkpoint = root / "latest.pt"
    config = root / "model_config.json"
    if not checkpoint.is_file() or not config.is_file():
        raise FileNotFoundError("latest.pt and model_config.json must exist before publishing.")

    digest = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    config_data = json.loads(config.read_text(encoding="utf-8"))
    import torch
    saved = torch.load(checkpoint, map_location="cpu", weights_only=False)
    step = int(saved.get("step", 0))
    if step < 1:
        raise ValueError("Checkpoint has no completed training steps.")

    manifest = {
        "schema_version": 1,
        "model": "Ask Wanimoo AI",
        "tag": f"ask-wanimoo-step-{step}-{digest[:8]}",
        "step": step,
        "profile": profile,
        "private_data_included": False,
        "checkpoint": "latest.pt",
        "checkpoint_sha256": digest,
        "checkpoint_bytes": checkpoint.stat().st_size,
        "model_config": config_data,
        "created_at_unix": int(time.time()),
        "runtime_note": "Experimental byte-level Transformer; evaluate coding tasks before relying on it.",
    }
    manifest_path = root / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    release = request_json(
        f"{API}/repos/{REPO}/releases",
        token,
        method="POST",
        payload={
            "tag_name": manifest["tag"],
            "name": f"Ask Wanimoo model — step {step}",
            "body": (
                "Automated Colab checkpoint publication. "
                "Non-private Python-basics training profile only. "
                "Experimental checkpoint; not a claim of verified coding competence."
            ),
            "draft": False,
            "prerelease": False,
        },
    )
    for path in (checkpoint, config, manifest_path):
        uploaded = upload_asset(release["upload_url"], token, path)
        print(f"Published {path.name}: {uploaded.get('browser_download_url', 'asset uploaded')}")
    print("Release:", release.get("html_url"))
    print("Manifest SHA-256:", digest)
    return manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint-dir", required=True)
    parser.add_argument("--profile", required=True)
    args = parser.parse_args()
    publish(args.checkpoint_dir, args.profile, os.environ.get("GITHUB_TOKEN"))


if __name__ == "__main__":
    main()

"""Prepare the CC-BY-4.0 MBPP Python coding curriculum as deduplicated JSONL."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from datasets import load_dataset


DATASET_ID = "google-research-datasets/mbpp"
LICENSE = "CC-BY-4.0"
ATTRIBUTION = (
    "Austin et al. (2021), Program Synthesis with Large Language Models, "
    "Google Research MBPP dataset."
)


def canonical(example: dict) -> str:
    prompt = str(example.get("text") or example.get("prompt") or "").strip()
    code = str(example.get("code") or "").strip()
    tests = example.get("test_list") or []
    tests_text = "\n".join(str(test).strip() for test in tests if str(test).strip())
    if not prompt or not code:
        return ""
    return f"Task: {prompt}\n\nSolution:\n{code}\n\nTests:\n{tests_text}".strip()


def write_split(rows, destination: Path) -> tuple[int, int]:
    seen: set[str] = set()
    written = 0
    duplicates = 0
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8") as handle:
        for row in rows:
            text = canonical(row)
            if len(text) < 40:
                continue
            digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
            if digest in seen:
                duplicates += 1
                continue
            seen.add(digest)
            handle.write(json.dumps({
                "text": text,
                "source": DATASET_ID,
                "license": LICENSE,
                "attribution": ATTRIBUTION,
            }, ensure_ascii=False) + "\n")
            written += 1
    return written, duplicates


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="data/mbpp")
    args = parser.parse_args()

    dataset = load_dataset(DATASET_ID, "full")
    if "train" not in dataset or "validation" not in dataset:
        raise RuntimeError(f"Expected train and validation splits; found {list(dataset.keys())}")
    train_ids = {str(row.get("task_id")) for row in dataset["train"]}
    validation_ids = {str(row.get("task_id")) for row in dataset["validation"]}
    overlap = train_ids & validation_ids
    if overlap:
        raise RuntimeError(f"Train/validation task leakage detected: {sorted(overlap)[:5]}")

    output = Path(args.output)
    train_count, train_dupes = write_split(dataset["train"], output / "train.jsonl")
    val_count, val_dupes = write_split(dataset["validation"], output / "validation.jsonl")
    if train_count == 0 or val_count == 0:
        raise RuntimeError("Prepared dataset is empty; refusing to start training.")

    manifest = {
        "dataset": DATASET_ID,
        "license": LICENSE,
        "attribution": ATTRIBUTION,
        "train_examples": train_count,
        "validation_examples": val_count,
        "train_duplicates_removed": train_dupes,
        "validation_duplicates_removed": val_dupes,
        "held_out_split": "validation",
        "test_split_used_for_training": False,
    }
    (output / "dataset_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()

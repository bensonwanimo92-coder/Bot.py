"""Prepare a private Dejavu plans export for the Ask Wanimoo byte-level model."""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
from pathlib import Path
from typing import Any

EMAIL = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
SECRET = re.compile(r"(?i)(api[_-]?key|access[_-]?token|password|secret)\s*[:=]\s*\S+")
PHONE = re.compile(r"(?<!\w)(?:\+?\d[\d .()-]{8,}\d)(?!\w)")


def clean(value: Any) -> str:
    text = str(value or "")
    text = EMAIL.sub("[redacted email]", text)
    text = SECRET.sub("[redacted secret]", text)
    text = PHONE.sub("[redacted number]", text)
    return text.strip()


def examples_for(plan: dict[str, Any]) -> list[str]:
    title = clean(plan.get("title"))
    if not title:
        return []
    category = clean(plan.get("category") or "project")
    description = clean(plan.get("description"))
    status = clean(plan.get("status") or "planned")
    progress = plan.get("progress", 0)
    details = [f"Title: {title}", f"Category: {category}",
               f"Description: {description or 'Not provided'}",
               f"Status: {status}", f"Progress: {progress}%"]
    for key, label in (("lengthMetres", "Plot length metres"),
                       ("widthMetres", "Plot width metres"),
                       ("areaSqMetres", "Plot area square metres")):
        value = plan.get(key)
        if isinstance(value, (int, float)) and 0 < value <= 1e12:
            details.append(f"{label}: {value:g}")
    summary = "\n".join(details)
    return [
        f"Dejavu plan record\n{summary}\n",
        f"Question: Summarise this plan.\nPlan: {summary}\nAnswer: {title} is a {category} plan. Its status is {status} and recorded progress is {progress}%. {description}\n",
        f"Question: What information is recorded for this plan?\nPlan: {summary}\nAnswer: The recorded title is {title}; category is {category}; status is {status}; progress is {progress}%.\n",
    ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, type=Path,
                        help="JSON array exported by the signed-in Dejavu owner")
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    raw = json.loads(args.input.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise SystemExit("Expected a JSON array of plan records.")
    groups: list[list[str]] = []
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, dict):
            continue
        rows = examples_for(item)
        if not rows:
            continue
        digest = hashlib.sha256("\n".join(rows).encode()).hexdigest()
        if digest not in seen:
            seen.add(digest)
            groups.append(rows)
    if len(groups) < 2:
        raise SystemExit("At least two distinct plans are required for a plan-level train/validation split.")
    random.Random(args.seed).shuffle(groups)
    split = max(1, min(len(groups) - 1, int(len(groups) * 0.8)))
    train_text = "\n".join(text for rows in groups[:split] for text in rows)
    valid_text = "\n".join(text for rows in groups[split:] for text in rows)
    if min(len(train_text.encode()), len(valid_text.encode())) < 130:
        raise SystemExit("Not enough text for the model's 128-token context. Add more plans or combine with a reviewed public curriculum.")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for filename, value in (("dejavu_train.jsonl", train_text),
                            ("dejavu_validation.jsonl", valid_text)):
        (args.output_dir / filename).write_text(
            json.dumps({"text": value}, ensure_ascii=False) + "\n",
            encoding="utf-8")
    manifest = {
        "source": "owner-exported-dejavu-futurePlans",
        "plans_used": len(groups),
        "train_plans": split,
        "validation_plans": len(groups) - split,
        "location_included": False,
        "ids_included": False,
        "raw_records_saved": False,
        "note": "Private owner-specific experiment data. Do not publish or merge into shared weights without separate consent.",
    }
    (args.output_dir / "dejavu_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()

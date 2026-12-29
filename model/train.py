"""Reproducible local training with held-out validation and resumable checkpoints.

The default synthetic corpus is ONLY for pipeline smoke tests. Supply --data
with a reviewed plain-text or JSONL corpus for actual experiments.
"""
import argparse
import hashlib
import json
import random
from pathlib import Path

import torch

from model.config import ModelConfig, TrainConfig
from model.tokenizer import ByteTokenizer
from model.transformer import WanimooTransformer

SAMPLES = [
    "def add(a, b):\n    return a + b\n",
    "def is_even(value):\n    return value % 2 == 0\n",
    "def greet(name):\n    return f'Hello, {name}!'\n",
    "for item in items:\n    print(item)\n",
    "class Counter:\n    def __init__(self):\n        self.value = 0\n",
    "def square(number):\n    return number * number\n",
    "try:\n    result = int(text)\nexcept ValueError:\n    result = 0\n",
    "def maximum(a, b):\n    return a if a > b else b\n",
]


def load_text(path: str) -> str:
    """Read UTF-8 .txt or JSONL records with an explicit text/code/content field."""
    source = Path(path)
    if source.suffix.lower() == ".jsonl":
        records = []
        with source.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, 1):
                if not line.strip():
                    continue
                item = json.loads(line)
                if isinstance(item, str):
                    value = item
                elif isinstance(item, dict):
                    value = next((item[k] for k in ("text", "code", "content")
                                  if isinstance(item.get(k), str)), None)
                else:
                    value = None
                if value is None:
                    raise ValueError(
                        f"JSONL line {line_number} needs a string text, code, or content field"
                    )
                records.append(value)
        return "\n\n".join(records)
    return source.read_text(encoding="utf-8")


def make_splits(tokenizer, block_size, data_path=None, validation_path=None):
    if validation_path:
        if not data_path:
            raise ValueError("--validation-data requires --data.")
        train_text = load_text(data_path)
        val_text = load_text(validation_path)
        train_data = torch.tensor(tokenizer.encode(train_text), dtype=torch.long)
        val_data = torch.tensor(tokenizer.encode(val_text), dtype=torch.long)
    else:
        text = load_text(data_path) if data_path else "\n\n".join(SAMPLES * 40)
        tokens = torch.tensor(tokenizer.encode(text), dtype=torch.long)
        split_at = int(len(tokens) * 0.9)
        train_data, val_data = tokens[:split_at], tokens[split_at:]
    if min(len(train_data), len(val_data)) <= block_size + 1:
        raise ValueError("Train and validation corpora must each exceed block_size + 1 tokens.")
    return train_data, val_data


def get_batch(data, batch_size, block_size, device):
    starts = torch.randint(0, len(data) - block_size - 1, (batch_size,))
    x = torch.stack([data[i:i + block_size] for i in starts]).to(device)
    y = torch.stack([data[i + 1:i + block_size + 1] for i in starts]).to(device)
    return x, y


@torch.no_grad()
def estimate_loss(model, train_data, val_data, tc, device, batches=8):
    model.eval()
    result = {}
    for name, data in (("train", train_data), ("val", val_data)):
        losses = []
        for _ in range(batches):
            x, y = get_batch(data, tc.batch_size, model.config.block_size, device)
            _, loss = model(x, y)
            losses.append(loss.item())
        result[name] = sum(losses) / len(losses)
    model.train()
    return result


def save_checkpoint(out, model, optimizer, mc, step, tc, device, corpus, corpus_hash):
    """Atomically save training state so a cloud session can resume after interruption."""
    checkpoint = {
        "model_config": mc.to_dict(),
        "model_state": model.state_dict(),
        "optimizer_state": optimizer.state_dict(),
        "step": step,
        "seed": tc.seed,
        "device": device,
        "corpus": corpus,
        "corpus_sha256": corpus_hash,
        "torch_rng_state": torch.get_rng_state(),
        "python_rng_state": random.getstate(),
        "cuda_rng_state": torch.cuda.get_rng_state_all() if device == "cuda" else None,
    }
    temp_path = out / "latest.pt.tmp"
    torch.save(checkpoint, temp_path)
    temp_path.replace(out / "latest.pt")
    (out / "model_config.json").write_text(json.dumps(mc.to_dict(), indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--steps", type=int, default=300, help="total target optimizer steps")
    parser.add_argument("--output", default="artifacts")
    parser.add_argument("--data", help="reviewed UTF-8 .txt or .jsonl training corpus")
    parser.add_argument("--validation-data", help="separate held-out .txt or .jsonl validation corpus")
    parser.add_argument("--resume", help="checkpoint to resume, e.g. artifacts/latest.pt")
    parser.add_argument("--device", default="auto", choices=("auto", "cpu", "cuda"))
    parser.add_argument("--eval-interval", type=int, default=50)
    parser.add_argument("--checkpoint-interval", type=int, default=100)
    args = parser.parse_args()
    if min(args.steps, args.eval_interval, args.checkpoint_interval) < 1:
        parser.error("step and interval values must be positive")
    if args.device == "cuda" and not torch.cuda.is_available():
        parser.error("CUDA was requested but is not available in this PyTorch installation")

    tc, mc = TrainConfig(max_steps=args.steps, output_dir=args.output), ModelConfig()
    random.seed(tc.seed)
    torch.manual_seed(tc.seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(tc.seed)
    device = ("cuda" if torch.cuda.is_available() else "cpu") if args.device == "auto" else args.device

    tokenizer = ByteTokenizer()
    train_data, val_data = make_splits(tokenizer, mc.block_size, args.data, args.validation_data)
    digest = hashlib.sha256()
    if args.data:
        digest.update(Path(args.data).read_bytes())
    else:
        digest.update("\\n\\n".join(SAMPLES * 40).encode())
    if args.validation_data:
        digest.update(Path(args.validation_data).read_bytes())
    corpus_hash = digest.hexdigest()
    model = WanimooTransformer(mc).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=tc.learning_rate,
                                  weight_decay=tc.weight_decay)
    start_step = 0
    if args.resume:
        saved = torch.load(args.resume, map_location=device, weights_only=False)
        if saved.get("model_config") != mc.to_dict():
            raise ValueError("Checkpoint model configuration does not match this run.")
        if saved.get("corpus_sha256") != corpus_hash:
            raise ValueError("Checkpoint corpus differs from this run; refusing an unsafe resume.")
        model.load_state_dict(saved["model_state"])
        if "optimizer_state" in saved:
            optimizer.load_state_dict(saved["optimizer_state"])
        if "torch_rng_state" in saved:
            torch.set_rng_state(saved["torch_rng_state"].cpu())
        if "python_rng_state" in saved:
            random.setstate(saved["python_rng_state"])
        if device == "cuda" and saved.get("cuda_rng_state") is not None:
            torch.cuda.set_rng_state_all(saved["cuda_rng_state"])
        start_step = int(saved.get("step", 0))
        if start_step >= tc.max_steps:
            raise ValueError("Checkpoint already reached --steps; increase the target step count.")

    out = Path(tc.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    for step in range(start_step, tc.max_steps):
        model.train()
        x, y = get_batch(train_data, tc.batch_size, mc.block_size, device)
        _, loss = model(x, y)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()

        current = step + 1
        if current % args.eval_interval == 0 or current == 1 or current == tc.max_steps:
            metrics = estimate_loss(model, train_data, val_data, tc, device)
            print(f"step {current}/{tc.max_steps} train_loss={metrics['train']:.4f} "
                  f"val_loss={metrics['val']:.4f} device={device}", flush=True)
        if current % args.checkpoint_interval == 0 or current == tc.max_steps:
            save_checkpoint(out, model, optimizer, mc, current, tc, device,
                            str(Path(args.data).resolve()) if args.data else "synthetic-smoke-only",
                            corpus_hash)
            print(f"Checkpoint saved at step {current}: {out / 'latest.pt'}", flush=True)

    # Final checkpoint is already saved by the periodic checkpoint logic.


if __name__ == "__main__":
    main()

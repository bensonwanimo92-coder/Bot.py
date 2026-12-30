"""Continue the original from-scratch Wanimo Transformer from a trusted checkpoint.

Unlike model.train, this entry point explicitly permits a new, reviewed corpus
while preserving the checkpoint weights, optimizer state and step counter.
The original checkpoint is never overwritten.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
from pathlib import Path

import torch

from model.config import ModelConfig, TrainConfig
from model.tokenizer import ByteTokenizer
from model.transformer import WanimooTransformer
from model.train import load_text, make_splits, get_batch, estimate_loss


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_save(payload: dict, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    torch.save(payload, temporary)
    temporary.replace(destination)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resume", required=True, help="existing latest.pt checkpoint")
    parser.add_argument("--data", required=True, help="new training corpus (.txt or .jsonl)")
    parser.add_argument("--validation-data", required=True, help="separate held-out corpus")
    parser.add_argument("--additional-steps", type=int, required=True)
    parser.add_argument("--output", default="wanimo-continuation")
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--learning-rate", type=float, default=1e-4)
    parser.add_argument("--eval-interval", type=int, default=100)
    parser.add_argument("--checkpoint-interval", type=int, default=250)
    parser.add_argument("--allow-new-corpus", action="store_true",
                        help="required because this corpus differs from the original run")
    args = parser.parse_args()

    if args.additional_steps < 1 or args.batch_size < 1:
        parser.error("additional-steps and batch-size must be positive")
    if not args.allow_new_corpus:
        parser.error("Pass --allow-new-corpus to explicitly approve continued training on new data.")
    if args.device == "cuda" and not torch.cuda.is_available():
        parser.error("CUDA requested but unavailable.")

    checkpoint_path = Path(args.resume).resolve()
    data_path = Path(args.data).resolve()
    validation_path = Path(args.validation_data).resolve()
    for path in (checkpoint_path, data_path, validation_path):
        if not path.is_file():
            raise FileNotFoundError(path)
    if data_path == validation_path:
        raise ValueError("Training and validation files must be different.")

    device = ("cuda" if torch.cuda.is_available() else "cpu") if args.device == "auto" else args.device
    saved = torch.load(checkpoint_path, map_location=device, weights_only=False)
    if not isinstance(saved, dict) or "model_config" not in saved or "model_state" not in saved:
        raise ValueError("Checkpoint is not a supported Wanimo training checkpoint.")

    config = ModelConfig(**saved["model_config"])
    if config.to_dict() != saved["model_config"]:
        raise ValueError("Checkpoint architecture does not match the current Wanimo model code.")
    model = WanimooTransformer(config).to(device)
    model.load_state_dict(saved["model_state"], strict=True)

    tc = TrainConfig(max_steps=args.additional_steps, output_dir=args.output,
                     batch_size=args.batch_size, learning_rate=args.learning_rate)
    optimizer = torch.optim.AdamW(model.parameters(), lr=tc.learning_rate,
                                  weight_decay=tc.weight_decay)
    if saved.get("optimizer_state"):
        try:
            optimizer.load_state_dict(saved["optimizer_state"])
        except (ValueError, RuntimeError) as exc:
            raise ValueError("Optimizer state is incompatible; refusing silent reset.") from exc
        for group in optimizer.param_groups:
            group["lr"] = tc.learning_rate

    start_step = int(saved.get("step", 0))
    target_step = start_step + args.additional_steps
    random.seed(int(saved.get("seed", tc.seed)))
    if saved.get("python_rng_state") is not None:
        random.setstate(saved["python_rng_state"])
    if saved.get("torch_rng_state") is not None:
        torch.set_rng_state(saved["torch_rng_state"].cpu())
    if device == "cuda" and saved.get("cuda_rng_state") is not None:
        torch.cuda.set_rng_state_all(saved["cuda_rng_state"])

    tokenizer = ByteTokenizer()
    train_data, val_data = make_splits(tokenizer, config.block_size,
                                       str(data_path), str(validation_path))
    corpus_info = {
        "train_file_name": data_path.name,
        "train_sha256": sha256_file(data_path),
        "validation_file_name": validation_path.name,
        "validation_sha256": sha256_file(validation_path),
    }
    previous_lineage = saved.get("corpus_lineage", [])
    if not isinstance(previous_lineage, list):
        previous_lineage = []
    lineage = previous_lineage + [{
        "continued_from_step": start_step,
        "new_corpus": corpus_info,
    }]

    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    model.train()
    for local_step in range(1, args.additional_steps + 1):
        x, y = get_batch(train_data, tc.batch_size, config.block_size, device)
        _, loss = model(x, y)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()

        current_step = start_step + local_step
        if current_step % args.eval_interval == 0 or local_step == args.additional_steps:
            metrics = estimate_loss(model, train_data, val_data, tc, device)
            print(f"step {current_step}/{target_step} "
                  f"train_loss={metrics['train']:.5f} val_loss={metrics['val']:.5f}",
                  flush=True)

        if local_step % args.checkpoint_interval == 0 or local_step == args.additional_steps:
            payload = {
                "model_config": config.to_dict(),
                "model_state": model.state_dict(),
                "optimizer_state": optimizer.state_dict(),
                "step": current_step,
                "seed": int(saved.get("seed", tc.seed)),
                "device": device,
                "corpus": str(data_path),
                "corpus_sha256": corpus_info["train_sha256"],
                "corpus_lineage": lineage,
                "parent_checkpoint_sha256": sha256_file(checkpoint_path),
                "torch_rng_state": torch.get_rng_state(),
                "python_rng_state": random.getstate(),
                "cuda_rng_state": torch.cuda.get_rng_state_all() if device == "cuda" else None,
            }
            atomic_save(payload, out / "latest.pt")
            (out / "model_config.json").write_text(
                json.dumps(config.to_dict(), indent=2), encoding="utf-8")
            (out / "training_manifest.json").write_text(
                json.dumps({
                    "model": "Wanimo from-scratch decoder-only Transformer",
                    "parent_checkpoint": checkpoint_path.name,
                    "parent_checkpoint_sha256": payload["parent_checkpoint_sha256"],
                    "starting_step": start_step,
                    "completed_step": current_step,
                    "additional_steps_requested": args.additional_steps,
                    "device": device,
                    "corpus": corpus_info,
                    "warning": "Token metrics do not prove functional coding ability; run isolated code tests.",
                }, indent=2), encoding="utf-8")
            print(f"Saved resumable checkpoint: {out / 'latest.pt'}", flush=True)


if __name__ == "__main__":
    main()

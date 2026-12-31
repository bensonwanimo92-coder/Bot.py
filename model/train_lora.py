"""Train LoRA adapters on Wanimo's own checkpoint; never substitutes a pretrained base."""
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
from model.train import make_splits, get_batch, estimate_loss
from model.lora import inject_lora, adapter_state_dict, merge_lora


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--resume", required=True, help="existing Wanimo latest.pt base checkpoint")
    p.add_argument("--data", required=True)
    p.add_argument("--validation-data", required=True)
    p.add_argument("--additional-steps", type=int, default=6000)
    p.add_argument("--output", default="wanimo-lora")
    p.add_argument("--rank", type=int, default=8)
    p.add_argument("--alpha", type=float, default=16.0)
    p.add_argument("--dropout", type=float, default=0.05)
    p.add_argument("--learning-rate", type=float, default=2e-4)
    p.add_argument("--batch-size", type=int, default=8)
    p.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    p.add_argument("--eval-interval", type=int, default=100)
    p.add_argument("--checkpoint-interval", type=int, default=250)
    args = p.parse_args()

    if args.additional_steps < 1:
        p.error("--additional-steps must be positive")
    device = ("cuda" if torch.cuda.is_available() else "cpu") if args.device == "auto" else args.device
    if device == "cuda" and not torch.cuda.is_available():
        p.error("CUDA requested but unavailable.")

    base_path, data_path, val_path = map(lambda x: Path(x).resolve(),
        (args.resume, args.data, args.validation_data))
    for path in (base_path, data_path, val_path):
        if not path.is_file():
            raise FileNotFoundError(path)
    if data_path == val_path:
        raise ValueError("Training and validation corpora must be separate.")

    saved = torch.load(base_path, map_location=device, weights_only=False)
    config = ModelConfig(**saved["model_config"])
    model = WanimooTransformer(config).to(device)
    model.load_state_dict(saved["model_state"], strict=True)
    trainable = inject_lora(model, args.rank, args.alpha, args.dropout)
    optimizer = torch.optim.AdamW(
        [p for p in model.parameters() if p.requires_grad],
        lr=args.learning_rate, weight_decay=0.01
    )

    tokenizer = ByteTokenizer()
    train_data, val_data = make_splits(tokenizer, config.block_size,
                                       str(data_path), str(val_path))
    start_step = int(saved.get("step", 0))
    target_step = start_step + args.additional_steps
    if saved.get("python_rng_state") is not None:
        random.setstate(saved["python_rng_state"])
    if saved.get("torch_rng_state") is not None:
        torch.set_rng_state(saved["torch_rng_state"].cpu())

    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    base_hash = sha256(base_path)
    corpus_hash = sha256(data_path)
    model.train()
    for local_step in range(1, args.additional_steps + 1):
        x, y = get_batch(train_data, args.batch_size, config.block_size, device)
        _, loss = model(x, y)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(
            [p for p in model.parameters() if p.requires_grad], 1.0)
        optimizer.step()

        step = start_step + local_step
        if step % args.eval_interval == 0 or local_step == args.additional_steps:
            metrics = estimate_loss(model, train_data, val_data,
                TrainConfig(max_steps=args.additional_steps, batch_size=args.batch_size),
                device)
            print(f"step {step}/{target_step} train_loss={metrics['train']:.5f} "
                  f"val_loss={metrics['val']:.5f}", flush=True)

        if local_step % args.checkpoint_interval == 0 or local_step == args.additional_steps:
            adapter = adapter_state_dict(model)
            torch.save(adapter, out / "adapter_model.pt")
            merged = merge_lora(model)
            torch.save({
                "model_config": config.to_dict(),
                "model_state": merged.state_dict(),
                "step": step,
                "base_checkpoint_sha256": base_hash,
                "adapter_config": {
                    "method": "LoRA",
                    "rank": args.rank,
                    "alpha": args.alpha,
                    "dropout": args.dropout,
                    "targets": ["qkv", "proj", "mlp.0", "mlp.2"],
                    "trainable_parameters": trainable,
                    "base_model": "Wanimo original from-scratch Transformer",
                },
                "corpus_sha256": corpus_hash,
            }, out / "merged_model.pt")
            # Re-inject adapters after producing merged weights so training can continue.
            model = WanimooTransformer(config).to(device)
            model.load_state_dict(saved["model_state"], strict=True)
            inject_lora(model, args.rank, args.alpha, args.dropout)
            model.load_state_dict(torch.load(out / "adapter_model.pt", map_location=device,
                weights_only=True), strict=False)
            optimizer = torch.optim.AdamW(
                [p for p in model.parameters() if p.requires_grad],
                lr=args.learning_rate, weight_decay=0.01
            )
            print(f"Saved LoRA adapter and merged checkpoint at step {step}", flush=True)

    manifest = {
        "base_model": "Wanimo original from-scratch Transformer",
        "base_checkpoint": base_path.name,
        "base_checkpoint_sha256": base_hash,
        "completed_step": target_step,
        "additional_steps": args.additional_steps,
        "method": "LoRA",
        "rank": args.rank,
        "alpha": args.alpha,
        "dropout": args.dropout,
        "trainable_parameters": trainable,
        "training_data": data_path.name,
        "training_data_sha256": corpus_hash,
        "validation_data": val_path.name,
        "warning": "Loss metrics are not functional code-test results.",
    }
    (out / "adapter_config.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()

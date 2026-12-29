"""Evaluate a checkpoint on a separate held-out corpus without executing generated code."""
import argparse
import json
import math
from pathlib import Path

import torch

from model.config import ModelConfig
from model.tokenizer import ByteTokenizer
from model.transformer import WanimooTransformer
from model.train import load_text


def evaluate(checkpoint_path: str, validation_path: str, batch_size: int = 8) -> dict:
    device = "cuda" if torch.cuda.is_available() else "cpu"
    saved = torch.load(checkpoint_path, map_location=device, weights_only=False)
    config = ModelConfig(**saved["model_config"])
    model = WanimooTransformer(config).to(device)
    model.load_state_dict(saved["model_state"])
    model.eval()
    tokens = torch.tensor(ByteTokenizer().encode(load_text(validation_path)), dtype=torch.long)
    block = config.block_size
    if len(tokens) <= block + 1:
        raise ValueError("Validation corpus is too small for this model context window.")
    losses, correct, total = [], 0, 0
    with torch.no_grad():
        for start in range(0, len(tokens) - block - 1, block):
            x = tokens[start:start + block].unsqueeze(0).to(device)
            y = tokens[start + 1:start + block + 1].unsqueeze(0).to(device)
            logits, loss = model(x, y)
            losses.append(float(loss.item()))
            predictions = logits.argmax(dim=-1)
            correct += int((predictions == y).sum().item())
            total += y.numel()
    mean_loss = sum(losses) / len(losses)
    return {
        "checkpoint": str(checkpoint_path),
        "validation_file": str(validation_path),
        "device": device,
        "tokens_scored": total,
        "mean_loss": mean_loss,
        "perplexity": math.exp(min(mean_loss, 20)),
        "next_token_accuracy": correct / total,
        "warning": "These are token-level diagnostics, not proof of functional coding ability. Generated code still needs isolated execution tests and human review.",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", default="artifacts/latest.pt")
    parser.add_argument("--data", required=True, help="Held-out validation .txt or .jsonl file")
    args = parser.parse_args()
    print(json.dumps(evaluate(args.checkpoint, args.data), indent=2))


if __name__ == "__main__":
    main()

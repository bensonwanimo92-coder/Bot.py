"""Export a public-safe Ask Wanimoo checkpoint to an ONNX inference graph."""
import argparse
import json
import sys
from pathlib import Path

# Python sets sys.path[0] to tools/ when this file is executed by path.
# Add the repository root so the model package can be imported reliably in CI.
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import torch
from model.config import ModelConfig
from model.transformer import WanimooTransformer


class InferenceGraph(torch.nn.Module):
    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, input_ids):
        return self.model(input_ids)[0]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    saved = torch.load(args.checkpoint, map_location="cpu", weights_only=False)
    config = ModelConfig(**saved["model_config"])
    model = WanimooTransformer(config)
    model.load_state_dict(saved["model_state"])
    model.eval()

    wrapper = InferenceGraph(model).eval()
    sample = torch.ones((1, min(16, config.block_size)), dtype=torch.long)
    torch.onnx.export(
        wrapper,
        sample,
        args.output,
        input_names=["input_ids"],
        output_names=["logits"],
        dynamic_axes={"input_ids": {1: "sequence"}, "logits": {1: "sequence"}},
        opset_version=18,
        do_constant_folding=True,
        dynamo=False,
    )
    print(json.dumps({"step": saved.get("step"), "config": config.to_dict()}))


if __name__ == "__main__":
    main()

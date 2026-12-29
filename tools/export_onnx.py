"""Export a public-safe Ask Wanimoo checkpoint to an ONNX inference graph."""
import argparse, json, torch
from model.config import ModelConfig
from model.transformer import WanimooTransformer

class InferenceGraph(torch.nn.Module):
    def __init__(self, model): super().__init__(); self.model = model
    def forward(self, input_ids): return self.model(input_ids)[0]

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--checkpoint", required=True); p.add_argument("--output", required=True)
    a = p.parse_args()
    saved = torch.load(a.checkpoint, map_location="cpu", weights_only=False)
    config = ModelConfig(**saved["model_config"])
    model = WanimooTransformer(config); model.load_state_dict(saved["model_state"]); model.eval()
    wrapper = InferenceGraph(model).eval()
    sample = torch.ones((1, min(16, config.block_size)), dtype=torch.long)
    torch.onnx.export(wrapper, sample, a.output, input_names=["input_ids"], output_names=["logits"],
        dynamic_axes={"input_ids": {1: "sequence"}, "logits": {1: "sequence"}},
        opset_version=18, do_constant_folding=True)
    print(json.dumps({"step": saved.get("step"), "config": config.to_dict()}))
if __name__ == "__main__": main()

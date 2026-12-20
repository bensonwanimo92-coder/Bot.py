"""Generate from a trained smoke-test checkpoint."""
import argparse, torch
from model.config import ModelConfig
from model.tokenizer import ByteTokenizer
from model.transformer import WanimooTransformer

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--checkpoint", default="artifacts/ask_wanimoo_smoke.pt")
    p.add_argument("--prompt", default="def add(a, b):\n")
    p.add_argument("--tokens", type=int, default=80)
    a = p.parse_args()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    saved = torch.load(a.checkpoint, map_location=device, weights_only=False)
    config = ModelConfig(**saved["model_config"])
    model = WanimooTransformer(config).to(device)
    model.load_state_dict(saved["model_state"]); model.eval()
    tokenizer = ByteTokenizer()
    ids = torch.tensor([tokenizer.encode(a.prompt)], dtype=torch.long, device=device)
    print(tokenizer.decode(model.generate(ids, a.tokens)[0].tolist()))

if __name__ == "__main__":
    main()

"""Generate from a locally trained Ask Wanimoo checkpoint."""
import argparse
import torch

from model.config import ModelConfig
from model.tokenizer import ByteTokenizer
from model.transformer import WanimooTransformer


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", default="artifacts/latest.pt")
    parser.add_argument("--prompt", default="def add(a, b):\n")
    parser.add_argument("--tokens", type=int, default=80)
    args = parser.parse_args()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    saved = torch.load(args.checkpoint, map_location=device, weights_only=False)
    config = ModelConfig(**saved["model_config"])
    model = WanimooTransformer(config).to(device)
    model.load_state_dict(saved["model_state"])
    model.eval()
    tokenizer = ByteTokenizer()
    ids = torch.tensor([tokenizer.encode(args.prompt)], dtype=torch.long, device=device)
    print(tokenizer.decode(model.generate(ids, args.tokens)[0].tolist()))


if __name__ == "__main__":
    main()

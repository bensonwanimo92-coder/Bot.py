"""Tiny offline smoke training; synthetic examples are not a real coding corpus."""
import argparse, json, random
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

def make_dataset(tokenizer, block_size):
    stream = []
    for sample in SAMPLES * 40:
        stream.extend(tokenizer.encode(sample))
    data = torch.tensor(stream, dtype=torch.long)
    if len(data) <= block_size + 1:
        raise RuntimeError("Dataset too small")
    return data

def get_batch(data, batch_size, block_size, device):
    starts = torch.randint(0, len(data) - block_size - 1, (batch_size,))
    x = torch.stack([data[i:i+block_size] for i in starts]).to(device)
    y = torch.stack([data[i+1:i+block_size+1] for i in starts]).to(device)
    return x, y

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--steps", type=int, default=300)
    parser.add_argument("--output", default="artifacts")
    args = parser.parse_args()
    tc, mc = TrainConfig(max_steps=args.steps, output_dir=args.output), ModelConfig()
    random.seed(tc.seed); torch.manual_seed(tc.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tokenizer = ByteTokenizer()
    data = make_dataset(tokenizer, mc.block_size)
    model = WanimooTransformer(mc).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=tc.learning_rate,
                                  weight_decay=tc.weight_decay)
    model.train()
    for step in range(tc.max_steps):
        x, y = get_batch(data, tc.batch_size, mc.block_size, device)
        _, loss = model(x, y)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        if (step + 1) % tc.eval_interval == 0 or step == 0:
            print(f"step {step+1}/{tc.max_steps} loss={loss.item():.4f} device={device}")
    out = Path(tc.output_dir); out.mkdir(parents=True, exist_ok=True)
    torch.save({"model_config": mc.to_dict(), "model_state": model.state_dict(),
                "optimizer_state": optimizer.state_dict(), "step": tc.max_steps,
                "seed": tc.seed}, out / "ask_wanimoo_smoke.pt")
    (out / "model_config.json").write_text(json.dumps(mc.to_dict(), indent=2))
    print(f"Checkpoint saved in {out}")

if __name__ == "__main__":
    main()

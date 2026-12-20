# Local model training

## What this baseline is (and is not)
The default corpus is tiny synthetic data used only to test the training pipeline. It does not teach the model meaningful coding ability. Do not use its output as a quality benchmark.

## Local setup
Use Python 3.10+ in a virtual environment. Install PyTorch using the official selector for your operating system and CPU/CUDA setup, then install the remaining project dependencies:

```bash
python -m pip install -r requirements.txt
pytest -q
```

Check hardware visible to PyTorch:

```bash
python -c "import torch; print('PyTorch:', torch.__version__); print('CUDA available:', torch.cuda.is_available()); print('CUDA device:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')"
```

Run a three-step CPU/GPU pipeline smoke test:

```bash
python -m model.train --steps 3 --device auto
python -m model.generate --checkpoint artifacts/latest.pt --prompt "def add(a, b):"
```

## Use a real, reviewed corpus
Provide a UTF-8 text file or JSONL file. JSONL records must contain a string field named `text`, `code`, or `content`.

```bash
python -m model.train --data ./data/approved-corpus.jsonl --steps 1000 --device auto
```

Before training, ensure every source has documented licensing/provenance, remove credentials and secrets, deduplicate, and split by repository/project to reduce train/evaluation leakage. Keep the dataset out of Git unless its licensing and size permit it. Never silently add private user chats or uploads.

## Validation and resuming
The trainer holds out the final 10% of the token stream for a basic validation loss estimate. This is an initial diagnostic, not a substitute for repository-level held-out coding benchmarks. Checkpoints contain model and optimizer state and can be resumed:

```bash
python -m model.train --data ./data/approved-corpus.jsonl --steps 2000 --resume artifacts/latest.pt
```

Here `--steps` is the total target step count, not the number of additional steps. The current model configuration must match the checkpoint.

## Hardware and quality
Training automatically uses CUDA when PyTorch detects it; otherwise it uses CPU. You can force `--device cpu` or `--device cuda`. No cloud GPU is used. Start with small experiments, record hardware and validation results, and scale only after measuring memory use and quality. The byte tokenizer and tiny 2-layer model are engineering baselines, not a capable coding assistant; learned BPE tokenization, a properly curated corpus, larger experiments, instruction tuning, and rigorous coding evaluations remain future milestones.

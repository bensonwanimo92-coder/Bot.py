# Ask Wanimoo AI — Technical Architecture

## Product definition
Ask Wanimoo AI is an Android-first coding assistant powered by a language model developed and trained by this project from randomly initialized weights. It is not a wrapper around a third-party hosted chat model. The priority is measured coding quality, within the user's local-compute-only constraint.

## Architecture decisions
- Android client: Kotlin, Jetpack Compose, ViewModels and repositories.
- Model development and initial inference: Python and PyTorch, running locally on available hardware.
- Model: decoder-only causal Transformer, initially trained from random initialization.
- Tokenization: project-owned byte-level baseline, with learned BPE planned.
- Training: reproducible local experiments, documented datasets, validation, resumable checkpoints and evaluation.
- No paid cloud compute or hosted training by default. Any future paid compute requires explicit user approval.
- Android is initially a client/deployment target, not assumed to be a practical pretraining machine. On-device inference is a later measured optimization.
- Code execution must use a separate hardened sandbox, never the API process or Android app.

## Data and privacy
Use only reviewed datasets with clear provenance and licensing. Remove secrets, deduplicate, split evaluation data by repository/project, and preserve dataset manifests. Do not train on private conversations or uploaded repositories without separate explicit consent. Keep model artifacts, datasets, user data and logs separate.

## Quality gates
1. Reproducible tokenizer and model tests.
2. Training loss and held-out validation loss recorded separately.
3. Checkpoint save/resume verified.
4. Dataset provenance, licensing, secret-removal and deduplication checks.
5. Held-out coding benchmarks for completion, debugging, explanation, tests and code review.
6. Report exact model size, training data, hardware, runtime and benchmark results.
7. Security tests for secret leakage, prompt injection and sandbox isolation.

A falling loss alone does not establish coding ability. Do not claim competitive quality without independent held-out evaluation.

## Local-compute strategy
Detect available CPU, RAM and CUDA GPU before selecting experiment size. Start with a tiny smoke run, then benchmark throughput and peak memory. Increase model size and dataset only when the local hardware can sustain it. If no suitable GPU is available, use CPU for pipeline development and evaluation preparation; do not imply that a phone can efficiently pretrain a useful coding model.

## Roadmap
- Stage 0: reproducible baseline, local training, validation and checkpoint resume.
- Stage 1: licensed and curated coding corpus, BPE tokenizer and held-out evaluations.
- Stage 2: scale pretraining within local hardware limits, then supervised coding instruction tuning.
- Stage 3: FastAPI inference service and Android Compose client.
- Stage 4: evaluate quantized on-device inference, latency, memory, battery and quality.

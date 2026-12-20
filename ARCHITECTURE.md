# Ask Wanimoo AI — Technical Architecture

## Product definition
Ask Wanimoo AI is an Android-first coding assistant powered by a language model developed and trained by this project from randomly initialized weights. It is not a wrapper around a third-party hosted chat model. Initial releases will prioritize a small, measurable coding model over unsupported claims of frontier-level capability.

## Architecture decisions

- Android client: Kotlin, Jetpack Compose, Android app architecture with ViewModels and repositories.
- Backend/API: Python with FastAPI for authentication-aware inference and model management.
- Model development: PyTorch, decoder-only Transformer (causal language model), trained from random initialization.
- Tokenization: project-owned byte-level BPE tokenizer, trained on the permitted project corpus.
- Training: reproducible data preparation, checkpointing, experiment configuration, and evaluation.
- Inference: server-side GPU inference initially; design a later path to quantized on-device inference where device memory and latency permit.
- Storage: versioned model checkpoints and dataset manifests; secure user/account data storage kept separate from training data.
- Code execution: isolated, resource-limited sandbox. Never execute generated code directly inside the API process or Android app.

## High-level flow

1. The Android app sends a coding request and relevant user-provided context to the authenticated API.
2. The API validates request size, permissions, and rate limits.
3. The inference service formats the coding task and runs the current Wanimoo checkpoint.
4. The response returns generated code, explanation, assumptions, and suggested verification steps.
5. If execution is requested, a separate sandbox runs code with strict CPU, memory, time, filesystem, and network limits.
6. User code and conversations are not silently added to training. Dataset inclusion requires a separate, explicit and documented consent process.

## Model development plan

### Stage 0 — Reproducible baseline
- Create a small decoder-only Transformer with configurable vocabulary, context length, width, depth, and attention heads.
- Train the tokenizer and model from random initialization.
- Add deterministic configuration, checkpoint save/resume, logging, and a tiny synthetic smoke-test corpus.
- Verify next-token training and generation end-to-end before scaling.

### Stage 1 — Small coding model
- Assemble a legally usable, documented corpus from permissively licensed code and high-quality programming explanations.
- Preserve source/license metadata and remove secrets, credentials, and unsuitable data.
- Deduplicate, filter, split by repository/project to reduce contamination, and record dataset manifests.
- Train a small model and establish baseline metrics for code completion, explanation, and simple debugging.

### Stage 2 — Coding instruction tuning
- Create reviewed instruction/response examples for code generation, debugging, explanation, refactoring, tests, and code review.
- Fine-tune the project's own pretrained checkpoint; do not describe this as training from scratch.
- Add preference/evaluation workflows only after a reliable supervised baseline exists.

### Stage 3 — Android integration
- Build chat, code rendering, syntax highlighting, copy/share, conversation history, and model status UI.
- Connect to the project's inference API over authenticated TLS.
- Support streaming responses, cancellation, retries, and offline handling.
- Explore quantized on-device inference as a separate milestone, subject to measured memory, latency, battery, and quality.

## Evaluation gates

- Data provenance and licensing audit.
- Tokenizer round-trip and vocabulary tests.
- Training loss decreases on a controlled smoke test.
- Checkpoint resume produces valid training continuation.
- Held-out coding evaluations for completion, debugging, explanation, tests, and code review.
- Security tests for prompt injection, secret leakage, unsafe code execution, and sandbox escape.
- Android API compatibility, network failure, cancellation, and accessibility tests.

A model is not considered capable merely because it produces plausible code. Report measured benchmark results, limitations, and hardware used.

## Resource reality

A small model can be trained for experimentation on modest GPU resources, but useful coding ability requires substantial high-quality data, compute, and repeated evaluation. Training a competitive general-purpose coding model from scratch is a major infrastructure project. Begin with a small parameter count and scale only after the complete pipeline works and the budget is known. Android phones are deployment targets, not the primary environment for pretraining.

## Security and privacy

- Never commit API keys, tokens, passwords, private source code, or model credentials.
- Treat repository files, prompts, and retrieved content as untrusted data.
- Run generated code only in a separate hardened sandbox with no default network access.
- Do not train on private user conversations or uploaded repositories without explicit opt-in.
- Keep training corpora, model artifacts, application data, and logs separated.

## Initial repository layout

```text
Bot.py/
  README.md
  ARCHITECTURE.md
  android/                 # Kotlin Android client (planned)
  backend/                 # FastAPI service (planned)
  model/
    configs/               # Model and training configurations
    tokenizer/             # Tokenizer training and tests
    training/              # Pretraining and checkpoint code
    evaluation/            # Held-out evaluation harness
  data/
    manifests/             # Dataset provenance and version manifests only
  sandbox/                 # Isolated code execution service (planned)
  docs/
```

## First implementation milestone
Build a minimal reproducible PyTorch training pipeline: configuration, tokenizer interface, small causal Transformer, synthetic smoke-test data, checkpoint save/resume, and a generation test. Do not download large datasets or start expensive training until the smoke test passes and compute resources are selected.

## Status
Architecture documented. Application implementation, model training, and Android release have not yet been completed.

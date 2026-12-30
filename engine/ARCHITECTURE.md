# Wanimo 3 GB Engine Architecture

## Target

The 3 GB target is the **complete engine package budget**, not a promise that a 3 GB model alone will deliver strong coding reasoning. The budget includes quantized model weights, tokenizer/configuration, small adapters, runtime metadata and selected local knowledge assets. Persistent user memory and large training checkpoints live outside that package on durable storage and are not duplicated into every APK.

## Runtime layout

- **Reasoning core:** the initial self-hosted baseline is `deepseek-ai/deepseek-coder-1.3b-instruct`, a compact code-specialized 1.3B model suitable for a 3 GiB package budget. It is a starting point, not a claim of frontier-level reasoning. The model is replaceable behind the OpenAI-compatible API; benchmark quality, memory use, latency and license before selecting a production checkpoint. The managed Cloudflare path currently uses the larger Qwen 3.8 27B model for early hosted inference and multimodal capability.
- **Edge gateway:** Cloudflare Worker handles HTTPS API routing, authentication and request validation. It is deliberately small and does not load multi-gigabyte weights.
- **Artifact store:** Cloudflare R2 stores model versions, tokenizer files, manifests, training checkpoints and backups. R2 is storage, not compute.
- **Persistent state:** SQLite is the initial single-instance durable store for scoped memory and task checkpoints. Before multi-instance production, move the same repository interfaces to managed PostgreSQL plus a vector index/object storage.
- **Agent runtime:** task planner creates bounded steps; safe read/search/test tools can run automatically; file writes, shell commands, commits, pushes and deployments require approval. The model never receives unrestricted host shell access.
- **Training loop:** Colab remains the training/fine-tuning workspace. Training outputs are versioned in object storage; candidate models pass automated format, safety and held-out coding evaluations before promotion. Production model versions can be rolled back. Colab sessions are not the serving host.
- **Multimodal adapters:** separate OCR/document extraction and sampled video-frame/image processing pipelines. Full vision/audio/video understanding is not claimed until each adapter is implemented and evaluated.

## Model size and hardware

A 3 GiB package is a distribution/storage target, not the compute requirement. The initial 1.3B coding baseline is sized to leave room for tokenizer/configuration and Wanimo adapters; the artifact manifest enforces the exact package budget once files are staged. Runtime memory also includes KV cache, activations and framework overhead. Benchmark on the actual GPU host. Cloudflare Workers AI serves Cloudflare catalogue models; it cannot load an arbitrary custom checkpoint from R2 into the Worker. For custom Wanimo checkpoints, use a compatible rented GPU inference host.

## Autonomy and safety

Wanimo may plan tasks, inspect a workspace, search code, run bounded tests and preserve progress automatically. Changes to source files, destructive actions, Git operations and deployment require a user approval event. Tool execution must be isolated with CPU, memory, time, filesystem and network limits; secrets must never be mounted into the agent workspace. Every run records task state and checkpoints so interrupted work can resume.

## Delivery gates

1. Core persistence and policy tests pass.
2. Select and benchmark a model that fits the 3 GB package target and an available inference host.
3. Add isolated tool-runner and planner integration.
4. Connect durable storage and model manifests; verify Colab checkpoint promotion/rollback.
5. Deploy a private HTTPS inference endpoint and verify real requests.
6. Integrate Android client and test on a real device before release.

This architecture document describes the target; it does not imply that cloud resources have been provisioned or that the live app is already connected.

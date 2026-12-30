# Wanimo Core Engine

Wanimo is being built as a hosted coding/reasoning engine with a **3 GB complete package target**. The Android app is a client; it must not contain the model weights.

## Architecture

- **Model/inference:** replaceable coding-capable model behind a stable API.
- **Cloudflare Worker:** lightweight authenticated HTTPS gateway; it does not store or execute multi-gigabyte weights.
- **Workers AI:** hardware-free first inference option using a Cloudflare-hosted catalogue model. The configured default is `@cf/qwen/qwen3.8-27b`, which is listed by Cloudflare with reasoning, vision and function-calling capabilities.
- **R2:** durable storage for model artifacts, tokenizer/config files, manifests, Colab checkpoints and backups. R2 stores files; it does not run inference.
- **Persistent core:** `wanimo_core.runtime` provides scoped SQLite memory, resumable task checkpoints/state transitions and an approval policy for tool actions.
- **Agent tools:** model-generated plans are persisted for review; bounded file listing/reading, code search and allow-listed test execution are implemented. Execution stays disabled unless a separate isolated workspace runner is explicitly configured. File writes, shell commands, Git mutations and deployment remain disabled.
- **Training:** Colab remains the training workshop. Candidate checkpoints need versioning, held-out coding evaluation and rollback before production promotion.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the 3 GB package budget, hardware separation, autonomy boundaries and delivery gates.

## Cloudflare Worker

From `engine/`:

1. Install Node.js 22 and run `npm install`.
2. Authenticate: `npx wrangler login`.
3. Set the secret: `npx wrangler secret put WANIMO_API_KEY`.
4. Confirm the Workers AI model is enabled for the account and adjust `WANIMO_MODEL_ID` if required.
5. Deploy with `npm run deploy`.

Routes:
- `GET /health` — liveness.
- `GET /ready` — gateway readiness (does not prove a model request succeeds).
- `GET /v1/models` — authenticated model listing.
- `POST /v1/chat/completions` — authenticated OpenAI-shaped response.

The Cloudflare adapter currently uses non-streaming responses. Streaming is supported by the FastAPI/vLLM gateway; the Worker adapter returns HTTP 501 for streaming until its event format is normalized. The Worker injects its system prompt and ignores client model overrides.

## GPU-hosted inference migration

When the custom Wanimo model is ready, run the FastAPI gateway and vLLM model service on a compatible rented GPU host. The Docker Compose profile keeps the model port private and persists the model cache. The initial self-hosted baseline is `deepseek-ai/deepseek-coder-1.3b-instruct`, a compact 1.3B code-focused model with commercial-use terms in its model license. It is intended to fit within the 3 GiB model package budget, but it is only a starting model—not the final reasoning-quality target. Check the license before redistribution and benchmark actual artifact size, VRAM, latency and held-out coding quality. The Cloudflare path separately uses managed Qwen 3.8 27B for early hosted reasoning/vision.

## Agent task API

- `POST /v1/agent/tasks` — ask the model to produce a bounded JSON plan and persist it in SQLite. The response is `waiting_approval`; no tools run during planning.
- `GET /v1/agent/tasks/{task_id}?scope=default` — retrieve task state and checkpoint.
- `POST /v1/agent/tasks/{task_id}/execute` — requires an explicit `{"approved":true,"scope":"default"}` body. It only supports file listing/reading, code search and allow-listed tests. It refuses to execute unless `WANIMO_TOOL_RUNNER_ISOLATED=true` and a workspace root are configured.

The current task API is a private single-key prototype. The `scope` field is not a substitute for verified per-user identity. Do not expose it publicly until per-user authentication, quotas and scope binding are implemented. Mutating tools (writes, deletes, Git changes, shell and deploy) remain disabled even when a plan contains them; they are not silently executed.

## Security

- Keep `WANIMO_API_KEY` in Cloudflare secrets or server environment variables; never commit it.
- A shared key embedded in a public APK can be extracted. Before public release, issue short-lived per-user tokens from an authentication service.
- Never expose the model server port or unrestricted shell execution.
- Keep user/project memory scoped. Apply retention and deletion controls before storing real user conversations.
- Require approval for source changes, destructive operations, Git push and deployment.

## Current status

The gateway, persistent memory/task ledger, model-backed task planner and approval-gated bounded tool runner are code in the GitHub feature branch. The runner is deliberately disabled until an isolated workspace is configured. Passing CI validates those code checks only. No Cloudflare account has been connected here, no Worker or GPU host has been deployed, and the Android client is not yet verified against a live endpoint. Do not treat the engine as online until real authenticated inference and phone-to-server tests pass.

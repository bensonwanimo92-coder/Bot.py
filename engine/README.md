# Wanimo Core Engine

This is the hosted reasoning/inference service for the Wanimo Android client. It separates the mobile app from the model runtime:

```text
Wanimo Android app
    | HTTPS + Bearer API key
    v
Wanimo API gateway (FastAPI, port 8080)
    | private Docker network
    v
vLLM model server (port 8000, not public)
    |
    v
Qwen3-Coder-Next weights on persistent GPU-server storage
```

## Where it lives

Deploy this directory on a persistent Linux GPU server (NVIDIA CUDA) with Docker and the NVIDIA Container Toolkit. The gateway and model run on that server; the Android APK contains only the client, not model weights. Colab is for training experiments and is not the production host. Keep the model cache volume persistent so a restart does not download the weights again.

The initial model target is `Qwen/Qwen3-Coder-Next`, an 80B-parameter mixture-of-experts coding-agent model with 3B active parameters. Total weights still need substantial GPU memory; active parameters do **not** mean the model fits on a small GPU. The default four-GPU tensor-parallel setting is a starting deployment profile, not a guarantee that any four GPUs have enough memory. Check the model card and vLLM compatibility against the exact GPU type before renting a server. The model can be changed through `WANIMO_MODEL_ID`.

vLLM supplies the OpenAI-compatible model-serving runtime. See the [official vLLM Docker deployment guide](https://docs.vllm.ai/en/latest/deployment/docker/) and [Qwen3-Coder-Next technical report](https://model-cards.github.io/cards/qwen/qwen3-coder-next-tech-report.pdf).

## Start

1. Provision an NVIDIA GPU server with sufficient aggregate VRAM and persistent disk.
2. Install Docker Engine and the NVIDIA Container Toolkit.
3. Copy `.env.example` to `.env`; set `WANIMO_API_KEY` to a long random secret. Never commit `.env`.
4. If the model requires Hugging Face authentication, set `HF_TOKEN` in `.env`.
5. From this directory run:

   ```bash
   docker compose up -d --build
   ```

6. Check `https://YOUR_HOST/health` for liveness and `/ready` for model readiness. Put a TLS reverse proxy/load balancer in front of port 8080 before exposing it to the public internet. Do not publish port 8000.
7. Test the protected API:

   ```bash
   curl https://YOUR_HOST/v1/chat/completions \
     -H "Authorization: Bearer YOUR_WANIMO_API_KEY" \
     -H "Content-Type: application/json" \
     -d '{"messages":[{"role":"user","content":"Explain a Python decorator with an example."}]}'
   ```

## API

- `GET /health`: public liveness check.
- `GET /ready`: model-server readiness check.
- `GET /v1/models`: authenticated model listing.
- `POST /v1/chat/completions`: authenticated OpenAI-compatible chat endpoint, including streaming.

The gateway injects Wanimo's coding-focused system instruction and selects the model from server configuration; it does not trust a model override sent by the phone. The model endpoint is private to the Docker network. The API key must be stored in Android's protected app configuration for production; do not hard-code it into a public repository or APK. Prefer per-user short-lived tokens from an authentication service before public rollout.

## Important boundaries

This is the first deployable inference core, not a claim that a GPU host has already been provisioned or that the service is online. It does not yet include user accounts, quotas/billing, persistent conversation storage, multimodal vision/audio processing, or a remote code-execution sandbox. Do not expose arbitrary shell execution through the gateway. The existing task agent remains approval-gated and must be integrated separately.

Before calling Wanimo production-ready, connect the Android client to the deployed HTTPS endpoint and run end-to-end tests from a real phone. Also run a held-out coding evaluation; an HTTP 200 response alone does not prove answer quality.

## Cloudflare Workers AI deployment (hardware-free starting point)

The Cloudflare Worker is the initial online gateway and can call a Workers AI model without a separately managed GPU server. It exposes the same mobile-facing routes:

- `GET /health` and `GET /ready`
- `GET /v1/models` (Bearer-authenticated)
- `POST /v1/chat/completions` (Bearer-authenticated; streaming supported)

### Deploy

1. Install Node.js 22 and authenticate Wrangler with your Cloudflare account: `npx wrangler login`.
2. From `engine/`, install dependencies: `npm install`.
3. Set the API secret without committing it: `npx wrangler secret put WANIMO_API_KEY`.
4. Confirm the model ID in the current Workers AI model catalogue, then set `WANIMO_MODEL_ID` in `wrangler.toml` if needed.
5. Deploy: `npm run deploy`.
6. Verify `https://wanimo-core-engine.<your-subdomain>.workers.dev/health`, then test the authenticated chat endpoint.

The initial model setting is configurable and must be checked against the account's current Workers AI catalogue and limits before real use. Cloudflare handles inference; this Worker is the API/security layer. The legacy FastAPI + vLLM Docker service remains available as the migration path to a dedicated GPU host.

### Security and limitations

Set `WANIMO_API_KEY` as a Worker secret, never as a plain-text variable or source file. The shared key is suitable only for initial private testing; a public Android release needs authenticated user sessions and short-lived server-issued tokens because any shared key embedded in an APK can be extracted. Add per-user quotas/rate limiting before wider release. Do not store private conversations in logs by default.

# Deploy Wanimo Core Worker

## Cloudflare dashboard Git deployment settings

Connect repository `bensonwanimo92-coder/Bot.py`, then use these exact settings:

- Production branch: `wanimo-core-engine`
- Root directory: `engine`
- Framework preset: `None` / `Other`
- Build command: leave empty
- Build output directory: leave empty
- Deploy command: `npx wrangler deploy`

Do not set the repository root as the Worker root. The Wrangler configuration is `engine/wrangler.toml`; Cloudflare must run Wrangler from the `engine` directory. If Cloudflare offers a separate install command, use `npm install`.

## What this deploys

The Cloudflare Worker gateway in this directory. It uses the Workers AI binding configured in `wrangler.toml`. It does not upload or host the 3 GB training engine; R2 is for model artifacts and checkpoints.

## One-time setup

1. Open the Cloudflare dashboard and select the account that owns the `wanimo-models` R2 bucket.
2. Connect the Git repository using the settings above.
3. Ensure the Workers AI binding named `AI` is enabled. It is declared in `wrangler.toml`.
4. Generate a strong random private-test key and add it as the Worker secret named `WANIMO_API_KEY`. Do not commit it or paste it into chat.
5. Deploy the Worker.

## CLI alternative

From the repository's `engine` directory, with Wrangler authenticated to the correct Cloudflare account:

```bash
npm install
npx wrangler secret put WANIMO_API_KEY
npx wrangler deploy
```

When prompted for the secret, paste the generated key into the terminal prompt, not into source code.

## Verify deployment

Replace the hostname with the Worker URL shown by Cloudflare:

```bash
curl -i https://YOUR-WORKER.workers.dev/health
curl -i https://YOUR-WORKER.workers.dev/ready
```

A successful `/health` response proves the Worker is reachable, not that inference is working. Then test an authenticated request to `/v1/chat/completions` using the private-test key.

## Security boundary

The current Worker accepts one shared bearer secret. This is only for private testing. Do not distribute an APK containing that key. Before public release, replace this with user authentication that issues short-lived tokens and enforce per-user limits. Never expose the Cloudflare account API token or R2 secret to the Android app.

## Model hosting boundary

Workers AI currently supplies hosted inference for the configured model. The trained Wanimo checkpoints in R2 are not automatically loaded by this Worker. A separate GPU inference host and adapter are required before the custom-trained checkpoint can serve requests.

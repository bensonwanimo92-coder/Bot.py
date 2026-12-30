# Engine security checklist

- Use HTTPS only; terminate TLS at a maintained reverse proxy or managed load balancer.
- Set a unique high-entropy `WANIMO_API_KEY`; rotate it if exposed. Never place secrets in Git, logs, model prompts, or screenshots.
- Keep vLLM port 8000 private. Only the gateway should reach it.
- Restrict inbound server traffic to HTTPS and administrative access from trusted IPs.
- Use per-user authentication, rate limits, quotas and abuse monitoring before inviting public users. A shared app-wide key in an APK is extractable and is only suitable for an initial private test.
- Keep model weights and Hugging Face cache on persistent private storage.
- Do not log request bodies by default; prompts can contain proprietary code and secrets.
- Keep `WANIMO_TOOL_RUNNER_ISOLATED=false` until a disposable, resource-limited workspace runner is provisioned. The API refuses task execution unless isolation is explicitly enabled and a workspace is configured.
- The current workspace runner only supports file listing/reading, code search and allow-listed tests. Run it in a separate container with CPU, memory, process, time, filesystem and network limits; never mount production secrets. Never run model-generated shell commands inside the API or model containers.
- The current task `scope` parameter is a prototype partition key, not verified user identity. Bind scope from authenticated user claims before multi-user exposure.
- Back up configuration and model manifests, not plaintext API keys.

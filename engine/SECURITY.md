# Engine security checklist

- Use HTTPS only; terminate TLS at a maintained reverse proxy or managed load balancer.
- Set a unique high-entropy `WANIMO_API_KEY`; rotate it if exposed. Never place secrets in Git, logs, model prompts, or screenshots.
- Keep vLLM port 8000 private. Only the gateway should reach it.
- Restrict inbound server traffic to HTTPS and administrative access from trusted IPs.
- Use per-user authentication, rate limits, quotas and abuse monitoring before inviting public users. A shared app-wide key in an APK is extractable and is only suitable for an initial private test.
- Keep model weights and Hugging Face cache on persistent private storage.
- Do not log request bodies by default; prompts can contain proprietary code and secrets.
- Add an isolated execution worker before enabling code execution. Never run model-generated shell commands inside the API or model containers.
- Back up configuration and model manifests, not plaintext API keys.

# Wanimo model package

This directory is the staging location for the selected, licensed, quantized model artifacts. Keep large training checkpoints in durable object storage; only the inference-ready package belongs here.

The complete package limit is **3 GiB (3 × 1024³ bytes)**. Build and verify its SHA-256 manifest before upload:

```bash
python -m wanimo_core.artifacts --root engine/model --output engine/model/manifest.json
```

The command fails if the package exceeds the budget, rejects symlinks, and records each included file's size and SHA-256 digest. Model weights are not yet included: the final model must be chosen using license, coding evaluation, quantization quality, runtime compatibility and available inference hardware—not size alone.

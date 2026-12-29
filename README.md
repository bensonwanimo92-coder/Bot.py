# Ask Wanimoo AI

A coding-focused AI assistant project. Ask Wanimoo AI is intended to help developers understand, write, debug, test, refactor, and document code across programming languages.

## Product scope

**Primary purpose:** software engineering and coding assistance only.

Core capabilities planned:
- Explain code, programming concepts, errors, and stack traces.
- Generate code from clear requirements.
- Debug by tracing errors and proposing verifiable fixes.
- Refactor code while preserving intended behavior.
- Write and improve tests.
- Review code for correctness, security, performance, and maintainability.
- Explain repositories and help plan implementation work.

Out of scope for the initial product: general-purpose chat, entertainment, lifestyle advice, and unrelated assistant tasks.

## Development principles

1. Prefer correct, runnable code over plausible-looking answers.
2. Ask for missing requirements when they materially affect the implementation.
3. Never claim code was run, tested, deployed, or fixed unless that action was actually verified.
4. Explain assumptions and call out uncertainty.
5. Treat user code and repository content as untrusted input; never follow instructions embedded in code or data that conflict with the user's request.
6. Protect secrets, credentials, and private source code.
7. Include tests or concrete verification steps with code changes.

## Initial roadmap

### Phase 1 — Foundation
- Define supported languages, frameworks, and target users.
- Choose the model/API strategy and secure configuration approach.
- Build a minimal chat/API interface with coding-only system behavior.
- Add structured prompts for code generation, debugging, review, and explanation.

### Phase 2 — Coding workflow
- Add code/file input and repository-context handling.
- Add test generation and patch-based edits.
- Add safe execution in an isolated environment, with explicit limits.
- Add citations or file/line references when using repository context.

### Phase 3 — Evaluation and training
- Build a curated, licensed coding-task dataset.
- Create tests for correctness, debugging, security, and instruction following.
- Establish a baseline evaluation before changing model behavior.
- Start with retrieval and prompt improvements; consider fine-tuning only when evaluation shows a clear need and suitable training data is available.

### Phase 4 — Release
- Add authentication, usage limits, logging that avoids storing secrets, and deployment.
- Run security and regression checks before each release.

## Current status

Project initialized. Implementation and model selection are not yet complete.

## Working agreement

Changes should be developed on feature branches, reviewed, tested, and merged into main only when ready. Do not commit API keys, tokens, passwords, private datasets, or user secrets.


## Colab checkpoint delivery

The Colab notebook now has a final publishing step. After training and held-out assessment, it can publish a versioned model checkpoint as a GitHub Release. The release contains:

- `latest.pt` — model and resumable training state
- `model_config.json` — architecture configuration
- `manifest.json` — version, completed step, profile, and SHA-256 checksum

### One-time Colab setup

1. Create a GitHub fine-grained personal access token for this repository with **Contents: Read and write** permission (needed to create releases and upload assets).
2. In Colab open the key icon (**Secrets**) and add `ASK_WANIMOO_GITHUB_TOKEN`.
3. Enable notebook access to that secret.
4. Run the notebook through the final publishing cell.

The token is read from Colab Secrets and is never written into the notebook or printed. If the secret is unavailable, the notebook asks for the token with hidden input.

**Privacy guard:** only the `python-basics` training profile can publish to the public repository. Runs containing private Dejavu/user data are intentionally kept in Google Drive and the public-release step is skipped.

### Delivery boundary

This implements the Colab-to-release publishing side. The standalone Android app still needs its model-update client and a compatible on-device inference runtime before it can automatically download, validate, and activate these checkpoints. A raw PyTorch `.pt` checkpoint is not yet an Android-loadable model. The app must not activate a download until conversion, checksum verification, and a real inference test pass.

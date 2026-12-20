# First model baseline

This is the first runnable engineering baseline for Ask Wanimoo AI.

## Setup
Use Python 3.10+ in a virtual environment, then install dependencies with:
python -m pip install -r requirements.txt

## Verify
pytest -q
python -m model.train --steps 20
python -m model.generate --prompt "def add(a, b):"

The shipped training corpus is tiny synthetic data used only to test forward and backward passes, optimization, checkpoint writing, and generation. It is not sufficient to create a capable coding assistant. The baseline tokenizer is reversible byte-level encoding; a learned BPE tokenizer is a later milestone.

Training uses CUDA when available and otherwise CPU. Checkpoints are written to the ignored artifacts directory and should not be committed.

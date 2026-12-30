import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
import torch

from model.config import ModelConfig
from model.transformer import WanimooTransformer
from model.promote import validate_candidate, upload_candidate


def make_candidate(tmp_path: Path):
    config = ModelConfig()
    model = WanimooTransformer(config)
    torch.save({
        "model_config": config.to_dict(),
        "model_state": model.state_dict(),
        "step": 25,
        "corpus_sha256": "a" * 64,
    }, tmp_path / "latest.pt")
    (tmp_path / "model_config.json").write_text(
        json.dumps(config.to_dict()), encoding="utf-8"
    )
    evaluation = tmp_path / "evaluation.json"
    evaluation.write_text(json.dumps({
        "mean_loss": 2.5, "tokens_scored": 400, "next_token_accuracy": 0.2
    }), encoding="utf-8")
    return evaluation


def test_candidate_manifest_checks_model_and_hashes(tmp_path: Path):
    evaluation = make_candidate(tmp_path)
    manifest = validate_candidate(tmp_path, evaluation)
    assert manifest["step"] == 25
    assert manifest["version"].startswith("step-25-")
    assert manifest["files"]["latest.pt"]["sha256"]
    assert manifest["evaluation"]["tokens_scored"] == 400


def test_production_requires_explicit_approval_and_threshold(tmp_path: Path):
    evaluation = make_candidate(tmp_path)
    with pytest.raises(ValueError, match="Production requires"):
        upload_candidate(tmp_path, evaluation, "production")


def test_validation_loss_gate_blocks_poor_candidate(tmp_path: Path):
    evaluation = make_candidate(tmp_path)
    with pytest.raises(ValueError, match="exceeds promotion limit"):
        validate_candidate(tmp_path, evaluation, max_validation_loss=2.0)


def test_mismatched_model_config_is_rejected(tmp_path: Path):
    evaluation = make_candidate(tmp_path)
    (tmp_path / "model_config.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="do not match"):
        validate_candidate(tmp_path, evaluation)


def test_private_checkpoint_cannot_be_promoted_to_shared_production(tmp_path: Path):
    evaluation = make_candidate(tmp_path)
    with pytest.raises(ValueError, match="Private/user-specific"):
        upload_candidate(tmp_path, evaluation, "production",
                         max_validation_loss=3.0, production_approved=True,
                         private_data=True)

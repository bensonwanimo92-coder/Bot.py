import json

import torch

from model.config import ModelConfig
from model.tokenizer import ByteTokenizer
from model.train import make_splits, load_text
from model.transformer import WanimooTransformer


def test_byte_tokenizer_round_trip():
    tok = ByteTokenizer()
    source = "def karibu(name):\n    return f'Hello {name}!'\n"
    assert tok.decode(tok.encode(source)) == source


def test_forward_and_loss():
    cfg = ModelConfig(block_size=32, n_embd=32, n_heads=4, n_layers=2, dropout=0.0)
    model = WanimooTransformer(cfg)
    ids = torch.randint(0, cfg.vocab_size, (2, 16))
    logits, loss = model(ids, ids)
    assert logits.shape == (2, 16, cfg.vocab_size)
    assert loss is not None and torch.isfinite(loss)


def test_generation_length():
    cfg = ModelConfig(block_size=32, n_embd=32, n_heads=4, n_layers=1, dropout=0.0)
    model = WanimooTransformer(cfg)
    result = model.generate(torch.tensor([[256, ord("h")]]), max_new_tokens=3)
    assert result.shape == (1, 5)


def test_jsonl_corpus_loading(tmp_path):
    path = tmp_path / "corpus.jsonl"
    path.write_text(
        json.dumps({"code": "def first(): pass"}) + "\n" +
        json.dumps({"text": "def second(): pass"}) + "\n",
        encoding="utf-8",
    )
    assert "def first" in load_text(str(path))
    assert "def second" in load_text(str(path))


def test_train_validation_split_is_nonempty():
    train, validation = make_splits(ByteTokenizer(), block_size=32)
    assert len(train) > 33
    assert len(validation) > 33

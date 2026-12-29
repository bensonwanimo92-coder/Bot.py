from dataclasses import asdict, dataclass

@dataclass
class ModelConfig:
    vocab_size: int = 259
    block_size: int = 128
    n_embd: int = 128
    n_heads: int = 4
    n_layers: int = 2
    dropout: float = 0.1
    def to_dict(self): return asdict(self)

@dataclass
class TrainConfig:
    batch_size: int = 8
    max_steps: int = 300
    learning_rate: float = 3e-4
    weight_decay: float = 0.1
    eval_interval: int = 50
    seed: int = 42
    output_dir: str = "artifacts"

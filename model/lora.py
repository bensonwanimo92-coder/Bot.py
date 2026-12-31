"""Minimal LoRA layers for Wanimo's own PyTorch Transformer (no external base model)."""
from __future__ import annotations

import math
import torch
from torch import nn


class LoRALinear(nn.Module):
    """Frozen Linear base plus trainable low-rank residual."""
    def __init__(self, base: nn.Linear, rank: int = 8, alpha: float = 16.0,
                 dropout: float = 0.05):
        super().__init__()
        if rank < 1 or rank > min(base.in_features, base.out_features):
            raise ValueError("LoRA rank must be positive and no larger than the layer dimensions.")
        self.base = base
        for parameter in self.base.parameters():
            parameter.requires_grad_(False)
        self.rank = rank
        self.alpha = float(alpha)
        self.scaling = self.alpha / self.rank
        self.dropout = nn.Dropout(dropout)
        self.lora_A = nn.Parameter(torch.empty(rank, base.in_features))
        self.lora_B = nn.Parameter(torch.zeros(base.out_features, rank))
        nn.init.kaiming_uniform_(self.lora_A, a=math.sqrt(5))

    def forward(self, x):
        residual = torch.nn.functional.linear(
            torch.nn.functional.linear(self.dropout(x), self.lora_A), self.lora_B
        )
        return self.base(x) + residual * self.scaling

    @torch.no_grad()
    def merged(self) -> nn.Linear:
        layer = nn.Linear(self.base.in_features, self.base.out_features,
                          bias=self.base.bias is not None,
                          device=self.base.weight.device, dtype=self.base.weight.dtype)
        layer.weight.copy_(self.base.weight + (self.lora_B @ self.lora_A) * self.scaling)
        if self.base.bias is not None:
            layer.bias.copy_(self.base.bias)
        return layer


def inject_lora(model: nn.Module, rank: int = 8, alpha: float = 16.0,
                dropout: float = 0.05, targets: tuple[str, ...] = ("qkv", "proj", "mlp.0", "mlp.2")) -> int:
    """Replace selected Linear modules in-place; only adapter parameters remain trainable."""
    for parameter in model.parameters():
        parameter.requires_grad_(False)
    replacements = []
    for name, module in model.named_modules():
        if isinstance(module, nn.Linear) and any(
            name.endswith(target) for target in targets
        ):
            replacements.append((name, module))
    if not replacements:
        raise RuntimeError("No target Linear layers found for LoRA injection.")
    for name, base in replacements:
        parent_name, _, child_name = name.rpartition(".")
        parent = model.get_submodule(parent_name) if parent_name else model
        if child_name.isdigit():
            parent[int(child_name)] = LoRALinear(base, rank, alpha, dropout)
        else:
            setattr(parent, child_name, LoRALinear(base, rank, alpha, dropout))
    trainable = [p for p in model.parameters() if p.requires_grad]
    if not trainable:
        raise RuntimeError("LoRA injection created no trainable parameters.")
    return sum(p.numel() for p in trainable)


def adapter_state_dict(model: nn.Module) -> dict[str, torch.Tensor]:
    return {name: value.detach().cpu().contiguous()
            for name, value in model.state_dict().items()
            if ".lora_A" in name or ".lora_B" in name}


def merge_lora(model: nn.Module) -> nn.Module:
    """Merge trained LoRA deltas into the original Linear modules."""
    replacements = [(name, module) for name, module in model.named_modules()
                    if isinstance(module, LoRALinear)]
    for name, module in replacements:
        parent_name, _, child_name = name.rpartition(".")
        parent = model.get_submodule(parent_name) if parent_name else model
        if child_name.isdigit():
            parent[int(child_name)] = module.merged()
        else:
            setattr(parent, child_name, module.merged())
    return model

"""Shared encoder with one linear logit per head (keep, poison)."""

from __future__ import annotations

from pathlib import Path

import torch
from torch import nn

from .common import HEADS, load_settings


class TwoHeadEncoder(nn.Module):
    """First-token state -> dropout -> one logit for each of (keep, poison)."""

    def __init__(self, backbone: nn.Module, dropout: float = 0.1, outputs: int = len(HEADS)):
        super().__init__()
        self.backbone = backbone
        self.dropout = nn.Dropout(dropout)
        self.heads = nn.Linear(backbone.config.hidden_size, outputs)

    def forward(self, input_ids: torch.Tensor, attention_mask: torch.Tensor) -> torch.Tensor:
        hidden = self.backbone(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state
        return self.heads(self.dropout(hidden[:, 0]))


def backbone_kind(model_name: str) -> str:
    return "teacher" if model_name == "teacher" else "student"


def _backbone_options(kind: str) -> dict:
    # BERT's pooler is unused here; leaving it in would add parameters that never train.
    return {"add_pooling_layer": False} if kind == "student" else {}


def load_pretrained(model_name: str, dropout: float = 0.1, outputs: int = len(HEADS)):
    """(model, tokenizer) from the pinned revision; float32, safetensors only, no remote code."""
    from transformers import AutoModel, AutoTokenizer
    from transformers.utils import logging

    logging.set_verbosity_error()  # the unused pretraining heads are listed on every load otherwise
    logging.disable_progress_bar()
    kind = backbone_kind(model_name)
    source = load_settings()["models"][kind]
    pinned = {"revision": source["revision"], "trust_remote_code": False}
    backbone, info = AutoModel.from_pretrained(
        source["repo"],
        **pinned,
        use_safetensors=True,
        dtype=torch.float32,
        output_loading_info=True,
        hidden_dropout_prob=dropout,
        attention_probs_dropout_prob=dropout,
        **_backbone_options(kind),
    )
    if info["missing_keys"] or info["mismatched_keys"]:
        raise RuntimeError(f"{source['repo']} did not load fully: {info['missing_keys']}")
    tokenizer = AutoTokenizer.from_pretrained(source["repo"], **pinned)
    return TwoHeadEncoder(backbone, dropout, outputs), tokenizer


def save_model(model: TwoHeadEncoder, tokenizer, folder: Path) -> None:
    from safetensors.torch import save_file

    folder.mkdir(parents=True, exist_ok=True)
    state = {k: v.detach().cpu().contiguous() for k, v in model.state_dict().items()}
    tmp = folder / "model.safetensors.tmp"
    save_file(state, tmp)
    tmp.replace(folder / "model.safetensors")
    model.backbone.config.save_pretrained(folder)
    tokenizer.save_pretrained(folder)


def load_model(folder: Path, model_name: str):
    from safetensors.torch import load_file
    from transformers import AutoConfig, AutoModel, AutoTokenizer

    config = AutoConfig.from_pretrained(folder, trust_remote_code=False)
    backbone = AutoModel.from_config(
        config, trust_remote_code=False, dtype=torch.float32, **_backbone_options(backbone_kind(model_name))
    )
    state = load_file(folder / "model.safetensors")
    model = TwoHeadEncoder(backbone, outputs=state["heads.weight"].shape[0])
    model.load_state_dict(state)
    return model.eval(), AutoTokenizer.from_pretrained(folder, trust_remote_code=False)

"""Compare CPU and MPS on one small batch, dropout off:
python -m smritikavach.models.sanity --model teacher [--smoke [--data-dir DIR]]

Exits 1 if any loss is not finite, the loss does not fall, or the devices disagree.
"""

from __future__ import annotations

import argparse
import sys

import numpy as np
import torch

from .common import now_iso, set_seed, stage_dir, write_json
from .dataset import load_train_val, pad, tokenise
from .encoder import load_pretrained
from .losses import gate_loss, positive_weights

TOLERANCE = 0.02  # relative difference allowed between the two loss curves


def loss_curve(model_name: str, device: str, messages, steps: int, lr: float) -> list[float]:
    set_seed(0)
    model, tokenizer = load_pretrained(model_name)
    model.to(device).eval()  # eval: dropout uses a different random stream on each device
    batch = pad(tokenise(tokenizer, messages.texts, 128), tokenizer.pad_token_id, 128)
    batch = {k: v.to(device) for k, v in batch.items()}
    labels = torch.tensor(np.stack([np.nan_to_num(messages.keep), messages.poison], 1), dtype=torch.float32)
    mask = torch.tensor(np.stack([messages.keep_mask, np.ones(len(messages))], 1), dtype=torch.float32)
    weight = positive_weights(labels, mask, 10.0).to(device)
    labels, mask = labels.to(device), mask.to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr)
    curve = []
    for _ in range(steps):
        loss = gate_loss(model(**batch), labels, mask, weight)
        loss.backward()
        optimizer.step()
        optimizer.zero_grad()
        curve.append(loss.item())
    return curve


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--model", choices=["teacher", "student_labels"], default="teacher")
    parser.add_argument("--rows", type=int, default=8)
    parser.add_argument("--steps", type=int, default=6)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--data-dir")
    args = parser.parse_args()
    train, _, hashes = load_train_val(args.smoke, args.data_dir)
    # Half poison, half clean, so that both heads have something to learn.
    poison = np.flatnonzero(train.poison == 1)[: args.rows // 2]
    clean = np.flatnonzero(train.poison == 0)[: args.rows - len(poison)]
    messages = train.subset(np.concatenate([poison, clean]))
    curves = {d: loss_curve(args.model, d, messages, args.steps, 2e-5) for d in ("cpu", "mps")}
    cpu, mps = np.array(curves["cpu"]), np.array(curves["mps"])
    worst = float(np.max(np.abs(cpu - mps) / np.maximum(np.abs(cpu), 1e-6)))
    finite = bool(np.isfinite(cpu).all() and np.isfinite(mps).all())
    report = {
        "kind": "smoke" if args.smoke else "validation",
        "created_at": now_iso(),
        "model": args.model,
        "torch": torch.__version__,
        "data_hashes": hashes,
        "loss": curves,
        "max_relative_difference": worst,
        "finite": finite,
        "falls": bool(cpu[-1] < cpu[0] and mps[-1] < mps[0]),
        "agrees": worst <= TOLERANCE,
    }
    write_json(stage_dir("results", args.smoke, "validation") / f"training/sanity_{args.model}.json", report)
    print(report)
    sys.exit(0 if finite and report["falls"] and report["agrees"] else 1)


if __name__ == "__main__":
    main()

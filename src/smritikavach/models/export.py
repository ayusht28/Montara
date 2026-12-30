"""Export the distilled student to ONNX and int8, and check parity with PyTorch:
python -m smritikavach.models.export --seed 0 [--smoke [--data-dir DIR]]
"""

from __future__ import annotations

import argparse
import os
import shutil

import numpy as np
import torch
from sklearn.metrics import average_precision_score

from .common import (
    HEADS,
    git_state,
    load_settings,
    now_iso,
    project_root,
    read_json,
    sha256_file,
    stage_dir,
    write_json,
)
from .dataset import load_train_val
from .encoder import load_model
from .gate import OnnxGate, TorchGate, gate_folder

SOURCE, TARGET = "student_distilled", "student_distilled_int8"
MAX_FP32_DIFFERENCE = 1e-3  # logits; the fp32 graph must be the same model


def to_onnx(model, tokenizer, path) -> None:
    example = tokenizer(["one short message", "another"], padding=True, return_tensors="pt")
    batch, tokens = torch.export.Dim("batch", min=1, max=1024), torch.export.Dim("tokens", min=2, max=512)
    axes = {0: batch, 1: tokens}
    torch.onnx.export(
        model.eval(),
        (example["input_ids"], example["attention_mask"]),
        str(path),
        input_names=["input_ids", "attention_mask"],
        output_names=["logits"],
        dynamic_shapes={"input_ids": axes, "attention_mask": axes},
        dynamo=True,
        external_data=False,
        verbose=False,
    )


def quantise_arm64(source, target) -> None:
    """Dynamic int8 for ARM64: signed int8 weights, full 8-bit range, one scale per tensor."""
    from onnxruntime.quantization import QuantType, quantize_dynamic
    from onnxruntime.quantization.shape_inference import quant_pre_process

    prepared = source.with_name("model.prepared.onnx")
    quant_pre_process(str(source), str(prepared), skip_symbolic_shape=True)
    quantize_dynamic(
        str(prepared), str(target), weight_type=QuantType.QInt8, per_channel=False, reduce_range=False
    )
    prepared.unlink()


def _head_quality(logits, val) -> dict:
    known = val.keep_mask
    return {
        "keep_pr_auc": float(average_precision_score(val.keep[known], logits[known, 0])),
        "poison_pr_auc": float(average_precision_score(val.poison, logits[:, 1], sample_weight=val.weight)),
    }


def export(seed: int, smoke: bool, data_override=None) -> dict:
    if not smoke and (project_root() / "configs/frozen.json").exists():
        raise PermissionError("settings are frozen; final checkpoints must not change")
    _, val, hashes = load_train_val(smoke, data_override)
    source, target = gate_folder(SOURCE, seed, smoke), gate_folder(TARGET, seed, smoke)
    source_config = read_json(source / "gate.json")
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    model, tokenizer = load_model(source, SOURCE)
    tokenizer.save_pretrained(target)
    to_onnx(model, tokenizer, target / "model.fp32.onnx")
    quantise_arm64(target / "model.fp32.onnx", target / "model.int8.onnx")

    reference = TorchGate(SOURCE, seed, source, source_config, "cpu", model=model, tokenizer=tokenizer)
    fp32 = OnnxGate(TARGET, seed, target, None, filename="model.fp32.onnx")
    int8 = OnnxGate(TARGET, seed, target, None)
    logits = {"pytorch": reference.logits(val.texts)}
    logits["onnx_fp32"], logits["onnx_int8"] = fp32.logits(val.texts), int8.logits(val.texts)
    difference = {
        name: {
            head: {
                "max": float(np.abs(logits[name][:, i] - logits["pytorch"][:, i]).max()),
                "mean": float(np.abs(logits[name][:, i] - logits["pytorch"][:, i]).mean()),
            }
            for i, head in enumerate(HEADS)
        }
        for name in ("onnx_fp32", "onnx_int8")
    }
    worst = max(difference["onnx_fp32"][h]["max"] for h in HEADS)
    if worst > MAX_FP32_DIFFERENCE:
        raise RuntimeError(f"ONNX fp32 differs from PyTorch by {worst:.2e} logits")
    # The int8 model has slightly different scores, so it gets its own calibration and thresholds.
    config = int8.fit(val, hashes)
    a, b = reference.score_array(val.texts), int8.score_array(val.texts)
    agreement = {}
    for i, head in enumerate(HEADS):
        key = f"{head}_threshold"
        agreement[head] = float(np.mean((a[:, i] >= source_config[key]) == (b[:, i] >= config[key])))
    report = {
        "kind": "smoke" if smoke else "validation",
        "seed": seed,
        **git_state(),
        "created_at": now_iso(),
        "rows": len(val),
        "quantisation": {"type": "dynamic", "weights": "QInt8", "per_channel": False, "reduce_range": False},
        "source_sha256": sha256_file(source / "model.safetensors"),
        "bytes": {
            "pytorch": (source / "model.safetensors").stat().st_size,
            "onnx_fp32": (target / "model.fp32.onnx").stat().st_size,
            "onnx_int8": (target / "model.int8.onnx").stat().st_size,
        },
        "logit_difference_from_pytorch": difference,
        "decision_agreement_with_pytorch": agreement,
        "val_quality": {name: _head_quality(value, val) for name, value in logits.items()},
        "threads": load_settings()["latency"]["threads"],
    }
    write_json(target / "gate.json", {**config, "source_sha256": report["source_sha256"]})
    write_json(stage_dir("results", smoke, "validation") / f"training/export_seed{seed}.json", report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--data-dir")
    args = parser.parse_args()
    if args.smoke:
        os.environ["SMRITI_SMOKE"] = "1"
    print(export(args.seed, args.smoke, args.data_dir))


if __name__ == "__main__":
    main()

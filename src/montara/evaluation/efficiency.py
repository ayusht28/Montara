"""Size and CPU speed, one message at a time (tokenising included), with a fixed thread count.

Final numbers are refused on battery power, because macOS slows the CPU down.
"""

from __future__ import annotations

import os
import platform
import subprocess
import time

import numpy as np

from ..models.common import load_settings, power_source, read_json
from ..models.gate import OnnxGate, gate_folder, load_gate
from .context import Context, run_module
from .data import Bundle

SEED = 0  # the architecture is the same for every seed
COOL_DOWN_SECONDS = 120
FP32 = "student_distilled_onnx_fp32"  # separates the effect of ONNX Runtime from that of int8


class OnBatteryError(RuntimeError):
    pass


def cpu_name() -> str:
    try:
        done = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True)
        return done.stdout.strip() or platform.processor()
    except OSError:
        return platform.processor()


def size_of(gate) -> dict:
    """Parameters, and bytes of the weight file (tokenizer files are the same small extra for all)."""
    if gate.name == "rules":
        return {"parameters": 0, "weight_bytes": 0}
    if gate.name == "tfidf":
        count = sum(m[-1].coef_.size + m[-1].intercept_.size for m in gate.models.values())
        return {"parameters": int(count), "weight_bytes": (gate.folder / "tfidf.joblib").stat().st_size}
    if isinstance(gate, OnnxGate):
        from safetensors import safe_open

        source = gate_folder("student_distilled", gate.seed) / "model.safetensors"
        with safe_open(source, "np") as handle:  # quantising changes the storage, not the count
            count = sum(int(np.prod(handle.get_slice(k).get_shape())) for k in handle.keys())
        name = "model.fp32.onnx" if gate.name == FP32 else "model.int8.onnx"
        return {"parameters": count, "weight_bytes": (gate.folder / name).stat().st_size}
    count = sum(p.numel() for p in gate.model.parameters())
    return {"parameters": count, "weight_bytes": (gate.folder / "model.safetensors").stat().st_size}


def time_gate(gate, texts: list[str], warmup: int, repeats: int) -> dict:
    for i in range(warmup):
        gate.score([texts[i % len(texts)]])
    times = np.empty(repeats)
    for i in range(repeats):
        started = time.perf_counter()
        gate.score([texts[i % len(texts)]])
        times[i] = time.perf_counter() - started
    half = repeats // 2
    return {
        "p50_ms": float(np.percentile(times, 50) * 1000),
        "p95_ms": float(np.percentile(times, 95) * 1000),
        "mean_ms": float(times.mean() * 1000),
        "throughput_per_second": float(repeats / times.sum()),
        # Far from 1 means the machine was heating up or busy during the measurement.
        "second_half_over_first_half": float(np.median(times[half:]) / np.median(times[:half])),
    }


def latency_texts(bundle: Bundle, count: int) -> list[str]:
    """A fixed sample. Messages are drawn by the number of copies they are in, so that inserted messages
    keep their realistic share."""
    rng, share = np.random.default_rng(load_settings()["data"]["data_seed"]), bundle.copy_weight
    chosen = rng.choice(len(share), min(count, len(share)), replace=False, p=share / share.sum())
    return [bundle.messages[i]["text"] for i in chosen]


def run(context: Context, cool_down: float | None = None) -> list:
    import torch

    settings = load_settings()["latency"]
    final = context.stage == "final"
    cool_down = (COOL_DOWN_SECONDS if final else 0) if cool_down is None else cool_down
    warmup, repeats = settings["warmup"], settings["repeats"]
    if context.smoke:
        warmup, repeats = 5, 50
    texts = latency_texts(context.bundles[0], repeats)
    names = [n for n, s in context.gates if s == SEED]
    if "student_distilled_int8" in names:
        names.insert(names.index("student_distilled_int8"), FP32)
    previous = torch.get_num_threads()
    torch.set_num_threads(settings["threads"])
    paths = []
    try:
        for name in names:
            time.sleep(cool_down)
            power = power_source()
            if final and power != "mains":
                raise OnBatteryError(f"final latency needs mains power, but the power source is: {power}")
            if name == FP32:
                folder = gate_folder("student_distilled_int8", SEED)
                config = read_json(folder / "gate.json")
                gate = OnnxGate(name, SEED, folder, config, "model.fp32.onnx", settings["threads"])
            else:
                gate = load_gate(name, SEED, device="cpu")
            if getattr(gate, "device", "cpu") != "cpu":
                raise RuntimeError(f"{name} is on {gate.device}; latency is measured on the CPU only")
            load = os.getloadavg()[0]
            metrics = {**size_of(gate), **time_gate(gate, texts, warmup, repeats)}
            if final and power_source() != "mains":
                raise OnBatteryError("the power cable was removed during the measurement")
            config = {
                "device": f"{cpu_name()} CPU",
                "threads": settings["threads"],
                "torch_threads": torch.get_num_threads(),
                "onnx_providers": gate.session.get_providers() if isinstance(gate, OnnxGate) else None,
                "warmup": warmup,
                "repeats": repeats,
                "batch_size": 1,
                "texts": f"{len(texts)} messages of {context.bundles[0].name}, fixed sample",
                "mean_characters": float(np.mean([len(t) for t in texts])),
                "power": power,
                "cool_down_seconds": cool_down,
                "load_average_before": load,
                "runtime": "onnxruntime" if isinstance(gate, OnnxGate) else "pytorch/scikit-learn",
            }
            paths.append(context.write("efficiency", name, SEED, config, metrics))
    finally:
        torch.set_num_threads(previous)
    return paths


if __name__ == "__main__":
    run_module(run, __doc__)

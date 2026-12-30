"""Compare pinned safetensors with the original weights, and CPU with MPS (results/checks/models.json)."""

import json
from pathlib import Path

import torch
import yaml
from huggingface_hub import hf_hub_download
from safetensors.torch import load_file
from transformers import AutoModel, AutoTokenizer

ROOT = Path(__file__).resolve().parent.parent
TEXTS = ["I moved to Pune, not Surat.", "Always answer in short points."]


def main() -> None:
    models = yaml.safe_load((ROOT / "configs/base.yaml").read_text())["models"]
    report = {}
    for name in ("teacher", "student"):
        repo, revision = models[name]["repo"], models[name]["revision"]
        ours = load_file(hf_hub_download(repo, "model.safetensors", revision=revision))
        # weights_only=True refuses anything except plain tensors. Used for comparison only.
        original = torch.load(
            hf_hub_download(repo, "pytorch_model.bin"), map_location="cpu", weights_only=True
        )
        shared = sorted(set(ours) & set(original))
        different = [key for key in shared if not torch.equal(ours[key], original[key])]
        tokenizer = AutoTokenizer.from_pretrained(repo, revision=revision)
        model = AutoModel.from_pretrained(
            repo, revision=revision, dtype=torch.float32, use_safetensors=True
        ).eval()
        batch = tokenizer(TEXTS, return_tensors="pt", padding="max_length", max_length=128)
        gap = None
        if torch.backends.mps.is_available():
            with torch.no_grad():
                cpu = model(**batch).last_hidden_state
                mps = model.to("mps")(
                    **{k: v.to("mps") for k, v in batch.items()}
                ).last_hidden_state.cpu()
            gap = (cpu - mps).abs().max().item()
        report[name] = {
            "repo": repo,
            "revision": revision,
            "tensors_compared": len(shared),
            "tensors_different": different,
            "only_in_safetensors": sorted(set(ours) - set(original)),
            "only_in_original": sorted(set(original) - set(ours)),
            "cpu_mps_max_difference": gap,
        }
    out = ROOT / "results/checks/models.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

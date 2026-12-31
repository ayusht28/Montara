#!/bin/bash
# Run this once after the project folder was renamed or moved:  bash scripts/after_rename.sh
# It builds .venv again from the pinned versions, because a .venv remembers its old folder, and then
# tests the import, the Kabir model and the app. The old .venv comes back if anything fails.
set -euo pipefail
cd "$(dirname "$0")/.."
. scripts/env.sh

python="${PYTHON:-python3.12}"
command -v "$python" >/dev/null || { echo "Python 3.12 is needed ($python was not found)"; exit 1; }
if [ -e .venv.old ]; then echo ".venv.old is still there from an earlier run; look at it and remove it first"; exit 1; fi

[ -d .venv ] && mv .venv .venv.old
restore() {
  code=$?
  if [ $code -ne 0 ]; then
    echo "FAILED. The old .venv is put back."
    rm -rf .venv
    if [ -d .venv.old ]; then mv .venv.old .venv; fi
  fi
  exit $code
}
trap restore EXIT

# Caches that only remember the old folder; they are made again when needed.
find src tests scripts -type d -name __pycache__ -prune -exec rm -rf {} +
rm -rf .ruff_cache .pytest_cache .cache/npm/_logs .cache/hf/xet/logs .cache/uv/interpreter-v*

echo "1/4 Building .venv from the pinned versions"
files=(-r requirements.txt)
if [ "$(uname -sm)" = "Darwin arm64" ]; then files+=(-r requirements-mlx.txt); fi
if command -v uv >/dev/null; then
  uv venv --quiet --python "$python" .venv
  uv pip install --quiet --python .venv/bin/python "${files[@]}"
  uv pip install --quiet --python .venv/bin/python --no-deps -e .
else
  "$python" -m venv .venv
  .venv/bin/python -m pip install --quiet "${files[@]}"
  .venv/bin/python -m pip install --quiet --no-deps -e .
fi

echo "2/4 Testing the import"
(cd / && env -u PYTHONPATH "$OLDPWD/.venv/bin/python" -c "import montara; print('    ', montara.__file__)")

echo "3/4 Testing Kabir against its saved test scores"
.venv/bin/python - <<'PY'
import json

from montara.models.distill import load_kabir

model = load_kabir()  # stops if the weights are not the evaluated ones
key = f"kabir/seed{model.seed}"
with open("data/processed/keep_test.jsonl", encoding="utf-8") as file:
    texts = {row["id"]: row["text"] for row in map(json.loads, file)}
with open("results/final/predictions/distillation.jsonl", encoding="utf-8") as file:
    rows = [json.loads(line) for line in file]
scores = model.keep([texts[row["id"]] for row in rows])
largest = max(abs(score - row[key]) for score, row in zip(scores, rows, strict=True))
print(f"     {len(rows)} messages, largest difference {largest:.1e}")
if largest > 1e-5:
    raise SystemExit("Kabir gives other scores than in the test")
PY

echo "4/4 Testing the app"
# A partial run of verify_all.py never ends with exit code 0, so the line of this one check is read.
result="$(.venv/bin/python scripts/verify_all.py --only 6 2>&1 || true)"
if ! grep -F "[ 6/11] PASS" <<<"$result"; then echo "$result"; exit 1; fi

rm -rf .venv.old
echo "Everything works in $(pwd)"

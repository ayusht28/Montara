# Source this before any command: keeps every cache inside the project.
_root="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")/.." && pwd)"
export HF_HOME="$_root/.cache/hf" HF_HUB_DISABLE_TELEMETRY=1 HF_HUB_DISABLE_IMPLICIT_TOKEN=1
export UV_CACHE_DIR="$_root/.cache/uv" PIP_CACHE_DIR="$_root/.cache/pip" npm_config_cache="$_root/.cache/npm"
export PLAYWRIGHT_BROWSERS_PATH="$_root/.cache/playwright" TORCH_HOME="$_root/.cache/torch" MPLCONFIGDIR="$_root/.cache/mpl"
export PYTORCH_ENABLE_MPS_FALLBACK=1 TOKENIZERS_PARALLELISM=false PYTHONPATH="$_root/src"

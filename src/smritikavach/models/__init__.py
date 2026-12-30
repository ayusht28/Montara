"""Gate models: training, distillation, export and loading."""

import os

# PyTorch reads this when it is first imported, and this file runs before any module that needs it.
os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")

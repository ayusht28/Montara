"""Evaluation. Only `evaluation.final` may load heldout data."""

import montara.models  # noqa: F401  (sets the MPS fallback flag before torch loads)

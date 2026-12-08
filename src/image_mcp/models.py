"""The single supported image model and its per-image price grid.

Only Nano Banana 3 (``gemini-nano-banana-3``) is used. Prices are Google's
standard list prices per generated image, which depend on the output size.
The ID and prices are env-overridable (``IMG_MODEL``, ``IMG_COST_8K``, ...) so
a rename or a price change never needs a code change. Pure stdlib so the tests
need no extras.
"""

from __future__ import annotations

import os

ALIAS = "nano-banana-3"
DEFAULT_MODEL_ID = "gemini-nano-banana-3"
LABEL = "Nano Banana 3"

DEFAULT_SIZE = "1K"
ALLOWED_SIZES = ("1K", "2K", "4K", "8K")
# Upscaling only makes sense to the large sizes; 8K needs a source of at
# least 2K-tier resolution (the API returns 400 otherwise).
UPSCALE_SIZES = ("4K", "8K")

# Standard (non-batch) price per output image, USD.
COSTS = {"1K": 0.0336, "2K": 0.0504, "4K": 0.113, "8K": 0.3402}

# Thinking levels the model accepts (the API default is medium).
THINKING_LEVELS = ("minimal", "medium", "high")
DEFAULT_THINKING = "high"


def model_id() -> str:
    return os.environ.get("IMG_MODEL") or DEFAULT_MODEL_ID


def cost_for(size: str = DEFAULT_SIZE) -> float:
    raw = os.environ.get(f"IMG_COST_{size.upper()}", "")
    try:
        return float(raw)
    except ValueError:
        return COSTS[size]


def resolve_size(value: str | None, allowed: tuple[str, ...] = ALLOWED_SIZES) -> str:
    """Normalize an image size (case-insensitive) to one of ``allowed``;
    ``None``/empty means the default. Raises ``ValueError`` on anything else."""
    if value is None or not value.strip():
        return DEFAULT_SIZE if DEFAULT_SIZE in allowed else allowed[0]
    size = value.strip().upper()
    if size not in allowed:
        raise ValueError(
            f"Unknown image_size {value!r}. Use one of: {', '.join(allowed)}."
        )
    return size


def resolve_thinking(value: str | None) -> str:
    """Normalize a thinking level; ``None``/empty means the default."""
    if value is None or not value.strip():
        return DEFAULT_THINKING
    level = value.strip().lower()
    if level not in THINKING_LEVELS:
        raise ValueError(
            f"Unknown thinking_level {value!r}. Use one of: {', '.join(THINKING_LEVELS)}."
        )
    return level

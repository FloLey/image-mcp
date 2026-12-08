import pytest

from image_mcp.models import (
    ALLOWED_SIZES,
    DEFAULT_SIZE,
    DEFAULT_THINKING,
    UPSCALE_SIZES,
    cost_for,
    model_id,
    resolve_size,
    resolve_thinking,
)


def test_model_id_default_and_env_override(monkeypatch):
    monkeypatch.delenv("IMG_MODEL", raising=False)
    assert model_id() == "gemini-nano-banana-3"
    monkeypatch.setenv("IMG_MODEL", "gemini-nano-banana-4")
    assert model_id() == "gemini-nano-banana-4"


def test_cost_grid_defaults(monkeypatch):
    for size in ALLOWED_SIZES:
        monkeypatch.delenv(f"IMG_COST_{size}", raising=False)
    assert cost_for() == 0.0336  # default size is 1K
    assert cost_for("2K") == 0.0504
    assert cost_for("4K") == 0.113
    assert cost_for("8K") == 0.3402


def test_cost_env_override(monkeypatch):
    monkeypatch.setenv("IMG_COST_8K", "0.5")
    assert cost_for("8K") == 0.5
    assert cost_for("1K") == 0.0336  # other sizes untouched
    monkeypatch.setenv("IMG_COST_8K", "not-a-number")
    assert cost_for("8K") == 0.3402


def test_resolve_size():
    assert resolve_size(None) == DEFAULT_SIZE
    assert resolve_size("") == DEFAULT_SIZE
    assert resolve_size("2k") == "2K"
    assert resolve_size(" 8K ") == "8K"
    with pytest.raises(ValueError, match="Unknown image_size"):
        resolve_size("16K")
    with pytest.raises(ValueError, match="Unknown image_size"):
        resolve_size("1024")


def test_resolve_size_for_upscale():
    assert resolve_size(None, UPSCALE_SIZES) == "4K"
    assert resolve_size("8k", UPSCALE_SIZES) == "8K"
    with pytest.raises(ValueError):
        resolve_size("2K", UPSCALE_SIZES)


def test_resolve_thinking():
    assert resolve_thinking(None) == DEFAULT_THINKING
    assert resolve_thinking(" MINIMAL ") == "minimal"
    with pytest.raises(ValueError, match="thinking_level"):
        resolve_thinking("xhigh")

"""Tests for the image post-processing helpers in ``image_mcp.generate``.

These cover only the pure, offline helpers (PNG normalization and validation); nothing here touches the Gemini API.
"""

from __future__ import annotations

from io import BytesIO

import pytest

from image_mcp import generate

Image = pytest.importorskip("PIL.Image")


def _encode(img, fmt: str) -> bytes:
    buf = BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def _open(data: bytes):
    return Image.open(BytesIO(data))


def test_ensure_png_reencodes_jpeg():
    jpeg = _encode(Image.new("RGB", (4, 4), (255, 0, 0)), "JPEG")
    out = generate._ensure_png(jpeg)
    assert _open(out).format == "PNG"


def test_ensure_png_passes_png_through_untouched():
    png = _encode(Image.new("RGBA", (4, 4), (0, 255, 0, 0)), "PNG")
    assert generate._ensure_png(png) == png


def test_ensure_png_rejects_non_image():
    with pytest.raises(generate.GenerationError):
        generate._ensure_png(b"not an image")


def test_aspect_ratios_include_nano_banana_3_banners():
    for r in ("1:4", "4:1", "1:8", "8:1", "21:9", "1:1"):
        assert r in generate.ALLOWED_ASPECT_RATIOS


def test_make_preview_keeps_alpha():
    png = _encode(Image.new("RGBA", (1024, 1024), (0, 0, 0, 0)), "PNG")
    out = _open(generate.make_preview(png))
    assert out.size == (512, 512)
    assert out.mode == "RGBA"

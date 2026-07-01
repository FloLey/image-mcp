"""Tests for the image post-processing helpers in ``image_mcp.generate``.

These cover only the pure, offline helpers (PNG normalization, the green-screen
prompt, and the chroma key); nothing here touches the Gemini API.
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


def test_green_screen_prompt_appends_instruction():
    out = generate.green_screen_prompt("a red apple")
    assert out.startswith("a red apple")
    assert "#00FF00" in out


def test_key_out_green_makes_background_transparent():
    # Red subject in the middle of a pure-green field.
    img = Image.new("RGB", (20, 20), (0, 255, 0))
    for x in range(6, 14):
        for y in range(6, 14):
            img.putpixel((x, y), (220, 30, 30))

    res = _open(generate.key_out_green(_encode(img, "PNG")))
    assert res.mode == "RGBA"
    # Corner (green) is fully transparent; centre (subject) stays opaque.
    assert res.getpixel((0, 0))[3] == 0
    assert res.getpixel((10, 10)) == (220, 30, 30, 255)


def test_key_out_green_pure_green_is_fully_transparent():
    green = _encode(Image.new("RGB", (8, 8), (0, 255, 0)), "PNG")
    res = _open(generate.key_out_green(green))
    # Every alpha value is 0 (min == max == 0).
    assert res.getchannel("A").getextrema() == (0, 0)


def test_key_out_green_rejects_non_image():
    with pytest.raises(generate.GenerationError):
        generate.key_out_green(b"not an image")

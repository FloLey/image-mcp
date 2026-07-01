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


def test_chroma_prompt_appends_instruction():
    out = generate.chroma_prompt("a red apple")
    assert out.startswith("a red apple")
    assert "#00FF00" in out  # green by default
    assert "#0000FF" in generate.chroma_prompt("a red apple", "blue")


def test_chroma_prompt_rejects_bad_color():
    with pytest.raises(generate.GenerationError):
        generate.chroma_prompt("x", "purple")


# (key colour, background fill, subject fill) — subject must not be the key colour.
@pytest.mark.parametrize(
    "color, background, subject",
    [
        ("green", (0, 255, 0), (220, 30, 30)),
        ("blue", (0, 0, 255), (30, 200, 40)),  # green subject, blue screen
    ],
)
def test_key_out_chroma_makes_background_transparent(color, background, subject):
    img = Image.new("RGB", (20, 20), background)
    for x in range(6, 14):
        for y in range(6, 14):
            img.putpixel((x, y), subject)

    res = _open(generate.key_out_chroma(_encode(img, "PNG"), color))
    assert res.mode == "RGBA"
    # Corner (screen) is fully transparent; centre (subject) stays opaque.
    assert res.getpixel((0, 0))[3] == 0
    assert res.getpixel((10, 10)) == (*subject, 255)


@pytest.mark.parametrize(
    "color, fill",
    [("green", (0, 255, 0)), ("blue", (0, 0, 255))],
)
def test_key_out_chroma_pure_screen_is_fully_transparent(color, fill):
    res = _open(generate.key_out_chroma(_encode(Image.new("RGB", (8, 8), fill), "PNG"), color))
    assert res.getchannel("A").getextrema() == (0, 0)


def test_key_out_chroma_rejects_bad_color():
    green = _encode(Image.new("RGB", (8, 8), (0, 255, 0)), "PNG")
    with pytest.raises(generate.GenerationError):
        generate.key_out_chroma(green, "purple")


def test_key_out_chroma_rejects_non_image():
    with pytest.raises(generate.GenerationError):
        generate.key_out_chroma(b"not an image")

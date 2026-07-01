"""Image generation via the Gemini API ("nano banana").

Mirrors the repo's ``.claude/scripts/generate_image.py`` (same model, same
config), with two additions for the MCP tool: a validated aspect ratio, and
optional reference images so a friend can iterate on a previous generation.
"""

from __future__ import annotations

import os

# Aspect ratios the Gemini image models accept.
ALLOWED_ASPECT_RATIOS = frozenset(
    {"1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9"}
)


class GenerationError(Exception):
    """A user-reportable generation failure (bad input, empty response)."""


def _client():
    # Imported lazily so the unit tests never need the google-genai package.
    from google import genai

    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise GenerationError("GEMINI_API_KEY is not configured on the server.")
    return genai.Client(api_key=api_key)


def generate_image(
    prompt: str,
    model_id: str,
    aspect_ratio: str = "1:1",
    image_size: str = "1K",
    reference_images: list[bytes] | None = None,
) -> bytes:
    """Generate one PNG from ``prompt`` (plus optional reference images) with
    ``model_id`` at ``image_size`` and return its raw bytes. Raises
    ``GenerationError`` on bad input or when the model returns no image."""
    from google.genai import types

    if not prompt.strip():
        raise GenerationError("Empty prompt.")
    if aspect_ratio not in ALLOWED_ASPECT_RATIOS:
        raise GenerationError(
            f"Invalid aspect_ratio {aspect_ratio!r}. "
            f"Use one of: {', '.join(sorted(ALLOWED_ASPECT_RATIOS))}."
        )

    parts = [
        types.Part.from_bytes(data=data, mime_type="image/png")
        for data in (reference_images or [])
    ]
    parts.append(types.Part.from_text(text=prompt))

    config = types.GenerateContentConfig(
        thinking_config=types.ThinkingConfig(thinking_level="HIGH"),
        image_config=types.ImageConfig(image_size=image_size, aspect_ratio=aspect_ratio),
        response_modalities=["IMAGE"],
    )

    client = _client()
    # Non-streaming: the tool blocks for the full image anyway, and a single
    # response avoids any chance of the image being split across chunks.
    try:
        response = client.models.generate_content(
            model=model_id,
            contents=[types.Content(role="user", parts=parts)],
            config=config,
        )
    except Exception as exc:  # noqa: BLE001 - surface the real API error to the user
        # Anything other than GenerationError otherwise reaches the client as a
        # masked "Error occurred during tool execution" with no cause. Re-raise
        # with the actual message (API error, quota, invalid argument, ...).
        raise GenerationError(f"Image API error: {exc}") from exc

    for part in response.parts or []:
        if part.inline_data and part.inline_data.data:
            return _ensure_png(part.inline_data.data)

    # No image came back: surface why, when the API tells us (a safety/policy
    # block on the prompt or the generated image is the common case).
    raise GenerationError(_no_image_reason(response))


def _no_image_reason(response) -> str:
    """Best-effort human-readable reason for an image-less response: a prompt
    block reason or a candidate finish reason when present, else a generic
    rephrase hint."""
    feedback = getattr(response, "prompt_feedback", None)
    block = getattr(feedback, "block_reason", None)
    if block:
        msg = getattr(feedback, "block_reason_message", None)
        return (
            f"The prompt was blocked by the model's safety filter ({block})."
            + (f" {msg}" if msg else "")
            + " Try rephrasing or removing sensitive content."
        )
    for cand in getattr(response, "candidates", None) or []:
        reason = getattr(cand, "finish_reason", None)
        # STOP is the normal completion; anything else with no image is a block.
        if reason and str(getattr(reason, "name", reason)).upper() not in ("STOP", "FINISH_REASON_UNSPECIFIED"):
            return (
                f"The model stopped without producing an image ({getattr(reason, 'name', reason)}), "
                "usually a safety/policy block. Try rephrasing or removing sensitive content."
            )
    return "The model returned no image. Try rephrasing the prompt."


def _ensure_png(data: bytes) -> bytes:
    """Guarantee the image bytes are PNG-encoded before they are stored and
    served. The image model can hand back JPEG, which has no alpha channel and
    is what a browser then saves when downloading the "PNG" — so re-encode
    anything that is not already PNG, preserving an alpha channel when the
    source has one. Bytes that are already PNG are returned untouched (no
    re-encode, no transparency loss)."""
    from io import BytesIO

    from PIL import Image

    try:
        with Image.open(BytesIO(data)) as img:
            if (img.format or "").upper() == "PNG":
                return data
            buf = BytesIO()
            img.save(buf, format="PNG")
            return buf.getvalue()
    except Exception as exc:  # noqa: BLE001 - surface a clear error to the user
        raise GenerationError(
            f"The generated image could not be processed: {exc}"
        ) from exc


# Appended to the prompt when a transparent background is requested: the model
# can't emit alpha, so we have it paint a uniform chroma-key green wall and then
# key that green out ourselves (see ``key_out_green``).
GREEN_SCREEN_PROMPT = (
    " Place the subject on a solid, uniform chroma-key green background "
    "(pure green, hex #00FF00), evenly and brightly lit with no shadows, "
    "gradients, or vignetting. The subject itself must contain no green so it "
    "can be cleanly separated from the background."
)


def green_screen_prompt(prompt: str) -> str:
    """Augment ``prompt`` to request a flat green-screen background, so the
    generated image can be turned transparent by ``key_out_green``."""
    return prompt.rstrip() + GREEN_SCREEN_PROMPT


def key_out_green(data: bytes) -> bytes:
    """Chroma-key ("green wall"): turn the solid green background of a generated
    image transparent and return an RGBA PNG.

    The matte is soft — pixels ramp from opaque to transparent across a band of
    "greenness" (how far the green channel rises above the stronger of red and
    blue) so edges stay smooth rather than jagged. Green spill on the subject's
    edges is suppressed by pulling the green channel down to the stronger of the
    red/blue channels, which only affects green-dominant pixels."""
    from io import BytesIO

    from PIL import Image, ImageChops

    # Greenness thresholds: at/below ``low`` a pixel stays fully opaque, at/above
    # ``high`` it becomes fully transparent, linear in between for soft edges.
    low, high = 40, 120

    def _to_alpha(v: int) -> int:
        if v <= low:
            return 255
        if v >= high:
            return 0
        return round(255 * (high - v) / (high - low))

    try:
        with Image.open(BytesIO(data)) as opened:
            img = opened.convert("RGBA")
        r, g, b, a = img.split()

        # The stronger of the red/blue channels, per pixel.
        max_rb = ImageChops.lighter(r, b)
        # "Greenness" = how far green rises above that (clamped at 0 by subtract).
        greenness = ImageChops.subtract(g, max_rb)

        # Map greenness to a soft alpha matte, then never turn an already
        # transparent pixel opaque again (darker == per-pixel min).
        alpha = ImageChops.darker(a, greenness.point(_to_alpha))

        # Spill suppression: clamp green down to the stronger of red/blue. A
        # no-op wherever green isn't dominant, so only the screen and the green
        # fringe on the subject's edges are affected.
        g2 = ImageChops.darker(g, max_rb)

        out = Image.merge("RGBA", (r, g2, b, alpha))
        buf = BytesIO()
        out.save(buf, format="PNG")
        return buf.getvalue()
    except Exception as exc:  # noqa: BLE001 - surface a clear error to the user
        raise GenerationError(
            f"The generated image could not be made transparent: {exc}"
        ) from exc


def make_preview(data: bytes, max_side: int = 512) -> bytes:
    """Downscale a PNG to a small PNG for inline display in the conversation,
    so the full-size file only travels via its URL."""
    from io import BytesIO

    from PIL import Image

    img = Image.open(BytesIO(data))
    img.thumbnail((max_side, max_side))
    buf = BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()

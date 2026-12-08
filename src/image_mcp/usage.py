"""The full usage guide returned by the ``help`` tool.

Built dynamically from the model registry and the validation tables, so the
prices and allowed values shown are always the ones actually enforced
(including env overrides). Kept apart from server.py so it stays importable
and unit-testable without fastmcp.
"""

from __future__ import annotations

from image_mcp.generate import ALLOWED_ASPECT_RATIOS
from image_mcp.models import (
    ALLOWED_SIZES,
    DEFAULT_SIZE,
    DEFAULT_THINKING,
    LABEL,
    THINKING_LEVELS,
    UPSCALE_SIZES,
    cost_for,
    model_id,
)


def build_help(public_url: str) -> str:
    base = public_url.rstrip("/")
    prices = ", ".join(f"{size} ${cost_for(size):.3f}" for size in ALLOWED_SIZES)
    ratios = ", ".join(sorted(ALLOWED_ASPECT_RATIOS))
    sizes = ", ".join(ALLOWED_SIZES)
    levels = ", ".join(THINKING_LEVELS)
    return f"""Image Studio: generates images with Google's {LABEL} ({model_id()}).
It is the only model; there is nothing to choose.

TOOLS:
- generate_image(prompt, aspect_ratio?, reference_images?, image_size?,
  transparent_background?, thinking_level?)
- upscale_image(image, image_size?): a bigger version ({", ".join(UPSCALE_SIZES)}) of an
  image you already have. 8K needs a source of 2K or more.
- image_info(image): look up everything recorded about an image you already
  have (prompt, model, size, aspect ratio, price, creation time, links) from
  its title (filename) or URL.

PRICE PER IMAGE (generation or upscale, by output size): {prices}.

PARAMETERS
- prompt (required): what to draw, in any language. Be concrete: subject,
  style, lighting, mood. For text inside the image, quote the exact words.
- image_size (optional, default "{DEFAULT_SIZE}"): output resolution, one of {sizes}.
  Larger sizes cost more; stay on {DEFAULT_SIZE} unless a large or
  print-quality result is wanted.
- aspect_ratio (optional, default "1:1"): one of {ratios}.
- reference_images (optional): titles or URLs returned by previous calls,
  to edit or iterate on them ("same scene but at night", "combine these two
  characters"). Up to 14 images.
- transparent_background (optional, default false): true only when the user
  wants a transparent background (sticker, logo, icon, cutout). The model
  outputs a real RGBA PNG with an alpha channel.
- thinking_level (optional, default "{DEFAULT_THINKING}"): one of {levels}. Lower is
  faster; only lower it when the user asks for speed.

RESULT
Each call returns a small inline preview, the image's title (its filename,
<uuid>.png) and the link of the share page ({base}/v/<uuid>.png): the
full-size image with a download button, works on mobile. Always show the
user both the title and that link: some clients do not render the inline
preview. The title can be passed back as a reference_images entry, to
upscale_image, or to image_info to retrieve the image's full details later.
Do not try to fetch or embed the image yourself (e.g. in an artifact); just
give the link.

DASHBOARD
{base}/ui (Google login, invitation-only): per-user galleries and estimated
costs.

EXAMPLES
- generate_image(prompt="watercolor fox in a misty forest")
- generate_image(prompt="birthday card that says 'Bravo Marie!'")
- generate_image(prompt="same scene at sunset", reference_images=["<uuid>.png"])
- generate_image(prompt="mountain panorama", aspect_ratio="21:9", image_size="2K")
- generate_image(prompt="cute cartoon cat sticker", transparent_background=true)
- upscale_image(image="<uuid>.png", image_size="4K")
"""

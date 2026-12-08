from image_mcp.usage import build_help


def test_help_mentions_every_parameter_and_tool():
    text = build_help("https://images.example.com")
    for word in ("prompt", "image_size", "aspect_ratio", "reference_images",
                 "transparent_background", "thinking_level", "upscale_image", "image_info"):
        assert word in text
    assert "model?" not in text  # no model choice any more


def test_help_includes_model_prices_and_values():
    text = build_help("https://images.example.com/")
    assert "gemini-nano-banana-3" in text
    assert "$0.034" in text and "$0.113" in text and "$0.340" in text
    assert "1K, 2K, 4K, 8K" in text
    assert "8:1" in text and "21:9" in text


def test_help_uses_public_url_without_trailing_slash():
    text = build_help("https://images.example.com/")
    assert "https://images.example.com/ui" in text
    assert "https://images.example.com//" not in text


def test_help_reflects_env_price_override(monkeypatch):
    monkeypatch.setenv("IMG_COST_4K", "0.5")
    assert "$0.500" in build_help("https://images.example.com")

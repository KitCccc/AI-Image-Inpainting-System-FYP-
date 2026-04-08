import json
import pytest
from unittest.mock import patch, MagicMock


def test_analyze_image_returns_dict(test_image):
    mock_response = MagicMock()
    mock_response.output_text = json.dumps({
        "context": "A red background with uniform color.",
        "suggestions": ["Add a gradient background", "Introduce a product element"],
    })

    with patch("modules.llm.poe_client.responses.create", return_value=mock_response):
        from modules.llm import analyze_image
        result = analyze_image(test_image)

    assert isinstance(result, dict)
    assert "context" in result
    assert "suggestions" in result
    assert isinstance(result["suggestions"], list)


def test_analyze_image_encodes_image_as_base64(test_image):
    mock_response = MagicMock()
    mock_response.output_text = "Some description."
    captured = {}

    def capture_call(**kwargs):
        captured["input"] = kwargs["input"]
        return mock_response

    with patch("modules.llm.poe_client.responses.create", side_effect=capture_call):
        from modules.llm import analyze_image
        analyze_image(test_image)

    content = captured["input"][0]["content"]
    image_item = next(c for c in content if c["type"] == "input_image")
    assert image_item["image_url"].startswith("data:image/png;base64,")


def test_refine_prompt_returns_dict_with_keys(test_image):
    mock_response = MagicMock()
    mock_response.output_text = json.dumps({
        "refined_prompt": "A vivid sunset with warm orange hues.",
        "suggestions": ["Try specifying time of day", "Add cloud details"],
    })

    with patch("modules.llm.poe_client.responses.create", return_value=mock_response):
        from modules.llm import refine_prompt
        result = refine_prompt(test_image, "add a sunset", "A plain red background.")

    assert "refined_prompt" in result
    assert "suggestions" in result
    assert isinstance(result["suggestions"], list)


def test_refine_prompt_handles_invalid_json(test_image):
    mock_response = MagicMock()
    mock_response.output_text = "Not valid JSON at all."

    with patch("modules.llm.poe_client.responses.create", return_value=mock_response):
        from modules.llm import refine_prompt
        result = refine_prompt(test_image, "add a sunset", "A plain red background.")

    # Falls back gracefully: user_prompt passed through
    assert result["refined_prompt"] == "add a sunset"
    assert result["suggestions"] == []

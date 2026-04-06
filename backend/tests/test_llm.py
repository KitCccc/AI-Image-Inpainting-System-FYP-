import json
import pytest
from unittest.mock import patch, MagicMock


def test_analyze_image_returns_context_string(test_image):
    mock_response = MagicMock()
    mock_response.choices[0].message.content = "A red background with uniform color."

    with patch("modules.llm.openai_client.chat.completions.create", return_value=mock_response):
        from modules.llm import analyze_image
        result = analyze_image(test_image)

    assert isinstance(result, str)
    assert len(result) > 0


def test_analyze_image_encodes_image_as_base64(test_image):
    mock_response = MagicMock()
    mock_response.choices[0].message.content = "Some description."
    captured = {}

    def capture_call(**kwargs):
        captured["messages"] = kwargs["messages"]
        return mock_response

    with patch("modules.llm.openai_client.chat.completions.create", side_effect=capture_call):
        from modules.llm import analyze_image
        analyze_image(test_image)

    content = captured["messages"][0]["content"]
    image_item = next(c for c in content if c["type"] == "image_url")
    assert image_item["image_url"]["url"].startswith("data:image/png;base64,")


def test_refine_prompt_returns_dict_with_keys(test_image):
    mock_response = MagicMock()
    mock_response.choices[0].message.content = json.dumps({
        "refined_prompt": "A vivid sunset with warm orange hues.",
        "suggestions": ["Try specifying time of day", "Add cloud details"],
    })

    with patch("modules.llm.openai_client.chat.completions.create", return_value=mock_response):
        from modules.llm import refine_prompt
        result = refine_prompt(test_image, "add a sunset", "A plain red background.")

    assert "refined_prompt" in result
    assert "suggestions" in result
    assert isinstance(result["suggestions"], list)


def test_refine_prompt_handles_invalid_json(test_image):
    mock_response = MagicMock()
    mock_response.choices[0].message.content = "Not valid JSON at all."

    with patch("modules.llm.openai_client.chat.completions.create", return_value=mock_response):
        from modules.llm import refine_prompt
        result = refine_prompt(test_image, "add a sunset", "A plain red background.")

    # Falls back gracefully: user_prompt passed through
    assert result["refined_prompt"] == "add a sunset"
    assert result["suggestions"] == []

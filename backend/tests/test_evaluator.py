import json
import pytest
from unittest.mock import patch, MagicMock


def test_evaluate_returns_expected_keys(test_image):
    mock_response = MagicMock()
    mock_response.choices[0].message.content = json.dumps({
        "quality_score": 8.5,
        "aesthetic_score": 7.9,
        "feedback": "The sunset blends well with the scene.",
    })

    with patch("modules.evaluator.openai_client.chat.completions.create", return_value=mock_response):
        from modules.evaluator import evaluate
        result = evaluate(test_image, test_image, "add a sunset")

    assert "quality_score" in result
    assert "aesthetic_score" in result
    assert "feedback" in result
    assert 0 <= result["quality_score"] <= 10
    assert 0 <= result["aesthetic_score"] <= 10


def test_evaluate_handles_invalid_json(test_image):
    mock_response = MagicMock()
    mock_response.choices[0].message.content = "I cannot evaluate this."

    with patch("modules.evaluator.openai_client.chat.completions.create", return_value=mock_response):
        from modules.evaluator import evaluate
        result = evaluate(test_image, test_image, "add a sunset")

    assert result["quality_score"] is None
    assert result["aesthetic_score"] is None
    assert isinstance(result["feedback"], str)

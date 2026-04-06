import os
import pytest
from unittest.mock import patch, MagicMock


def test_generate_calls_poe_api(test_image, test_mask, tmp_path):
    mock_response = MagicMock()
    mock_response.output_text = "https://example.com/result.png"

    fake_img_bytes = open(test_image, "rb").read()

    with patch("modules.inpainting.poe_client.responses.create", return_value=mock_response), \
         patch("modules.inpainting.requests.get") as mock_get:
        mock_get.return_value.content = fake_img_bytes
        mock_get.return_value.raise_for_status = lambda: None

        from modules.inpainting import generate
        result_path = generate(test_image, test_mask, "add a sunset", out_dir=str(tmp_path))

    assert os.path.exists(result_path)


def test_generate_saves_result_image(test_image, test_mask, tmp_path):
    mock_response = MagicMock()
    mock_response.output_text = "https://example.com/result.png"

    fake_img_bytes = open(test_image, "rb").read()

    with patch("modules.inpainting.poe_client.responses.create", return_value=mock_response), \
         patch("modules.inpainting.requests.get") as mock_get:
        mock_get.return_value.content = fake_img_bytes
        mock_get.return_value.raise_for_status = lambda: None

        from modules.inpainting import generate
        result_path = generate(test_image, test_mask, "add a sunset", out_dir=str(tmp_path))

    assert result_path.endswith(".png")
    assert os.path.getsize(result_path) > 0

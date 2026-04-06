import base64
import json
import openai

from config import OPENAI_API_KEY

openai_client = openai.OpenAI(api_key=OPENAI_API_KEY)


def _encode_image(image_path: str) -> str:
    """Return base64-encoded PNG data URI."""
    with open(image_path, "rb") as f:
        data = base64.b64encode(f.read()).decode("utf-8")
    return f"data:image/png;base64,{data}"


def analyze_image(image_path: str) -> str:
    """Analyze image with GPT-4o. Returns a 2-3 sentence context summary."""
    response = openai_client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {"url": _encode_image(image_path)},
                    },
                    {
                        "type": "text",
                        "text": (
                            "Analyze this image in 2-3 sentences. "
                            "Describe: the scene or subject, dominant colors, "
                            "lighting style, and overall visual aesthetic. "
                            "Be factual and concise."
                        ),
                    },
                ],
            }
        ],
        max_tokens=200,
    )
    return response.choices[0].message.content

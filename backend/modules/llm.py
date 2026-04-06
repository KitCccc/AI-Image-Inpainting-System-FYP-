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


def refine_prompt(image_path: str, user_prompt: str, context: str) -> dict:
    """Expand a vague user prompt into a detailed inpainting prompt.

    Returns: {"refined_prompt": str, "suggestions": list[str]}
    Falls back to user_prompt on JSON parse error.
    """
    system = (
        "You are an expert at writing text-to-image inpainting prompts. "
        "Return ONLY a JSON object — no markdown, no explanation."
    )
    user_message = (
        f"Image context: {context}\n"
        f"User request: {user_prompt}\n\n"
        "Return JSON with:\n"
        '- "refined_prompt": a detailed 2-3 sentence prompt that matches the image style, '
        "lighting, and color palette\n"
        '- "suggestions": list of 2-3 short alternative approaches\n'
        "The refined prompt must integrate seamlessly with the existing image."
    )
    response = openai_client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": system},
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {"url": _encode_image(image_path)},
                    },
                    {"type": "text", "text": user_message},
                ],
            },
        ],
        max_tokens=500,
    )
    raw = response.choices[0].message.content
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        return {"refined_prompt": user_prompt, "suggestions": []}

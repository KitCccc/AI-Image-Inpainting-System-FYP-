import base64
import json
import re
import openai

from config import POE_API_KEY

poe_client = openai.OpenAI(api_key=POE_API_KEY, base_url="https://api.poe.com/v1")


def _encode_image(image_path: str) -> str:
    """Return base64-encoded PNG data URI."""
    with open(image_path, "rb") as f:
        data = base64.b64encode(f.read()).decode("utf-8")
    return f"data:image/png;base64,{data}"


def _strip_json_markdown(text: str) -> str:
    """Remove ```json ... ``` or ``` ... ``` wrappers that GPT-4o sometimes adds."""
    text = text.strip()
    if text.startswith("```"):
        # Remove opening fence (with optional language tag)
        text = re.sub(r"^```[a-z]*\n?", "", text)
        # Remove closing fence
        text = re.sub(r"\n?```$", "", text)
    return text.strip()


def analyze_image(image_path: str) -> str:
    """Analyze image with GPT-4o via Poe. Returns a 2-3 sentence context summary."""
    response = poe_client.responses.create(
        model="gpt-4o",
        input=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_image",
                        "image_url": _encode_image(image_path),
                    },
                    {
                        "type": "input_text",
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
    )
    return response.output_text


def refine_prompt(image_path: str, user_prompt: str, context: str) -> dict:
    """Expand a vague user prompt into a detailed inpainting prompt.

    Returns: {"refined_prompt": str, "suggestions": list[str]}
    Falls back to user_prompt on JSON parse error.
    """
    user_message = (
        f"Image context: {context}\n"
        f"User request: {user_prompt}\n\n"
        "Return JSON with:\n"
        '- "refined_prompt": a detailed 2-3 sentence prompt that matches the image style, '
        "lighting, and color palette\n"
        '- "suggestions": list of 2-3 short alternative approaches\n'
        "The refined prompt must integrate seamlessly with the existing image."
    )
    response = poe_client.responses.create(
        model="gpt-4o",
        input=[
            {
                "role": "system",
                "content": (
                    "You are an expert at writing text-to-image inpainting prompts. "
                    "Return ONLY a JSON object — no markdown, no explanation."
                ),
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_image",
                        "image_url": _encode_image(image_path),
                    },
                    {"type": "input_text", "text": user_message},
                ],
            },
        ],
    )
    raw = _strip_json_markdown(response.output_text or "")
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        return {"refined_prompt": user_prompt, "suggestions": []}

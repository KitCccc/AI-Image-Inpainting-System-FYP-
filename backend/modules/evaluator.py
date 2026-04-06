import base64
import json
import re
import openai

from config import POE_API_KEY

poe_client = openai.OpenAI(api_key=POE_API_KEY, base_url="https://api.poe.com/v1")


def _encode_image(image_path: str) -> str:
    with open(image_path, "rb") as f:
        data = base64.b64encode(f.read()).decode("utf-8")
    return f"data:image/png;base64,{data}"


def _strip_json_markdown(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-z]*\n?", "", text)
        text = re.sub(r"\n?```$", "", text)
    return text.strip()


def evaluate(original_image_path: str, result_image_path: str, prompt: str) -> dict:
    """Score the inpainting result with GPT-4o via Poe.

    Returns: {"quality_score": float|None, "aesthetic_score": float|None, "feedback": str}
    """
    user_text = (
        f"The inpainting prompt was: \"{prompt}\"\n\n"
        "The first image is the original. The second is the inpainted result.\n"
        "Score the result on two dimensions (0.0 to 10.0):\n"
        "1. quality_score: sharpness, coherence, absence of artefacts, seamless blending\n"
        "2. aesthetic_score: composition, color harmony, visual appeal\n"
        'Return JSON: {"quality_score": X.X, "aesthetic_score": X.X, "feedback": "1-2 sentences"}'
    )
    response = poe_client.responses.create(
        model="gpt-4o",
        input=[
            {
                "role": "system",
                "content": (
                    "You are an expert image quality evaluator. "
                    "Return ONLY a JSON object — no markdown, no explanation."
                ),
            },
            {
                "role": "user",
                "content": [
                    {"type": "input_image", "image_url": _encode_image(original_image_path)},
                    {"type": "input_image", "image_url": _encode_image(result_image_path)},
                    {"type": "input_text", "text": user_text},
                ],
            },
        ],
    )
    raw = _strip_json_markdown(response.output_text or "")
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        return {"quality_score": None, "aesthetic_score": None, "feedback": raw}

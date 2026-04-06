import base64
import json
import openai

from config import OPENAI_API_KEY

openai_client = openai.OpenAI(api_key=OPENAI_API_KEY)


def _encode_image(image_path: str) -> str:
    with open(image_path, "rb") as f:
        data = base64.b64encode(f.read()).decode("utf-8")
    return f"data:image/png;base64,{data}"


def evaluate(original_image_path: str, result_image_path: str, prompt: str) -> dict:
    """Score the inpainting result with GPT-4o.

    Returns: {"quality_score": float|None, "aesthetic_score": float|None, "feedback": str}
    """
    system = (
        "You are an expert image quality evaluator. "
        "Return ONLY a JSON object — no markdown, no explanation."
    )
    user_text = (
        f"The inpainting prompt was: \"{prompt}\"\n\n"
        "The first image is the original. The second is the inpainted result.\n"
        "Score the result on two dimensions (0.0 to 10.0):\n"
        "1. quality_score: sharpness, coherence, absence of artefacts, seamless blending\n"
        "2. aesthetic_score: composition, color harmony, visual appeal\n"
        'Return JSON: {"quality_score": X.X, "aesthetic_score": X.X, "feedback": "1-2 sentences"}'
    )
    response = openai_client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": system},
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": _encode_image(original_image_path)}},
                    {"type": "image_url", "image_url": {"url": _encode_image(result_image_path)}},
                    {"type": "text", "text": user_text},
                ],
            },
        ],
        max_tokens=300,
    )
    raw = response.choices[0].message.content
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        return {"quality_score": None, "aesthetic_score": None, "feedback": raw}

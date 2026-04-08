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


def _extract_required_keywords(prompt: str) -> list[str]:
    """Return words/phrases wrapped in [...] brackets, e.g. [Sun] → ['Sun']."""
    return re.findall(r'\[([^\]]+)\]', prompt)


def _strip_json_markdown(text: str) -> str:
    """Remove ```json ... ``` or ``` ... ``` wrappers that GPT-4o sometimes adds."""
    text = text.strip()
    if text.startswith("```"):
        # Remove opening fence (with optional language tag)
        text = re.sub(r"^```[a-z]*\n?", "", text)
        # Remove closing fence
        text = re.sub(r"\n?```$", "", text)
    return text.strip()


def analyze_image(image_path: str) -> dict:
    """Analyze image with GPT-4o via Poe.

    Returns {"context": str, "suggestions": list[str]}.
    """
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
                            "Analyze this image and return JSON with two fields:\n"
                            '- "context": 2-3 sentences describing the scene/subject, '
                            "dominant colors, lighting style, and overall visual aesthetic.\n"
                            '- "suggestions": list of exactly 3 short, actionable creative '
                            "enhancement ideas the user could apply via inpainting. "
                            "Each suggestion should be a single concrete action under 15 words. "
                            "IMPORTANT: If the image appears to be a product photo (any item, "
                            "packaging, merchandise, or commercial object), the FIRST suggestion "
                            "MUST be exactly: '[Make the Product in the Photo like a Professional Promotional Image which selling online with a Hero Shot but without any additional words]'. "
                            "Other examples: 'Replace the background with a professional studio backdrop', "
                            "'Add a dramatic sunset sky with warm golden light'. "
                            "Return ONLY valid JSON."
                        ),
                    },
                ],
            }
        ],
    )
    raw = _strip_json_markdown(response.output_text or "")
    try:
        result = json.loads(raw)
        if isinstance(result, dict):
            return {
                "context": result.get("context", ""),
                "suggestions": result.get("suggestions", []),
            }
    except (json.JSONDecodeError, ValueError):
        pass
    return {"context": response.output_text or "", "suggestions": []}


def refine_prompt(
    image_path: str,
    user_prompt: str,
    context: str,
    masked_image_path: str | None = None,
    reference_image_paths: list[str] | None = None,
) -> dict:
    """Expand a vague user prompt into a detailed inpainting prompt.

    If masked_image_path is provided, GPT-4o analyzes only the masked region
    instead of the full image.
    If reference_image_paths is provided, GPT-4o also considers their style/content.

    Returns: {"refined_prompt": str, "suggestions": list[str]}
    Falls back to user_prompt on JSON parse error.
    """
    analysis_image = masked_image_path if masked_image_path else image_path
    ref_count = len(reference_image_paths) if reference_image_paths else 0
    ref_note = (
        f"\n{ref_count} reference image(s) are also provided — match their style, texture, "
        "colors, and visual qualities in the refined prompt."
        if ref_count else ""
    )
    keywords = list(_extract_required_keywords(user_prompt))
    if reference_image_paths and "Follow the Reference Image" not in keywords:
        keywords.append("Follow the Reference Image")
    keyword_instruction = (
        "\nREQUIRED KEYWORDS: The following words MUST appear verbatim in the refined_prompt "
        "(do not omit or rephrase them): "
        + ", ".join(f'"{k}"' for k in keywords)
        if keywords else ""
    )
    prompt_length_note = (
        "detailed 2 sentences (under 35 words) — reference images provide the visual detail."
        if ref_count else
        "refined_prompt should be 1-2 detailed sentences describing the desired output result vividly and specifically."
    )
    user_message = (
        f"Image context: {context}\n"
        f"User request: {user_prompt}{ref_note}{keyword_instruction}\n\n"
        "Return JSON with:\n"
        f'- "refined_prompt": {prompt_length_note}\n'
        '- "suggestions": list of 2-3 short alternative approaches\n'
        "The refined prompt should describe the target visual outcome clearly — "
        "if the user wants a transformation, describe what the result should look like, not the current state."
    )
    user_content = [
        {"type": "input_image", "image_url": _encode_image(analysis_image)},
    ]
    for ref_path in (reference_image_paths or []):
        user_content.append({"type": "input_image", "image_url": _encode_image(ref_path)})
    user_content.append({"type": "input_text", "text": user_message})

    response = poe_client.responses.create(
        model="gpt-4o",
        input=[
            {
                "role": "system",
                "content": (
                    "You are an expert at writing text-to-image inpainting prompts. "
                    "Return ONLY a JSON object — no markdown, no explanation. "
                    "If required keywords are given, they MUST appear verbatim in refined_prompt."
                ),
            },
            {"role": "user", "content": user_content},
        ],
    )
    raw = _strip_json_markdown(response.output_text or "")
    try:
        result = json.loads(raw)
        if ref_count and result.get("refined_prompt"):
            result["refined_prompt"] = result["refined_prompt"].rstrip(" ,") + ", Follow the Reference Image for colors, textures, and styles closely: 1.2"
        return result
    except (json.JSONDecodeError, ValueError):
        fallback = user_prompt + (", Follow the Reference Image for colors, textures, and styles closely: 1.2" if ref_count else "")
        return {"refined_prompt": fallback, "suggestions": []}


def refine_text_to_image_prompt(
    user_prompt: str,
    reference_image_paths: list[str] | None = None,
) -> dict:
    """Refine a text-to-image prompt using GPT-4o.

    If reference images are provided, GPT-4o uses them for visual context.
    Returns: {"refined_prompt": str, "suggestions": list[str]}
    """
    ref_count = len(reference_image_paths) if reference_image_paths else 0
    ref_note = (
        f"\n{ref_count} reference image(s) are provided — incorporate their style, "
        "colors, and visual qualities into the refined prompt."
        if ref_count else ""
    )
    keywords = list(_extract_required_keywords(user_prompt))
    if reference_image_paths and "Follow the Reference Image" not in keywords:
        keywords.append("Follow the Reference Image")
    keyword_instruction = (
        "\nREQUIRED KEYWORDS: The following words MUST appear verbatim in the refined_prompt "
        "(do not omit or rephrase them): "
        + ", ".join(f'"{k}"' for k in keywords)
        if keywords else ""
    )
    prompt_length_note = (
        "detailed 2 sentences (under 35 words) — reference images provide the visual detail."
        if ref_count else
        "refined_prompt should be 1-2 vivid sentences for text-to-image generation."
    )
    user_message = (
        f"User request: {user_prompt}{ref_note}{keyword_instruction}\n\n"
        "Return JSON with:\n"
        f'- "refined_prompt": {prompt_length_note}\n'
        '- "suggestions": list of 2-3 short alternative approaches'
    )
    user_content = []
    for ref_path in (reference_image_paths or []):
        user_content.append({"type": "input_image", "image_url": _encode_image(ref_path)})
    user_content.append({"type": "input_text", "text": user_message})

    response = poe_client.responses.create(
        model="gpt-4o",
        input=[
            {
                "role": "system",
                "content": (
                    "You are an expert at writing text-to-image generation prompts. "
                    "Return ONLY a JSON object — no markdown, no explanation. "
                    "If required keywords are given, they MUST appear verbatim in refined_prompt."
                ),
            },
            {"role": "user", "content": user_content},
        ],
    )
    raw = _strip_json_markdown(response.output_text or "")
    try:
        result = json.loads(raw)
        if ref_count and result.get("refined_prompt"):
            result["refined_prompt"] = result["refined_prompt"].rstrip(" ,") + ", Follow the Reference Image for colors, textures, and styles closely: 1.2"
        return result
    except (json.JSONDecodeError, ValueError):
        fallback = user_prompt + (", Follow the Reference Image for colors, textures, and styles closely: 1.2" if ref_count else "")
        return {"refined_prompt": fallback, "suggestions": []}

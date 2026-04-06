import base64
import os
import re
import uuid
import requests
import openai

from config import POE_API_KEY, UPLOAD_DIR

poe_client = openai.OpenAI(
    api_key=POE_API_KEY,
    base_url="https://api.poe.com/v1",
)


def _encode_image(image_path: str) -> str:
    with open(image_path, "rb") as f:
        data = base64.b64encode(f.read()).decode("utf-8")
    return f"data:image/png;base64,{data}"


def _extract_image_bytes(response) -> bytes:
    """Extract image bytes from a Poe responses.create() result.

    Handles:
    - output_text containing a plain URL
    - output_text containing a URL embedded in text (e.g. markdown)
    - output_text containing raw base64 (with or without data URI prefix)
    - output items with a .result attribute (image generation models)
    """
    raw = (response.output_text or "").strip()

    # 1. Try output items first (image-generation models store data here)
    if not raw:
        for item in (response.output or []):
            candidate = getattr(item, "result", None) or getattr(item, "url", None)
            if candidate:
                raw = candidate
                break

    if not raw:
        raise ValueError("Inpainting model returned no usable output")

    # 2. Extract URL if present anywhere in the text
    url_match = re.search(r"https?://\S+", raw)
    if url_match:
        url = url_match.group(0).rstrip(")")  # strip trailing ) from markdown links
        r = requests.get(url, timeout=60)
        r.raise_for_status()
        return r.content

    # 3. Base64 — strip data URI prefix if present
    if raw.startswith("data:"):
        raw = raw.split(",", 1)[1]
    return base64.b64decode(raw)


def generate(
    image_path: str,
    mask_path: str,
    prompt: str,
    reference_image_path: str | None = None,
    out_dir: str | None = None,
) -> str:
    """Call Nano-Banana 2 via Poe API to inpaint the masked region.

    Returns: absolute path to the saved result image.
    """
    content = [
        {"type": "input_image", "image_url": _encode_image(image_path)},
        {"type": "input_image", "image_url": _encode_image(mask_path)},
        {"type": "input_text", "text": prompt},
    ]
    if reference_image_path:
        content.insert(2, {"type": "input_image", "image_url": _encode_image(reference_image_path)})

    response = poe_client.responses.create(
        model="nano-banana-2",
        input=[{"role": "user", "content": content}],
    )

    img_bytes = _extract_image_bytes(response)

    save_dir = out_dir or UPLOAD_DIR
    os.makedirs(save_dir, exist_ok=True)
    result_path = os.path.join(save_dir, f"result_{uuid.uuid4().hex}.png")
    with open(result_path, "wb") as f:
        f.write(img_bytes)

    return result_path

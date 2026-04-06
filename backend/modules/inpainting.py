import base64
import os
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

    # Parse result: output_text may be a URL or base64
    raw = response.output_text.strip()
    if raw.startswith("http"):
        r = requests.get(raw)
        r.raise_for_status()
        img_bytes = r.content
    else:
        img_bytes = base64.b64decode(raw)

    save_dir = out_dir or UPLOAD_DIR
    os.makedirs(save_dir, exist_ok=True)
    result_path = os.path.join(save_dir, f"result_{uuid.uuid4().hex}.png")
    with open(result_path, "wb") as f:
        f.write(img_bytes)

    return result_path

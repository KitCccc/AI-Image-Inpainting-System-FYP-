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

GROK_MODELS = {"grok-imagine-image"}   # use chat.completions API with image_url format
NB2_ONLY_MODELS = {"nano-banana-2"}    # only model that accepts `: 1.2` attention-weight syntax


def _strip_nb2_syntax(prompt: str) -> str:
    """Remove nano-banana-2 specific attention-weight hints (`: 1.2`) for other models."""
    return prompt.replace(": 1.2", "").rstrip(" ,")


def _encode_image(image_path: str) -> str:
    with open(image_path, "rb") as f:
        data = base64.b64encode(f.read()).decode("utf-8")
    return f"data:image/png;base64,{data}"


def _bytes_from_raw(raw: str) -> bytes:
    """Parse image bytes from a raw string — URL, markdown URL, or base64."""
    raw = raw.strip()
    if not raw:
        raise ValueError("Model returned no usable output")
    url_match = re.search(r"https?://\S+", raw)
    if url_match:
        url = url_match.group(0).rstrip(")")  # strip trailing ) from markdown links
        r = requests.get(url, timeout=60)
        r.raise_for_status()
        return r.content
    if raw.startswith("data:"):
        raw = raw.split(",", 1)[1]
    return base64.b64decode(raw)


def _extract_image_bytes(response) -> bytes:
    """Extract image bytes from a poe_client.responses.create() result."""
    raw = (response.output_text or "").strip()
    if not raw:
        for item in (response.output or []):
            candidate = getattr(item, "result", None) or getattr(item, "url", None)
            if candidate:
                raw = candidate
                break
    if not raw:
        raise ValueError("Inpainting model returned no usable output")
    return _bytes_from_raw(raw)


def generate(
    image_path: str,
    mask_path: str,
    prompt: str,
    reference_image_paths: list[str] | None = None,
    out_dir: str | None = None,
    model: str = "nano-banana-2",
) -> str:
    """Inpaint the masked region using the selected model.

    All models accept image input. GROK_MODELS use chat.completions (image_url format);
    all others use responses.create (input_image format).
    Returns: absolute path to the saved result image.
    """
    ref_count = len(reference_image_paths) if reference_image_paths else 0
    if ref_count:
        if "Follow the Reference Image for colors, textures, and styles closely: 1.2" not in prompt:
            prompt = prompt.rstrip(" ,") + ", Follow the Reference Image for colors, textures, and styles closely: 1.2"
        full_prompt = (
            f"Image 1 is the original photo to inpaint. "
            f"Image 2 is the inpainting mask — white pixels mark the region to fill. "
            f"Images 3 to {2 + ref_count} are reference images: "
            f"you MUST closely replicate their visual style, colors, textures, and subject matter "
            f"when filling the masked region. "
            f"Task: {prompt}"
        )
    else:
        full_prompt = (
            f"Image 1 is the original photo to inpaint. "
            f"Image 2 is the inpainting mask — white pixels mark the region to fill. "
            f"Task: {prompt}"
        )

    if model not in NB2_ONLY_MODELS:
        full_prompt = _strip_nb2_syntax(full_prompt)

    if model in GROK_MODELS:
        # grok accepts at most one image — pass the original image for visual context
        content = [
            {"type": "image_url", "image_url": {"url": _encode_image(image_path)}},
            {"type": "text", "text": full_prompt},
        ]
        chat = poe_client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": content}],
        )
        raw = (chat.choices[0].message.content or "").strip()
        img_bytes = _bytes_from_raw(raw)
    else:
        content = [
            {"type": "input_image", "image_url": _encode_image(image_path)},
            {"type": "input_image", "image_url": _encode_image(mask_path)},
        ]
        for ref_path in (reference_image_paths or []):
            content.append({"type": "input_image", "image_url": _encode_image(ref_path)})
        content.append({"type": "input_text", "text": full_prompt})
        response = poe_client.responses.create(
            model=model,
            input=[{"role": "user", "content": content}],
        )
        img_bytes = _extract_image_bytes(response)

    save_dir = out_dir or UPLOAD_DIR
    os.makedirs(save_dir, exist_ok=True)
    result_path = os.path.join(save_dir, f"result_{uuid.uuid4().hex}.png")
    with open(result_path, "wb") as f:
        f.write(img_bytes)
    return result_path


def generate_from_text(
    prompt: str,
    reference_image_paths: list[str] | None = None,
    out_dir: str | None = None,
    model: str = "nano-banana-2",
) -> str:
    """Generate an image from a text prompt via Poe API.

    All models accept image input for reference images.
    - GROK_MODELS: chat.completions API with image_url format
    - All others: responses.create with input_image format
    Returns: absolute path to the saved result image.
    """
    ref_count = len(reference_image_paths) if reference_image_paths else 0
    if ref_count:
        if "Follow the Reference Image for colors, textures, and styles closely: 1.2" not in prompt:
            prompt = prompt.rstrip(" ,") + ", Follow the Reference Image for colors, textures, and styles closely: 1.2"
        full_prompt = (
            f"Images 1 to {ref_count} are reference images: "
            f"you MUST closely replicate their visual style, colors, textures, and subject matter. "
            f"Task: {prompt}"
        )
    else:
        full_prompt = prompt

    if model not in NB2_ONLY_MODELS:
        full_prompt = _strip_nb2_syntax(full_prompt)

    if model in GROK_MODELS:
        # grok accepts at most one image — use first reference image if present
        if reference_image_paths:
            content = [
                {"type": "image_url", "image_url": {"url": _encode_image(reference_image_paths[0])}},
                {"type": "text", "text": full_prompt},
            ]
            messages = [{"role": "user", "content": content}]
        else:
            messages = [{"role": "user", "content": full_prompt}]
        chat = poe_client.chat.completions.create(model=model, messages=messages)
        raw = (chat.choices[0].message.content or "").strip()
        img_bytes = _bytes_from_raw(raw)
    else:
        content = []
        for ref_path in (reference_image_paths or []):
            content.append({"type": "input_image", "image_url": _encode_image(ref_path)})
        content.append({"type": "input_text", "text": full_prompt})
        response = poe_client.responses.create(
            model=model,
            input=[{"role": "user", "content": content}],
        )
        img_bytes = _extract_image_bytes(response)

    save_dir = out_dir or UPLOAD_DIR
    os.makedirs(save_dir, exist_ok=True)
    result_path = os.path.join(save_dir, f"t2i_{uuid.uuid4().hex}.png")
    with open(result_path, "wb") as f:
        f.write(img_bytes)
    return result_path

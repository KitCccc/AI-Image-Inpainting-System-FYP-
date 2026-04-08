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

GROK_MODELS = {"grok-imagine-image"}
STRING_INPUT_MODELS = {"nano-banana"}
T2I_ONLY_MODELS = {"nano-banana", "grok-imagine-image"}
NB2_ONLY_MODELS = {"nano-banana-2"}  # models that support `: 1.2` attention-weight syntax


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
    """Call an image generation model via Poe API to inpaint the masked region.

    Text-to-image only models (nano-banana, grok-imagine-image) are redirected to
    generate_from_text(); nano-banana passes the original as a reference image,
    grok uses text only.

    Returns: absolute path to the saved result image.
    """
    if model in STRING_INPUT_MODELS:
        # text-only T2I models — no image support
        return generate_from_text(prompt, None, out_dir, model)

    if model in GROK_MODELS:
        # grok is T2I text-only — no image inputs supported
        return generate_from_text(prompt, None, out_dir, model)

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
        full_prompt = prompt

    content = [
        {"type": "input_image", "image_url": _encode_image(image_path)},
        {"type": "input_image", "image_url": _encode_image(mask_path)},
    ]
    for ref_path in (reference_image_paths or []):
        content.append({"type": "input_image", "image_url": _encode_image(ref_path)})
    if model not in NB2_ONLY_MODELS:
        full_prompt = _strip_nb2_syntax(full_prompt)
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

    - nano-banana-2: multimodal responses API
    - nano-banana / nano-banana-pro: always plain string input (no image support)
    - grok-imagine-image: chat.completions API, text only
    Returns: absolute path to the saved result image.
    """
    if model in STRING_INPUT_MODELS:
        # text-only — bypass all ref/image processing, send prompt as plain string
        response = poe_client.responses.create(model=model, input=prompt)
        img_bytes = _extract_image_bytes(response)
    else:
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

        content = []
        for ref_path in (reference_image_paths or []):
            content.append({"type": "input_image", "image_url": _encode_image(ref_path)})
        content.append({"type": "input_text", "text": full_prompt})

        if model in GROK_MODELS:
            # grok uses chat.completions; text prompt only (no image inputs)
            chat = poe_client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": full_prompt}],
            )
            raw = (chat.choices[0].message.content or "").strip()
            img_bytes = _bytes_from_raw(raw)
        else:
            # nano-banana-2 and nano-banana-pro: multimodal responses API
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

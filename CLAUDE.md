# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

### Backend (run from `backend/`)
```bash
# Activate venv (Windows)
.venv\Scripts\activate

# Run dev server
uvicorn main:app --reload

# Run all tests
pytest tests/

# Run a single test file
pytest tests/test_routes.py

# Run a single test by name
pytest tests/test_routes.py::test_analyze_image
```

### Frontend (run from `frontend/`)
```bash
npm run dev        # dev server on :5173
npm run build      # production build
```

Both processes must run simultaneously. Vite proxies `/api` and `/uploads` to `http://localhost:8000`.

## Environment

A `.env` file at the **project root** (not inside `backend/`) is required:
```
POE_API_KEY=your_key_here
```
`config.py` loads it via `python-dotenv` with `dotenv_path=../../.env` relative to `backend/`.

## Architecture

### Backend (`backend/`)

**FastAPI app** (`main.py`) with SQLite (`inpainting.db`) via SQLAlchemy. A **Session** has many **Iterations**; each iteration stores prompts, mask path, reference image paths, result path, and evaluation scores. Uploaded files go to `backend/uploads/<session_id>/`.

**AI pipeline** — three modules, all using the same Poe API client:
- `modules/llm.py` — GPT-4o via `poe_client.responses.create()`. `analyze_image` returns `{"context": str, "suggestions": list[str]}`; for product photos the first suggestion is always forced to a fixed string. `refine_prompt` and `refine_text_to_image_prompt` return `{"refined_prompt": str, "suggestions": list[str]}`.
- `modules/inpainting.py` — image generation with model routing (see below).
- `modules/evaluator.py` — GPT-4o scoring (quality + aesthetic, 0–10).

All three use:
```python
poe_client = openai.OpenAI(api_key=POE_API_KEY, base_url="https://api.poe.com/v1")
# GPT-4o and nano-banana-2/pro: poe_client.responses.create(...)
# grok-imagine-image: poe_client.chat.completions.create(...)
```

**Model routing in `inpainting.py`:**

| Constant | Members | Behaviour |
|---|---|---|
| `GROK_MODELS` | `grok-imagine-image` | Uses `chat.completions.create` with `image_url` format |
| `NB2_ONLY_MODELS` | `nano-banana-2` | Only model that accepts the `: 1.2` attention-weight syntax |

All four models accept image input. nano-banana-2/pro/nano-banana use `responses.create` with `input_image` content type (full multimodal: original + mask + refs). Grok uses `chat.completions.create` with `image_url` content type but **accepts at most one image** — inpainting passes only the original image; T2I passes only the first reference image. `_strip_nb2_syntax()` removes `: 1.2` from prompts before sending to any model not in `NB2_ONLY_MODELS`.

**Prompt mechanics:**
- `[brackets]` in a user prompt are extracted by `_extract_required_keywords()` and injected into the GPT system instruction, forcing verbatim inclusion in the refined prompt.
- `main.py/_inject_aspect_kw()` appends `[Keep the Aspect Ratio unchange]` to every prompt before it reaches the generation model.
- When reference images are present, `"Follow the Reference Image for colors, textures, and styles closely: 1.2"` is appended. The `: 1.2` suffix is stripped for non-NB2 models via `_strip_nb2_syntax()`.
- `inpainting.generate()` prepends a numbered image-role preamble ("Image 1 is the original, Image 2 is the mask, Images 3–N are references") in the multimodal path.
- If no mask is drawn before generation, the frontend calls `fillEntireMask()` to fill the entire canvas white before sending.

**API routes:**
| Method | Path | Purpose |
|---|---|---|
| POST | `/api/sessions` | Create session |
| GET | `/api/sessions` | List all sessions |
| POST | `/api/sessions/{id}/analyze` | Upload image + get GPT context + suggestions |
| POST | `/api/sessions/{id}/refine` | Refine prompt via GPT-4o |
| POST | `/api/sessions/{id}/generate` | Inpaint and save iteration |
| POST | `/api/sessions/{id}/iterations/{id}/evaluate` | Score result with GPT-4o |
| GET | `/api/sessions/{id}/history` | List iterations for session |
| POST | `/api/refine-text-prompt` | Refine T2I prompt (no session) |
| POST | `/api/text-to-image` | Generate from text prompt |

**Tests** (`backend/tests/`) mock Poe API calls. `conftest.py` sets a dummy `POE_API_KEY` before any imports. `analyze_image` mocks must return a dict `{"context": str, "suggestions": list}`, not a string.

### Frontend (`frontend/src/`)

Single-page React app. Two modes toggled from the header: **Inpainting** and **Text to Image**.

**State in `App.jsx`:**
- `getMaskBlob`, `getMaskedRegion`, `getClearMask`, `getFillMask` — imperative refs stored as state, populated via the `onMaskReady` callback from `CanvasMask`.
- `refineStale` — set `true` when the user edits their prompt or changes reference files after a refined prompt exists with "Refined" selected; blocks the Generate button until re-refined.
- `imageSuggestions` — populated from the `/analyze` response; shown in `PromptPanel`. "Apply" triggers an auto-refine → auto-generate sequence.
- `selectedModel` — passed to both `/generate` and `/text-to-image` API calls.

**Key components:**
- `CanvasMask.jsx` — dual-canvas (image layer + mask overlay). Resolution capped at 1200px (`maxPixels`); display size computed via `ResizeObserver` + JS object-fit:contain math. Exposes `{ exportMask, exportMaskedRegion, clearMask, fillEntireMask }` via `onMaskReady`. `isErasing` is a controlled prop from `App.jsx`.
- `PromptPanel.jsx` — four-column layout: User Prompt | AI Suggestions | Refined Prompt | Control Panel (model selector, reference images with clear button, Refined/Original radio, Refine + Generate buttons).
- `ResultPanel.jsx` — result image with `cursor-zoom-in`; click opens `ImageLightbox` (scroll-to-zoom, drag-to-pan, Esc to close). Download + Do Iterations buttons, evaluation score bars, horizontal-scroll history strip.
- `TextToImagePanel.jsx` — standalone T2I panel with same `ImageLightbox` on result; "Use as Inpainting Input" fetches the result and hands it back to `App.jsx`.

**Tailwind v4** — `@tailwindcss/vite` plugin, no `tailwind.config.js`. `@import "tailwindcss"` in `index.css` is all that's needed.

**Layout** (inpainting mode): CSS Grid `grid-rows-[3fr_1fr]` × `grid-cols-[3fr_1fr]` — top-left is the canvas, top-right is `ResultPanel`, bottom row is `PromptPanel`.

All API calls are in `api.js`, proxied through Vite to `http://localhost:8000`.

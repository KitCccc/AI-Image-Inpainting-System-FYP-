# LLM-Empowered Image Inpainting System — Design Spec

**Date:** 2026-04-06
**Project:** PolyU Year 2 Final Year Project

---

## Context

This system addresses the challenge of non-technical users struggling to write effective prompts for AI image inpainting. Users typically know *what* they want ("add a sunset") but not how to express it in a way that produces good results. The system uses a vision-capable LLM (GPT-4o) to bridge this gap: it analyzes the uploaded image for context, expands a vague user prompt into a detailed, context-aware instruction, and then evaluates the generated result — scoring it and providing actionable feedback. This creates a guided, iterative loop that makes inpainting accessible to non-technical users while remaining flexible for more experienced users who want to write their own prompts.

---

## Architecture

**Pattern:** Monorepo with two independent services — a Python FastAPI backend and a React + Vite frontend SPA. Each AI capability (prompt refinement, inpainting, evaluation) lives in its own Python module, callable independently and swappable without touching other modules.

```
FYP_Project/
├── backend/
│   ├── main.py               # FastAPI app, all routes
│   ├── db.py                 # SQLAlchemy + SQLite models
│   ├── modules/
│   │   ├── llm.py            # GPT-4o: image analysis + prompt refinement
│   │   ├── inpainting.py     # Nano-Banana 2 API adapter
│   │   └── evaluator.py      # GPT-4o: score output image
│   ├── uploads/              # Saved input/mask/reference/result images
│   └── requirements.txt
└── frontend/
    ├── src/
    │   ├── components/
    │   │   ├── CanvasMask.jsx      # Brush mask drawing over uploaded image
    │   │   ├── PromptPanel.jsx     # User prompt input + refined prompt display
    │   │   ├── ResultPanel.jsx     # Generated image + scores + feedback
    │   │   └── SessionSidebar.jsx  # Past sessions list
    │   ├── api.js                  # All fetch() calls to backend
    │   └── App.jsx                 # Three-column layout orchestrator
    ├── package.json
    └── vite.config.js
```

**Tech stack:**
- Backend: Python 3.11+, FastAPI, SQLAlchemy, SQLite, OpenAI SDK
- Frontend: React 18, Vite, HTML5 Canvas API
- LLM: GPT-4o (OpenAI API) — used for both prompt refinement and evaluation
- Inpainting: Nano-Banana 2 via Poe API — uses OpenAI SDK with `base_url="https://api.poe.com/v1"`, auth via `POE_API_KEY` env var, `client.responses.create(model="nano-banana-2", ...)`
- Storage: SQLite (local file), image files saved to `backend/uploads/`

---

## Module Responsibilities

### `modules/llm.py` — Prompt Refiner
- `analyze_image(image_path) -> str` — Send image to GPT-4o, return a brief context summary (scene description, dominant colours, style)
- `refine_prompt(image_path, user_prompt, context) -> dict` — Send image + context + user prompt to GPT-4o, return `{ refined_prompt, suggestions[] }`
- The refined prompt incorporates image context so it integrates seamlessly (e.g. matching lighting, colour palette, style)

### `modules/inpainting.py` — Inpainting Engine
- `generate(image_path, mask_path, prompt, reference_image_path=None) -> str` — Call Nano-Banana 2 via Poe API with image, mask, prompt, and optional reference; save result image to `uploads/`; return result image path
- Uses OpenAI SDK: `openai.OpenAI(api_key=POE_API_KEY, base_url="https://api.poe.com/v1")`, calls `client.responses.create(model="nano-banana-2", input=[...multimodal content...])`. Response image is extracted from `response.output` and saved to disk.
- Designed as a thin adapter: swapping to a different inpainting API only requires changing this file

### `modules/evaluator.py` — Output Evaluator
- `evaluate(original_image_path, result_image_path, prompt) -> dict` — Send both images + prompt to GPT-4o, return `{ quality_score, aesthetic_score, feedback }` where scores are 0–10
- GPT-4o compares result against the original and the prompt intent, scoring on Image Quality (sharpness, artefacts, coherence) and Image Aesthetic (composition, colour harmony, visual appeal)

### `db.py` — Data Layer
- `Session`: `id`, `created_at`, `original_image_path`
- `Iteration`: `id`, `session_id`, `created_at`, `user_prompt`, `refined_prompt`, `suggestions` (JSON-encoded list of strings), `mask_image_path`, `reference_image_path`, `result_image_path`, `quality_score` (Float, nullable), `aesthetic_score` (Float, nullable), `evaluation_feedback` (Text, nullable)
- Each "Generate" action creates one `Iteration` row, preserving the full history

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/sessions` | Create session, returns `session_id` |
| `POST` | `/api/sessions/{id}/analyze` | Upload image (triggers automatically on upload) → GPT-4o returns context summary; saves image to `uploads/` |
| `POST` | `/api/sessions/{id}/refine` | Send user prompt → returns refined prompt + suggestions |
| `POST` | `/api/sessions/{id}/generate` | Send mask + prompt + optional reference image → calls inpainting API with stored original; returns result image path |
| `POST` | `/api/sessions/{id}/iterations/{iter_id}/evaluate` | No body needed — backend loads original + result from DB; returns quality score, aesthetic score, feedback |
| `GET` | `/api/sessions/{id}/history` | Returns all iterations for a session |
| `GET` | `/api/sessions` | List all sessions |

Images are sent as `multipart/form-data`. Results are returned as JSON with image URLs pointing to `backend/uploads/`.

---

## Frontend UI Layout

Three-column single-page layout:

```
┌─────────────────────────────────────────────────────────────────┐
│  Header: "AI Image Inpainting System"          [Session History] │
├──────────────────┬──────────────────┬───────────────────────────┤
│   INPUT PANEL    │   PROMPT PANEL   │      RESULT PANEL         │
│                  │                  │                            │
│ [Upload Image]   │ Your prompt:     │ [Generated Image]          │
│                  │ ┌──────────────┐ │                            │
│ [Canvas w/ mask  │ │ I need a     │ │ Quality Score:    8.5/10   │
│  brush tool]     │ │ sunset       │ │ Aesthetic Score:  7.9/10   │
│                  │ └──────────────┘ │                            │
│ Brush size: ─○── │                  │ Feedback:                  │
│ [Clear Mask]     │ Refined prompt:  │ "The sunset blends well    │
│                  │ ┌──────────────┐ │  but the horizon line..."  │
│ [Reference Img]  │ │ An ultra-    │ │                            │
│ (optional)       │ │ realistic... │ │ [Use this / Try Again]     │
│                  │ └──────────────┘ │                            │
│                  │ Suggestions:     │ ── Iteration History ──    │
│                  │ • Try adding...  │ [v1] [v2] [v3 ✓]          │
│                  │                  │                            │
│                  │ [Generate ▶]     │                            │
└──────────────────┴──────────────────┴───────────────────────────┘
```

**Components:**
- `CanvasMask.jsx` — renders uploaded image as background, brush tool draws white strokes on a transparent overlay canvas, exports overlay as PNG mask on submit
- `PromptPanel.jsx` — textarea for user prompt, read-only display for refined prompt and suggestions list, "Refine" and "Generate" buttons
- `ResultPanel.jsx` — displays result image, quality/aesthetic score bars, feedback text, row of iteration thumbnails
- `SessionSidebar.jsx` — collapsible panel listing past sessions by date, click to reload any session
- `api.js` — typed fetch wrapper for all backend calls, handles `multipart/form-data` for image uploads

**UX flow for non-technical users:**
1. Upload a photo → it appears on the canvas; image analysis runs automatically in the background
2. Paint a brush stroke over the region to change
3. Type a short description of what they want
4. Click "Refine" (optional) → see the LLM expand the prompt; user can also skip and use their raw prompt
5. Click "Generate" → inpainting runs, then evaluation runs automatically; result + scores appear together
6. Read feedback, adjust prompt or mask, click "Generate" again
7. Previous versions appear as thumbnails — click any to compare

---

## Error Handling

Only at system boundaries:

| Boundary | Handling |
|----------|----------|
| Image upload | Reject non-image MIME types; enforce 10MB max size |
| No mask drawn | Warn user before generating; do not block (full-image edit is valid) |
| Empty prompt | Disable Generate button until prompt has content |
| GPT-4o API error | Show "Refinement unavailable — your prompt will be used as-is"; generation still proceeds |
| Nano-Banana 2 API error | Show error message with retry button; do not save failed iteration |
| Evaluation failure | Show scores as "N/A" with message; do not block user from iterating |

---

## Verification

End-to-end test procedure:

1. `cd backend && uvicorn main:app --reload` → open `http://localhost:8000/docs`, confirm all routes listed
2. `cd frontend && npm run dev` → open `http://localhost:5173`, confirm three-column layout renders
3. Upload a test image → confirm it appears on canvas
4. Paint a mask stroke → confirm white overlay visible
5. Type "add a cat" → click Refine → confirm refined prompt appears with suggestions
6. Click Generate → confirm result image appears in Result Panel
7. Confirm quality score + aesthetic score + feedback text all populate
8. Click Generate again with a different prompt → confirm v1, v2 thumbnails appear
9. Refresh page → open Session History → confirm session and both iterations still present
10. Confirm `backend/uploads/` contains all saved image files

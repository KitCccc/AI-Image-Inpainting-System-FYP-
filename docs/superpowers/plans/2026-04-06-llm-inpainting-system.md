# LLM-Empowered Image Inpainting System Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a web app where users upload an image, paint a mask, enter a vague prompt, and receive an LLM-refined inpainting result with quality scores and iterative history.

**Architecture:** Python FastAPI backend with three AI modules (LLM refiner, Nano-Banana 2 inpainting, GPT-4o evaluator) backed by SQLite. React + Vite frontend with canvas mask drawing, three-column layout, and session history.

**Tech Stack:** Python 3.11+, FastAPI, SQLAlchemy, SQLite, OpenAI SDK (GPT-4o + Poe/nano-banana-2), React 18, Vite, HTML5 Canvas, Pillow, pytest, httpx

---

## File Structure

```
FYP_Project/
├── .gitignore
├── .env                          # OPENAI_API_KEY, POE_API_KEY (gitignored)
├── backend/
│   ├── requirements.txt
│   ├── config.py                 # Load env vars
│   ├── db.py                     # SQLAlchemy models + engine + get_db
│   ├── main.py                   # FastAPI app, all routes, static file mount
│   ├── modules/
│   │   ├── __init__.py
│   │   ├── llm.py                # analyze_image(), refine_prompt()
│   │   ├── inpainting.py         # generate() via Poe API
│   │   └── evaluator.py          # evaluate() via GPT-4o
│   ├── uploads/                  # Runtime image storage (gitignored)
│   └── tests/
│       ├── __init__.py
│       ├── conftest.py           # test DB, test client, test image fixture
│       ├── test_db.py
│       ├── test_llm.py
│       ├── test_inpainting.py
│       ├── test_evaluator.py
│       └── test_routes.py
└── frontend/
    ├── package.json
    ├── vite.config.js
    ├── index.html
    └── src/
        ├── main.jsx
        ├── App.jsx               # Three-column layout + state
        ├── App.css
        ├── api.js                # All fetch() calls to backend
        └── components/
            ├── CanvasMask.jsx    # Image canvas + brush mask overlay
            ├── PromptPanel.jsx   # Prompt input, refined prompt, suggestions
            ├── ResultPanel.jsx   # Result image, scores, history thumbnails
            └── SessionSidebar.jsx  # Past sessions list
```

---

## Task 1: Project Scaffold

**Files:**
- Create: `backend/requirements.txt`
- Create: `backend/modules/__init__.py`
- Create: `backend/uploads/.gitkeep`
- Create: `backend/tests/__init__.py`
- Create: `.gitignore`
- Create: `.env`

- [ ] **Step 1: Create backend directory structure**

```bash
cd "d:/POLYU/Year2/FYP/FYP_Project"
mkdir -p backend/modules backend/tests backend/uploads
touch backend/modules/__init__.py backend/tests/__init__.py backend/uploads/.gitkeep
```

- [ ] **Step 2: Write requirements.txt**

Create `backend/requirements.txt`:

```
fastapi==0.115.0
uvicorn[standard]==0.30.6
sqlalchemy==2.0.35
openai>=1.66.0
pillow==10.4.0
python-multipart==0.0.12
python-dotenv==1.0.1
pytest==8.3.3
requests==2.32.3
```

Note: `openai>=1.66.0` is required for `client.responses.create()` (the Responses API). Install the latest version with `pip install --upgrade openai` if unsure.

- [ ] **Step 3: Write .gitignore**

Create `.gitignore` at project root:

```
.env
__pycache__/
*.pyc
*.pyo
*.pyd
.Python
*.db
backend/uploads/*
!backend/uploads/.gitkeep
node_modules/
frontend/dist/
.venv/
venv/
```

- [ ] **Step 4: Write .env**

Create `.env` at project root:

```
OPENAI_API_KEY=your_openai_api_key_here
POE_API_KEY=your_poe_api_key_here
```

- [ ] **Step 5: Install backend dependencies**

```bash
cd "d:/POLYU/Year2/FYP/FYP_Project/backend"
python -m venv .venv
source .venv/Scripts/activate   # Windows Git Bash
pip install -r requirements.txt
```

Expected: All packages install without errors.

- [ ] **Step 6: Commit**

```bash
cd "d:/POLYU/Year2/FYP/FYP_Project"
git init
git add backend/requirements.txt backend/modules/__init__.py backend/tests/__init__.py backend/uploads/.gitkeep .gitignore
git commit -m "chore: project scaffold and dependencies"
```

---

## Task 2: Config Module

**Files:**
- Create: `backend/config.py`

- [ ] **Step 1: Write config.py**

Create `backend/config.py`:

```python
import os
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "..", ".env"))

OPENAI_API_KEY: str = os.environ["OPENAI_API_KEY"]
POE_API_KEY: str = os.environ["POE_API_KEY"]
UPLOAD_DIR: str = os.path.join(os.path.dirname(__file__), "uploads")
DATABASE_URL: str = f"sqlite:///{os.path.join(os.path.dirname(__file__), 'inpainting.db')}"
```

- [ ] **Step 2: Verify config loads**

```bash
cd "d:/POLYU/Year2/FYP/FYP_Project/backend"
python -c "from config import OPENAI_API_KEY, POE_API_KEY; print('Keys loaded OK')"
```

Expected: `Keys loaded OK`

- [ ] **Step 3: Commit**

```bash
git add backend/config.py
git commit -m "feat: config module for env var loading"
```

---

## Task 3: Database Models

**Files:**
- Create: `backend/db.py`
- Create: `backend/tests/conftest.py`
- Create: `backend/tests/test_db.py`

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/test_db.py`:

```python
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.db import Base, Session, Iteration


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


def test_create_session(db_session):
    s = Session(original_image_path="/uploads/test/original.png")
    db_session.add(s)
    db_session.commit()
    assert s.id is not None
    assert s.created_at is not None


def test_create_iteration_links_to_session(db_session):
    s = Session(original_image_path="/uploads/test/original.png")
    db_session.add(s)
    db_session.commit()

    it = Iteration(
        session_id=s.id,
        user_prompt="add a sunset",
    )
    db_session.add(it)
    db_session.commit()

    assert it.id is not None
    assert it.session_id == s.id
    assert it.quality_score is None


def test_iteration_stores_scores(db_session):
    s = Session(original_image_path="/uploads/test/original.png")
    db_session.add(s)
    db_session.commit()

    it = Iteration(
        session_id=s.id,
        user_prompt="add a sunset",
        quality_score=8.5,
        aesthetic_score=7.9,
        evaluation_feedback="Looks good.",
    )
    db_session.add(it)
    db_session.commit()
    db_session.refresh(it)

    assert it.quality_score == 8.5
    assert it.aesthetic_score == 7.9
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
cd "d:/POLYU/Year2/FYP/FYP_Project/backend"
python -m pytest tests/test_db.py -v
```

Expected: `ImportError` — `backend.db` does not exist yet.

- [ ] **Step 3: Write db.py**

Create `backend/db.py`:

```python
import uuid
from datetime import datetime
from sqlalchemy import create_engine, Column, String, Float, Text, DateTime, ForeignKey
from sqlalchemy.orm import DeclarativeBase, relationship, sessionmaker

from config import DATABASE_URL


class Base(DeclarativeBase):
    pass


class Session(Base):
    __tablename__ = "sessions"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    created_at = Column(DateTime, default=datetime.utcnow)
    original_image_path = Column(String, nullable=True)

    iterations = relationship("Iteration", back_populates="session", order_by="Iteration.created_at")


class Iteration(Base):
    __tablename__ = "iterations"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(String, ForeignKey("sessions.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    user_prompt = Column(String, nullable=False)
    refined_prompt = Column(String, nullable=True)
    suggestions = Column(Text, nullable=True)  # JSON-encoded list[str]
    mask_image_path = Column(String, nullable=True)
    reference_image_path = Column(String, nullable=True)
    result_image_path = Column(String, nullable=True)
    quality_score = Column(Float, nullable=True)
    aesthetic_score = Column(Float, nullable=True)
    evaluation_feedback = Column(Text, nullable=True)

    session = relationship("Session", back_populates="iterations")


engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

- [ ] **Step 4: Write conftest.py**

Create `backend/tests/conftest.py`:

```python
import os
import sys

# Set dummy API keys BEFORE any backend imports (config.py reads env at import time)
os.environ.setdefault("OPENAI_API_KEY", "test-openai-key")
os.environ.setdefault("POE_API_KEY", "test-poe-key")

# Make backend/ importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from db import Base


@pytest.fixture
def test_image(tmp_path):
    """Create a 100x100 red PNG for use in tests."""
    img = Image.new("RGB", (100, 100), color=(200, 50, 50))
    path = tmp_path / "test.png"
    img.save(str(path))
    return str(path)


@pytest.fixture
def test_mask(tmp_path):
    """Create a 100x100 white PNG mask for use in tests."""
    img = Image.new("RGB", (100, 100), color=(255, 255, 255))
    path = tmp_path / "mask.png"
    img.save(str(path))
    return str(path)
```

- [ ] **Step 5: Run tests to confirm they pass**

```bash
cd "d:/POLYU/Year2/FYP/FYP_Project/backend"
python -m pytest tests/test_db.py -v
```

Expected: All 3 tests PASS.

- [ ] **Step 6: Commit**

```bash
git add backend/db.py backend/tests/conftest.py backend/tests/test_db.py
git commit -m "feat: SQLAlchemy models for Session and Iteration"
```

---

## Task 4: LLM Module — analyze_image

**Files:**
- Create: `backend/modules/llm.py`
- Create: `backend/tests/test_llm.py`

- [ ] **Step 1: Write the failing test**

Create `backend/tests/test_llm.py`:

```python
import pytest
from unittest.mock import patch, MagicMock


def test_analyze_image_returns_context_string(test_image):
    mock_response = MagicMock()
    mock_response.choices[0].message.content = "A red background with uniform color."

    with patch("modules.llm.openai_client.chat.completions.create", return_value=mock_response):
        from modules.llm import analyze_image
        result = analyze_image(test_image)

    assert isinstance(result, str)
    assert len(result) > 0


def test_analyze_image_encodes_image_as_base64(test_image):
    mock_response = MagicMock()
    mock_response.choices[0].message.content = "Some description."
    captured = {}

    def capture_call(**kwargs):
        captured["messages"] = kwargs["messages"]
        return mock_response

    with patch("modules.llm.openai_client.chat.completions.create", side_effect=capture_call):
        from modules.llm import analyze_image
        analyze_image(test_image)

    content = captured["messages"][0]["content"]
    image_item = next(c for c in content if c["type"] == "image_url")
    assert image_item["image_url"]["url"].startswith("data:image/png;base64,")
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
python -m pytest tests/test_llm.py -v
```

Expected: `ImportError` — `modules.llm` does not exist yet.

- [ ] **Step 3: Write modules/llm.py with analyze_image**

Create `backend/modules/llm.py`:

```python
import base64
import json
import openai

from config import OPENAI_API_KEY

openai_client = openai.OpenAI(api_key=OPENAI_API_KEY)


def _encode_image(image_path: str) -> str:
    """Return base64-encoded PNG data URI."""
    with open(image_path, "rb") as f:
        data = base64.b64encode(f.read()).decode("utf-8")
    return f"data:image/png;base64,{data}"


def analyze_image(image_path: str) -> str:
    """Analyze image with GPT-4o. Returns a 2-3 sentence context summary."""
    response = openai_client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {"url": _encode_image(image_path)},
                    },
                    {
                        "type": "text",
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
        max_tokens=200,
    )
    return response.choices[0].message.content
```

- [ ] **Step 4: Run tests to confirm they pass**

```bash
python -m pytest tests/test_llm.py -v
```

Expected: Both tests PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/modules/llm.py backend/tests/test_llm.py
git commit -m "feat: llm.analyze_image with GPT-4o vision"
```

---

## Task 5: LLM Module — refine_prompt

**Files:**
- Modify: `backend/modules/llm.py`
- Modify: `backend/tests/test_llm.py`

- [ ] **Step 1: Add the failing tests**

Append to `backend/tests/test_llm.py`:

```python
def test_refine_prompt_returns_dict_with_keys(test_image):
    mock_response = MagicMock()
    mock_response.choices[0].message.content = json.dumps({
        "refined_prompt": "A vivid sunset with warm orange hues.",
        "suggestions": ["Try specifying time of day", "Add cloud details"],
    })

    with patch("modules.llm.openai_client.chat.completions.create", return_value=mock_response):
        from modules.llm import refine_prompt
        result = refine_prompt(test_image, "add a sunset", "A plain red background.")

    assert "refined_prompt" in result
    assert "suggestions" in result
    assert isinstance(result["suggestions"], list)


def test_refine_prompt_handles_invalid_json(test_image):
    mock_response = MagicMock()
    mock_response.choices[0].message.content = "Not valid JSON at all."

    with patch("modules.llm.openai_client.chat.completions.create", return_value=mock_response):
        from modules.llm import refine_prompt
        result = refine_prompt(test_image, "add a sunset", "A plain red background.")

    # Falls back gracefully: user_prompt passed through
    assert result["refined_prompt"] == "add a sunset"
    assert result["suggestions"] == []
```

Add `import json` to the top of `test_llm.py`.

- [ ] **Step 2: Run new tests to confirm they fail**

```bash
python -m pytest tests/test_llm.py::test_refine_prompt_returns_dict_with_keys tests/test_llm.py::test_refine_prompt_handles_invalid_json -v
```

Expected: `ImportError` — `refine_prompt` not defined yet.

- [ ] **Step 3: Add refine_prompt to modules/llm.py**

Append to `backend/modules/llm.py`:

```python
def refine_prompt(image_path: str, user_prompt: str, context: str) -> dict:
    """Expand a vague user prompt into a detailed inpainting prompt.

    Returns: {"refined_prompt": str, "suggestions": list[str]}
    Falls back to user_prompt on JSON parse error.
    """
    system = (
        "You are an expert at writing text-to-image inpainting prompts. "
        "Return ONLY a JSON object — no markdown, no explanation."
    )
    user_message = (
        f"Image context: {context}\n"
        f"User request: {user_prompt}\n\n"
        "Return JSON with:\n"
        '- "refined_prompt": a detailed 2-3 sentence prompt that matches the image style, '
        "lighting, and color palette\n"
        '- "suggestions": list of 2-3 short alternative approaches\n'
        "The refined prompt must integrate seamlessly with the existing image."
    )
    response = openai_client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": system},
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {"url": _encode_image(image_path)},
                    },
                    {"type": "text", "text": user_message},
                ],
            },
        ],
        max_tokens=500,
    )
    raw = response.choices[0].message.content
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        return {"refined_prompt": user_prompt, "suggestions": []}
```

Add `import json` at the top of `modules/llm.py`.

- [ ] **Step 4: Run all LLM tests**

```bash
python -m pytest tests/test_llm.py -v
```

Expected: All 4 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/modules/llm.py backend/tests/test_llm.py
git commit -m "feat: llm.refine_prompt with GPT-4o JSON output"
```

---

## Task 6: Inpainting Module

**Files:**
- Create: `backend/modules/inpainting.py`
- Create: `backend/tests/test_inpainting.py`

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/test_inpainting.py`:

```python
import os
import pytest
from unittest.mock import patch, MagicMock


def test_generate_calls_poe_api(test_image, test_mask, tmp_path):
    mock_response = MagicMock()
    mock_response.output_text = "https://example.com/result.png"

    fake_img_bytes = open(test_image, "rb").read()

    with patch("modules.inpainting.poe_client.responses.create", return_value=mock_response), \
         patch("modules.inpainting.requests.get") as mock_get:
        mock_get.return_value.content = fake_img_bytes
        mock_get.return_value.raise_for_status = lambda: None

        from modules.inpainting import generate
        result_path = generate(test_image, test_mask, "add a sunset", out_dir=str(tmp_path))

    assert os.path.exists(result_path)


def test_generate_saves_result_image(test_image, test_mask, tmp_path):
    mock_response = MagicMock()
    mock_response.output_text = "https://example.com/result.png"

    fake_img_bytes = open(test_image, "rb").read()

    with patch("modules.inpainting.poe_client.responses.create", return_value=mock_response), \
         patch("modules.inpainting.requests.get") as mock_get:
        mock_get.return_value.content = fake_img_bytes
        mock_get.return_value.raise_for_status = lambda: None

        from modules.inpainting import generate
        result_path = generate(test_image, test_mask, "add a sunset", out_dir=str(tmp_path))

    assert result_path.endswith(".png")
    assert os.path.getsize(result_path) > 0
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
python -m pytest tests/test_inpainting.py -v
```

Expected: `ImportError` — `modules.inpainting` does not exist.

- [ ] **Step 3: Write modules/inpainting.py**

Create `backend/modules/inpainting.py`:

```python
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
```

- [ ] **Step 4: Run tests to confirm they pass**

```bash
python -m pytest tests/test_inpainting.py -v
```

Expected: Both tests PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/modules/inpainting.py backend/tests/test_inpainting.py
git commit -m "feat: inpainting module via Poe nano-banana-2 API"
```

---

## Task 7: Evaluator Module

**Files:**
- Create: `backend/modules/evaluator.py`
- Create: `backend/tests/test_evaluator.py`

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/test_evaluator.py`:

```python
import json
import pytest
from unittest.mock import patch, MagicMock


def test_evaluate_returns_expected_keys(test_image):
    mock_response = MagicMock()
    mock_response.choices[0].message.content = json.dumps({
        "quality_score": 8.5,
        "aesthetic_score": 7.9,
        "feedback": "The sunset blends well with the scene.",
    })

    with patch("modules.evaluator.openai_client.chat.completions.create", return_value=mock_response):
        from modules.evaluator import evaluate
        result = evaluate(test_image, test_image, "add a sunset")

    assert "quality_score" in result
    assert "aesthetic_score" in result
    assert "feedback" in result
    assert 0 <= result["quality_score"] <= 10
    assert 0 <= result["aesthetic_score"] <= 10


def test_evaluate_handles_invalid_json(test_image):
    mock_response = MagicMock()
    mock_response.choices[0].message.content = "I cannot evaluate this."

    with patch("modules.evaluator.openai_client.chat.completions.create", return_value=mock_response):
        from modules.evaluator import evaluate
        result = evaluate(test_image, test_image, "add a sunset")

    assert result["quality_score"] is None
    assert result["aesthetic_score"] is None
    assert isinstance(result["feedback"], str)
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
python -m pytest tests/test_evaluator.py -v
```

Expected: `ImportError` — `modules.evaluator` does not exist.

- [ ] **Step 3: Write modules/evaluator.py**

Create `backend/modules/evaluator.py`:

```python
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
```

- [ ] **Step 4: Run tests to confirm they pass**

```bash
python -m pytest tests/test_evaluator.py -v
```

Expected: Both tests PASS.

- [ ] **Step 5: Run all backend module tests**

```bash
python -m pytest tests/test_db.py tests/test_llm.py tests/test_inpainting.py tests/test_evaluator.py -v
```

Expected: All 9 tests PASS.

- [ ] **Step 6: Commit**

```bash
git add backend/modules/evaluator.py backend/tests/test_evaluator.py
git commit -m "feat: evaluator module with GPT-4o scoring"
```

---

## Task 8: FastAPI App — Session & History Routes

**Files:**
- Create: `backend/main.py`
- Create: `backend/tests/test_routes.py`

- [ ] **Step 1: Write the failing tests for session routes**

Create `backend/tests/test_routes.py`:

```python
import os
import sys
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from db import Base, get_db
from main import app

# Override DB with in-memory SQLite for all tests
TEST_DB_URL = "sqlite:///:memory:"
test_engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
Base.metadata.create_all(bind=test_engine)


def override_get_db():
    db = TestSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


def test_create_session_returns_id():
    response = client.post("/api/sessions")
    assert response.status_code == 200
    data = response.json()
    assert "session_id" in data
    assert len(data["session_id"]) > 0


def test_list_sessions_returns_list():
    client.post("/api/sessions")
    response = client.get("/api/sessions")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_history_returns_empty_for_new_session():
    session_resp = client.post("/api/sessions")
    sid = session_resp.json()["session_id"]

    response = client.get(f"/api/sessions/{sid}/history")
    assert response.status_code == 200
    assert response.json() == []


def test_history_returns_404_for_unknown_session():
    response = client.get("/api/sessions/nonexistent-id/history")
    assert response.status_code == 404
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
python -m pytest tests/test_routes.py::test_create_session_returns_id tests/test_routes.py::test_list_sessions_returns_list tests/test_routes.py::test_history_returns_empty_for_new_session tests/test_routes.py::test_history_returns_404_for_unknown_session -v
```

Expected: `ImportError` — `main` does not exist.

- [ ] **Step 3: Write main.py with session and history routes**

Create `backend/main.py`:

```python
import os
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session as DBSession

from config import UPLOAD_DIR
from db import Session, Iteration, get_db, init_db

app = FastAPI(title="LLM Inpainting API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs(UPLOAD_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")


@app.on_event("startup")
def on_startup():
    init_db()


@app.post("/api/sessions")
def create_session(db: DBSession = Depends(get_db)):
    session = Session()
    db.add(session)
    db.commit()
    db.refresh(session)
    return {"session_id": session.id}


@app.get("/api/sessions")
def list_sessions(db: DBSession = Depends(get_db)):
    sessions = db.query(Session).order_by(Session.created_at.desc()).all()
    return [
        {
            "session_id": s.id,
            "created_at": s.created_at.isoformat(),
            "original_image_url": (
                f"/uploads/{os.path.relpath(s.original_image_path, UPLOAD_DIR).replace(os.sep, '/')}"
                if s.original_image_path else None
            ),
        }
        for s in sessions
    ]


@app.get("/api/sessions/{session_id}/history")
def get_history(session_id: str, db: DBSession = Depends(get_db)):
    session = db.query(Session).filter(Session.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    def image_url(path):
        if not path:
            return None
        return f"/uploads/{os.path.relpath(path, UPLOAD_DIR).replace(os.sep, '/')}"

    return [
        {
            "iteration_id": it.id,
            "created_at": it.created_at.isoformat(),
            "user_prompt": it.user_prompt,
            "refined_prompt": it.refined_prompt,
            "suggestions": it.suggestions,
            "result_image_url": image_url(it.result_image_path),
            "quality_score": it.quality_score,
            "aesthetic_score": it.aesthetic_score,
            "evaluation_feedback": it.evaluation_feedback,
        }
        for it in session.iterations
    ]
```

- [ ] **Step 4: Run session/history tests to confirm they pass**

```bash
python -m pytest tests/test_routes.py::test_create_session_returns_id tests/test_routes.py::test_list_sessions_returns_list tests/test_routes.py::test_history_returns_empty_for_new_session tests/test_routes.py::test_history_returns_404_for_unknown_session -v
```

Expected: All 4 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/main.py backend/tests/test_routes.py
git commit -m "feat: FastAPI session creation, list, and history routes"
```

---

## Task 9: FastAPI App — AI Pipeline Routes

**Files:**
- Modify: `backend/main.py`
- Modify: `backend/tests/test_routes.py`

- [ ] **Step 1: Add failing tests for AI pipeline routes**

Append to `backend/tests/test_routes.py`:

```python
import json
from unittest.mock import patch


def test_analyze_creates_session_context(test_image):
    session_resp = client.post("/api/sessions")
    sid = session_resp.json()["session_id"]

    with patch("main.analyze_image", return_value="A red test image."):
        with open(test_image, "rb") as f:
            response = client.post(
                f"/api/sessions/{sid}/analyze",
                files={"image": ("test.png", f, "image/png")},
            )

    assert response.status_code == 200
    data = response.json()
    assert "context" in data
    assert data["context"] == "A red test image."


def test_refine_returns_refined_prompt(test_image):
    session_resp = client.post("/api/sessions")
    sid = session_resp.json()["session_id"]

    # First analyze to store original image
    with patch("main.analyze_image", return_value="A red image."):
        with open(test_image, "rb") as f:
            client.post(
                f"/api/sessions/{sid}/analyze",
                files={"image": ("test.png", f, "image/png")},
            )

    with patch("main.refine_prompt", return_value={
        "refined_prompt": "A vivid red sunset.",
        "suggestions": ["Try adding clouds"],
    }):
        response = client.post(
            f"/api/sessions/{sid}/refine",
            json={"user_prompt": "add a sunset"},
        )

    assert response.status_code == 200
    data = response.json()
    assert data["refined_prompt"] == "A vivid red sunset."
    assert isinstance(data["suggestions"], list)


def test_generate_creates_iteration(test_image, test_mask):
    session_resp = client.post("/api/sessions")
    sid = session_resp.json()["session_id"]

    with patch("main.analyze_image", return_value="A red image."):
        with open(test_image, "rb") as f:
            client.post(
                f"/api/sessions/{sid}/analyze",
                files={"image": ("test.png", f, "image/png")},
            )

    fake_result = test_image  # reuse test image as fake result
    with patch("main.inpainting_generate", return_value=fake_result), \
         patch("main.evaluate", return_value={
             "quality_score": 8.0, "aesthetic_score": 7.5, "feedback": "Looks good."
         }):
        with open(test_mask, "rb") as f:
            response = client.post(
                f"/api/sessions/{sid}/generate",
                data={"prompt": "add a sunset"},
                files={"mask": ("mask.png", f, "image/png")},
            )

    assert response.status_code == 200
    data = response.json()
    assert "iteration_id" in data
    assert data["quality_score"] == 8.0
    assert data["aesthetic_score"] == 7.5
```

Add `import json` and `from unittest.mock import patch` at the top of `test_routes.py`.

- [ ] **Step 2: Run new tests to confirm they fail**

```bash
python -m pytest tests/test_routes.py::test_analyze_creates_session_context tests/test_routes.py::test_refine_returns_refined_prompt tests/test_routes.py::test_generate_creates_iteration -v
```

Expected: FAIL — routes do not exist yet.

- [ ] **Step 3: Replace main.py with the complete version**

Replace `backend/main.py` entirely (keeps all session routes, adds AI pipeline routes with all imports at the top):

```python
import json
import os
import uuid
from pydantic import BaseModel
from fastapi import FastAPI, Depends, Form, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session as DBSession

from config import UPLOAD_DIR
from db import Session, Iteration, get_db, init_db
from modules.llm import analyze_image, refine_prompt
from modules.inpainting import generate as inpainting_generate
from modules.evaluator import evaluate

app = FastAPI(title="LLM Inpainting API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs(UPLOAD_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")


@app.on_event("startup")
def on_startup():
    init_db()


@app.post("/api/sessions")
def create_session(db: DBSession = Depends(get_db)):
    session = Session()
    db.add(session)
    db.commit()
    db.refresh(session)
    return {"session_id": session.id}


@app.get("/api/sessions")
def list_sessions(db: DBSession = Depends(get_db)):
    sessions = db.query(Session).order_by(Session.created_at.desc()).all()
    return [
        {
            "session_id": s.id,
            "created_at": s.created_at.isoformat(),
            "original_image_url": (
                f"/uploads/{os.path.relpath(s.original_image_path, UPLOAD_DIR).replace(os.sep, '/')}"
                if s.original_image_path else None
            ),
        }
        for s in sessions
    ]


@app.get("/api/sessions/{session_id}/history")
def get_history(session_id: str, db: DBSession = Depends(get_db)):
    session = db.query(Session).filter(Session.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    def image_url(path):
        if not path:
            return None
        return f"/uploads/{os.path.relpath(path, UPLOAD_DIR).replace(os.sep, '/')}"

    return [
        {
            "iteration_id": it.id,
            "created_at": it.created_at.isoformat(),
            "user_prompt": it.user_prompt,
            "refined_prompt": it.refined_prompt,
            "suggestions": it.suggestions,
            "result_image_url": image_url(it.result_image_path),
            "quality_score": it.quality_score,
            "aesthetic_score": it.aesthetic_score,
            "evaluation_feedback": it.evaluation_feedback,
        }
        for it in session.iterations
    ]


class RefineRequest(BaseModel):
    user_prompt: str


@app.post("/api/sessions/{session_id}/analyze")
async def analyze_session_image(
    session_id: str,
    image: UploadFile = File(...),
    db: DBSession = Depends(get_db),
):
    session = db.query(Session).filter(Session.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Validate image MIME type and size
    if not image.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")
    contents = await image.read()
    if len(contents) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image exceeds 10MB limit")

    # Save original image
    session_dir = os.path.join(UPLOAD_DIR, session_id)
    os.makedirs(session_dir, exist_ok=True)
    original_path = os.path.join(session_dir, "original.png")
    with open(original_path, "wb") as f:
        f.write(contents)

    session.original_image_path = original_path
    db.commit()

    context = analyze_image(original_path)
    return {
        "context": context,
        "image_url": f"/uploads/{session_id}/original.png",
    }


@app.post("/api/sessions/{session_id}/refine")
def refine_session_prompt(
    session_id: str,
    body: RefineRequest,
    db: DBSession = Depends(get_db),
):
    session = db.query(Session).filter(Session.id == session_id).first()
    if not session or not session.original_image_path:
        raise HTTPException(status_code=404, detail="Session or image not found")

    result = refine_prompt(session.original_image_path, body.user_prompt, "")
    return {
        "refined_prompt": result.get("refined_prompt", body.user_prompt),
        "suggestions": result.get("suggestions", []),
    }


@app.post("/api/sessions/{session_id}/generate")
async def generate_inpainting(
    session_id: str,
    prompt: str = Form(...),
    refined_prompt: str = Form(None),
    mask: UploadFile = File(...),
    reference_image: UploadFile = File(None),
    db: DBSession = Depends(get_db),
):
    session = db.query(Session).filter(Session.id == session_id).first()
    if not session or not session.original_image_path:
        raise HTTPException(status_code=404, detail="Session or original image not found")

    iteration_id = str(uuid.uuid4())
    iter_dir = os.path.join(UPLOAD_DIR, session_id, iteration_id)
    os.makedirs(iter_dir, exist_ok=True)

    # Save mask
    mask_path = os.path.join(iter_dir, "mask.png")
    with open(mask_path, "wb") as f:
        f.write(await mask.read())

    # Save reference image if provided
    ref_path = None
    if reference_image and reference_image.filename:
        ref_path = os.path.join(iter_dir, "reference.png")
        with open(ref_path, "wb") as f:
            f.write(await reference_image.read())

    # Run inpainting
    effective_prompt = refined_prompt or prompt
    result_path = inpainting_generate(
        session.original_image_path, mask_path, effective_prompt, ref_path, out_dir=iter_dir
    )

    # Auto-evaluate
    eval_result = evaluate(session.original_image_path, result_path, effective_prompt)

    # Save iteration to DB
    iteration = Iteration(
        id=iteration_id,
        session_id=session_id,
        user_prompt=prompt,
        refined_prompt=refined_prompt,
        mask_image_path=mask_path,
        reference_image_path=ref_path,
        result_image_path=result_path,
        quality_score=eval_result.get("quality_score"),
        aesthetic_score=eval_result.get("aesthetic_score"),
        evaluation_feedback=eval_result.get("feedback"),
    )
    db.add(iteration)
    db.commit()

    def image_url(path):
        return f"/uploads/{os.path.relpath(path, UPLOAD_DIR).replace(os.sep, '/')}"

    return {
        "iteration_id": iteration_id,
        "result_image_url": image_url(result_path),
        "quality_score": eval_result.get("quality_score"),
        "aesthetic_score": eval_result.get("aesthetic_score"),
        "evaluation_feedback": eval_result.get("feedback"),
    }


@app.post("/api/sessions/{session_id}/iterations/{iteration_id}/evaluate")
def re_evaluate(
    session_id: str,
    iteration_id: str,
    db: DBSession = Depends(get_db),
):
    session = db.query(Session).filter(Session.id == session_id).first()
    iteration = db.query(Iteration).filter(Iteration.id == iteration_id).first()
    if not session or not iteration:
        raise HTTPException(status_code=404, detail="Session or iteration not found")

    eval_result = evaluate(session.original_image_path, iteration.result_image_path, iteration.user_prompt)
    iteration.quality_score = eval_result.get("quality_score")
    iteration.aesthetic_score = eval_result.get("aesthetic_score")
    iteration.evaluation_feedback = eval_result.get("feedback")
    db.commit()

    return eval_result
```

- [ ] **Step 4: Run all route tests**

```bash
python -m pytest tests/test_routes.py -v
```

Expected: All 7 tests PASS.

- [ ] **Step 5: Run complete backend test suite**

```bash
python -m pytest tests/ -v
```

Expected: All 16 tests PASS.

- [ ] **Step 6: Smoke test the running server**

```bash
uvicorn main:app --reload &
sleep 2
curl -s http://localhost:8000/docs | grep -o "Swagger UI"
```

Expected: `Swagger UI` in output. Open `http://localhost:8000/docs` in browser — all 7 routes listed.

- [ ] **Step 7: Commit**

```bash
git add backend/main.py backend/tests/test_routes.py
git commit -m "feat: FastAPI AI pipeline routes (analyze, refine, generate, evaluate)"
```

---

## Task 10: Frontend Scaffold

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/vite.config.js`
- Create: `frontend/index.html`
- Create: `frontend/src/main.jsx`

- [ ] **Step 1: Initialise frontend with Vite**

```bash
cd "d:/POLYU/Year2/FYP/FYP_Project"
npm create vite@latest frontend -- --template react
cd frontend
npm install
```

Expected: `frontend/` populated with React + Vite scaffold. `npm run dev` starts a dev server.

- [ ] **Step 2: Overwrite vite.config.js to proxy API calls**

Replace `frontend/vite.config.js`:

```js
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': 'http://localhost:8000',
      '/uploads': 'http://localhost:8000',
    },
  },
})
```

This proxies `/api/*` and `/uploads/*` to the FastAPI backend during development — no CORS issues and no hard-coded URLs in the frontend.

- [ ] **Step 3: Replace frontend/src/App.jsx with empty scaffold**

Replace `frontend/src/App.jsx`:

```jsx
export default function App() {
  return <div>Loading...</div>
}
```

- [ ] **Step 4: Verify dev server starts**

```bash
cd "d:/POLYU/Year2/FYP/FYP_Project/frontend"
npm run dev
```

Expected: Server starts at `http://localhost:5173`, page shows "Loading...".

- [ ] **Step 5: Commit**

```bash
cd "d:/POLYU/Year2/FYP/FYP_Project"
git add frontend/
git commit -m "feat: React + Vite frontend scaffold with API proxy"
```

---

## Task 11: api.js

**Files:**
- Create: `frontend/src/api.js`

- [ ] **Step 1: Write api.js**

Create `frontend/src/api.js`:

```js
const BASE = '/api'

export async function createSession() {
  const res = await fetch(`${BASE}/sessions`, { method: 'POST' })
  if (!res.ok) throw new Error('Failed to create session')
  return res.json() // { session_id }
}

export async function listSessions() {
  const res = await fetch(`${BASE}/sessions`)
  if (!res.ok) throw new Error('Failed to list sessions')
  return res.json() // [{ session_id, created_at, original_image_url }]
}

export async function analyzeImage(sessionId, imageFile) {
  const form = new FormData()
  form.append('image', imageFile)
  const res = await fetch(`${BASE}/sessions/${sessionId}/analyze`, {
    method: 'POST',
    body: form,
  })
  if (!res.ok) throw new Error('Failed to analyze image')
  return res.json() // { context, image_url }
}

export async function refinePrompt(sessionId, userPrompt) {
  const res = await fetch(`${BASE}/sessions/${sessionId}/refine`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ user_prompt: userPrompt }),
  })
  if (!res.ok) throw new Error('Failed to refine prompt')
  return res.json() // { refined_prompt, suggestions }
}

export async function generateInpainting(sessionId, { maskBlob, prompt, refinedPrompt, referenceFile }) {
  const form = new FormData()
  form.append('mask', maskBlob, 'mask.png')
  form.append('prompt', prompt)
  if (refinedPrompt) form.append('refined_prompt', refinedPrompt)
  if (referenceFile) form.append('reference_image', referenceFile)
  const res = await fetch(`${BASE}/sessions/${sessionId}/generate`, {
    method: 'POST',
    body: form,
  })
  if (!res.ok) throw new Error('Failed to generate inpainting')
  return res.json() // { iteration_id, result_image_url, quality_score, aesthetic_score, evaluation_feedback }
}

export async function getHistory(sessionId) {
  const res = await fetch(`${BASE}/sessions/${sessionId}/history`)
  if (!res.ok) throw new Error('Failed to get history')
  return res.json() // [{ iteration_id, ... }]
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/api.js
git commit -m "feat: api.js — typed fetch wrappers for all backend endpoints"
```

---

## Task 12: CanvasMask Component

**Files:**
- Create: `frontend/src/components/CanvasMask.jsx`

- [ ] **Step 1: Write CanvasMask.jsx**

Create `frontend/src/components/CanvasMask.jsx`:

```jsx
import { useRef, useEffect, useState, useCallback } from 'react'

export default function CanvasMask({ imageUrl, brushSize, onMaskReady }) {
  const imageCanvasRef = useRef(null)
  const maskCanvasRef = useRef(null)
  const [isDrawing, setIsDrawing] = useState(false)
  const [dimensions, setDimensions] = useState({ width: 512, height: 512 })

  // Draw the uploaded image onto the background canvas
  useEffect(() => {
    if (!imageUrl) return
    const img = new Image()
    img.onload = () => {
      const maxW = 512
      const scale = Math.min(1, maxW / img.naturalWidth)
      const w = Math.round(img.naturalWidth * scale)
      const h = Math.round(img.naturalHeight * scale)
      setDimensions({ width: w, height: h })

      const ctx = imageCanvasRef.current.getContext('2d')
      imageCanvasRef.current.width = w
      imageCanvasRef.current.height = h
      ctx.drawImage(img, 0, 0, w, h)

      maskCanvasRef.current.width = w
      maskCanvasRef.current.height = h
      // Black background (unmasked)
      const mCtx = maskCanvasRef.current.getContext('2d')
      mCtx.fillStyle = 'black'
      mCtx.fillRect(0, 0, w, h)
    }
    img.src = imageUrl
  }, [imageUrl])

  const getPos = (e) => {
    const rect = maskCanvasRef.current.getBoundingClientRect()
    return {
      x: (e.clientX - rect.left) * (dimensions.width / rect.width),
      y: (e.clientY - rect.top) * (dimensions.height / rect.height),
    }
  }

  const startDraw = (e) => {
    setIsDrawing(true)
    draw(e)
  }

  const draw = useCallback((e) => {
    if (!isDrawing && e.type !== 'mousedown') return
    const ctx = maskCanvasRef.current.getContext('2d')
    const { x, y } = getPos(e)
    ctx.fillStyle = 'white'
    ctx.beginPath()
    ctx.arc(x, y, brushSize / 2, 0, Math.PI * 2)
    ctx.fill()
  }, [isDrawing, brushSize, dimensions])

  const stopDraw = () => setIsDrawing(false)

  const clearMask = () => {
    const ctx = maskCanvasRef.current.getContext('2d')
    ctx.fillStyle = 'black'
    ctx.fillRect(0, 0, dimensions.width, dimensions.height)
  }

  const exportMask = useCallback(() => {
    return new Promise((resolve) => {
      maskCanvasRef.current.toBlob((blob) => resolve(blob), 'image/png')
    })
  }, [])

  // Expose exportMask via callback ref pattern
  useEffect(() => {
    if (onMaskReady) onMaskReady(exportMask)
  }, [exportMask, onMaskReady])

  return (
    <div style={{ position: 'relative', display: 'inline-block' }}>
      <canvas ref={imageCanvasRef} style={{ display: 'block' }} />
      <canvas
        ref={maskCanvasRef}
        style={{
          position: 'absolute', top: 0, left: 0,
          opacity: 0.5, cursor: 'crosshair',
        }}
        onMouseDown={startDraw}
        onMouseMove={draw}
        onMouseUp={stopDraw}
        onMouseLeave={stopDraw}
      />
      <button onClick={clearMask} style={{ marginTop: 8, display: 'block' }}>
        Clear Mask
      </button>
    </div>
  )
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/components/CanvasMask.jsx
git commit -m "feat: CanvasMask component with brush drawing and mask export"
```

---

## Task 13: PromptPanel Component

**Files:**
- Create: `frontend/src/components/PromptPanel.jsx`

- [ ] **Step 1: Write PromptPanel.jsx**

Create `frontend/src/components/PromptPanel.jsx`:

```jsx
export default function PromptPanel({
  userPrompt, onUserPromptChange,
  refinedPrompt, suggestions,
  onRefine, onGenerate,
  isRefining, isGenerating,
  referenceFile, onReferenceFileChange,
}) {
  return (
    <div className="panel prompt-panel">
      <h3>Prompt</h3>

      <label>Your prompt</label>
      <textarea
        value={userPrompt}
        onChange={(e) => onUserPromptChange(e.target.value)}
        placeholder="Describe what you want to add or change..."
        rows={3}
      />

      <div className="button-row">
        <button onClick={onRefine} disabled={!userPrompt || isRefining}>
          {isRefining ? 'Refining...' : 'Refine Prompt'}
        </button>
      </div>

      {refinedPrompt && (
        <div className="refined-section">
          <label>Refined prompt</label>
          <div className="refined-prompt">{refinedPrompt}</div>
          {suggestions.length > 0 && (
            <ul className="suggestions">
              {suggestions.map((s, i) => <li key={i}>{s}</li>)}
            </ul>
          )}
        </div>
      )}

      <label style={{ marginTop: 16 }}>Reference image (optional)</label>
      <input
        type="file"
        accept="image/*"
        onChange={(e) => onReferenceFileChange(e.target.files[0] || null)}
      />

      <button
        className="generate-btn"
        onClick={onGenerate}
        disabled={!userPrompt || isGenerating}
      >
        {isGenerating ? 'Generating...' : 'Generate ▶'}
      </button>
    </div>
  )
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/components/PromptPanel.jsx
git commit -m "feat: PromptPanel component with prompt input and refined prompt display"
```

---

## Task 14: ResultPanel Component

**Files:**
- Create: `frontend/src/components/ResultPanel.jsx`

- [ ] **Step 1: Write ResultPanel.jsx**

Create `frontend/src/components/ResultPanel.jsx`:

```jsx
export default function ResultPanel({ current, history, onSelectIteration }) {
  if (!current && history.length === 0) {
    return (
      <div className="panel result-panel empty">
        <p>Results will appear here after generation.</p>
      </div>
    )
  }

  const display = current || history[history.length - 1]

  return (
    <div className="panel result-panel">
      <h3>Result</h3>

      {display?.result_image_url && (
        <img src={display.result_image_url} alt="Inpainting result" className="result-img" />
      )}

      {display?.quality_score != null ? (
        <div className="scores">
          <div className="score-row">
            <span>Image Quality</span>
            <span>{display.quality_score.toFixed(1)} / 10</span>
          </div>
          <div className="score-row">
            <span>Aesthetic</span>
            <span>{display.aesthetic_score.toFixed(1)} / 10</span>
          </div>
          {display.evaluation_feedback && (
            <p className="feedback">{display.evaluation_feedback}</p>
          )}
        </div>
      ) : (
        display && <p className="feedback">Evaluation unavailable.</p>
      )}

      {history.length > 0 && (
        <div className="history-strip">
          <h4>Iterations</h4>
          <div className="thumbnails">
            {history.map((it, i) => (
              <div
                key={it.iteration_id}
                className={`thumb ${display?.iteration_id === it.iteration_id ? 'active' : ''}`}
                onClick={() => onSelectIteration(it)}
              >
                {it.result_image_url
                  ? <img src={it.result_image_url} alt={`v${i + 1}`} />
                  : <span>v{i + 1}</span>}
                <span>v{i + 1}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/components/ResultPanel.jsx
git commit -m "feat: ResultPanel component with scores, feedback, and history thumbnails"
```

---

## Task 15: SessionSidebar + App Layout

**Files:**
- Create: `frontend/src/components/SessionSidebar.jsx`
- Modify: `frontend/src/App.jsx`
- Create: `frontend/src/App.css`

- [ ] **Step 1: Write SessionSidebar.jsx**

Create `frontend/src/components/SessionSidebar.jsx`:

```jsx
import { useEffect, useState } from 'react'
import { listSessions } from '../api'

export default function SessionSidebar({ currentSessionId, onSelectSession }) {
  const [sessions, setSessions] = useState([])
  const [open, setOpen] = useState(false)

  useEffect(() => {
    if (open) listSessions().then(setSessions).catch(() => {})
  }, [open])

  return (
    <div className="session-sidebar">
      <button onClick={() => setOpen(o => !o)}>
        {open ? '✕ Close' : 'Session History'}
      </button>
      {open && (
        <ul className="session-list">
          {sessions.length === 0 && <li>No sessions yet.</li>}
          {sessions.map(s => (
            <li
              key={s.session_id}
              className={s.session_id === currentSessionId ? 'active' : ''}
              onClick={() => { onSelectSession(s.session_id); setOpen(false) }}
            >
              {new Date(s.created_at).toLocaleString()}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
```

- [ ] **Step 2: Write App.jsx**

Replace `frontend/src/App.jsx`:

```jsx
import { useState, useCallback } from 'react'
import { createSession, analyzeImage, refinePrompt, generateInpainting, getHistory } from './api'
import CanvasMask from './components/CanvasMask'
import PromptPanel from './components/PromptPanel'
import ResultPanel from './components/ResultPanel'
import SessionSidebar from './components/SessionSidebar'
import './App.css'

export default function App() {
  const [sessionId, setSessionId] = useState(null)
  const [imageUrl, setImageUrl] = useState(null)
  const [brushSize, setBrushSize] = useState(30)
  const [getMaskBlob, setGetMaskBlob] = useState(null)

  const [userPrompt, setUserPrompt] = useState('')
  const [refinedPrompt, setRefinedPrompt] = useState('')
  const [suggestions, setSuggestions] = useState([])
  const [referenceFile, setReferenceFile] = useState(null)

  const [current, setCurrent] = useState(null)
  const [history, setHistory] = useState([])

  const [isRefining, setIsRefining] = useState(false)
  const [isGenerating, setIsGenerating] = useState(false)
  const [error, setError] = useState(null)

  // Called when a new image file is selected
  const handleImageUpload = async (e) => {
    const file = e.target.files[0]
    if (!file) return
    setError(null)
    try {
      let sid = sessionId
      if (!sid) {
        const s = await createSession()
        sid = s.session_id
        setSessionId(sid)
      }
      const result = await analyzeImage(sid, file)
      setImageUrl(result.image_url)
    } catch (err) {
      setError(err.message)
    }
  }

  const handleRefine = async () => {
    if (!sessionId || !userPrompt) return
    setIsRefining(true)
    setError(null)
    try {
      const result = await refinePrompt(sessionId, userPrompt)
      setRefinedPrompt(result.refined_prompt)
      setSuggestions(result.suggestions || [])
    } catch (err) {
      setError('Refinement failed — your prompt will be used as-is.')
    } finally {
      setIsRefining(false)
    }
  }

  const handleGenerate = async () => {
    if (!sessionId || !userPrompt) return
    setIsGenerating(true)
    setError(null)
    try {
      const maskBlob = await getMaskBlob()
      const result = await generateInpainting(sessionId, {
        maskBlob,
        prompt: userPrompt,
        refinedPrompt: refinedPrompt || null,
        referenceFile,
      })
      setCurrent(result)
      const hist = await getHistory(sessionId)
      setHistory(hist)
    } catch (err) {
      setError(err.message)
    } finally {
      setIsGenerating(false)
    }
  }

  const handleLoadSession = async (sid) => {
    setSessionId(sid)
    const hist = await getHistory(sid)
    setHistory(hist)
    if (hist.length > 0) {
      setCurrent(hist[hist.length - 1])
    }
  }

  return (
    <div className="app">
      <header className="app-header">
        <h1>AI Image Inpainting System</h1>
        <SessionSidebar currentSessionId={sessionId} onSelectSession={handleLoadSession} />
      </header>

      {error && <div className="error-banner">{error}</div>}

      <div className="columns">
        {/* LEFT: Input */}
        <div className="panel input-panel">
          <h3>Image & Mask</h3>
          <input type="file" accept="image/*" onChange={handleImageUpload} />
          {imageUrl && (
            <>
              <CanvasMask
                imageUrl={imageUrl}
                brushSize={brushSize}
                onMaskReady={setGetMaskBlob}
              />
              <div className="brush-control">
                <label>Brush size: {brushSize}px</label>
                <input
                  type="range" min={5} max={80} value={brushSize}
                  onChange={(e) => setBrushSize(Number(e.target.value))}
                />
              </div>
            </>
          )}
        </div>

        {/* MIDDLE: Prompt */}
        <PromptPanel
          userPrompt={userPrompt}
          onUserPromptChange={setUserPrompt}
          refinedPrompt={refinedPrompt}
          suggestions={suggestions}
          onRefine={handleRefine}
          onGenerate={handleGenerate}
          isRefining={isRefining}
          isGenerating={isGenerating}
          referenceFile={referenceFile}
          onReferenceFileChange={setReferenceFile}
        />

        {/* RIGHT: Result */}
        <ResultPanel
          current={current}
          history={history}
          onSelectIteration={setCurrent}
        />
      </div>
    </div>
  )
}
```

- [ ] **Step 3: Write App.css**

Create `frontend/src/App.css`:

```css
* { box-sizing: border-box; margin: 0; padding: 0; }

body { font-family: system-ui, sans-serif; background: #f5f5f5; color: #222; }

.app { display: flex; flex-direction: column; height: 100vh; }

.app-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 12px 24px; background: #1a1a2e; color: white;
}
.app-header h1 { font-size: 1.2rem; }

.error-banner {
  background: #fee; color: #c00; padding: 8px 24px;
  border-bottom: 1px solid #f99; font-size: 0.9rem;
}

.columns {
  display: flex; flex: 1; gap: 0; overflow: hidden;
}

.panel {
  flex: 1; padding: 16px; overflow-y: auto;
  border-right: 1px solid #ddd; display: flex; flex-direction: column; gap: 10px;
}
.panel:last-child { border-right: none; }
.panel h3 { font-size: 1rem; font-weight: 600; margin-bottom: 4px; }

textarea {
  width: 100%; padding: 8px; border: 1px solid #ccc; border-radius: 4px;
  font-size: 0.9rem; resize: vertical;
}

button {
  padding: 7px 14px; border: none; border-radius: 4px; cursor: pointer;
  background: #4a90e2; color: white; font-size: 0.9rem;
}
button:disabled { background: #aaa; cursor: not-allowed; }
.generate-btn { background: #27ae60; margin-top: 8px; width: 100%; padding: 10px; }

.button-row { display: flex; gap: 8px; }

.refined-section { background: #f0f4ff; border-radius: 6px; padding: 10px; }
.refined-prompt { font-size: 0.85rem; color: #333; line-height: 1.5; }
.suggestions { padding-left: 18px; font-size: 0.82rem; color: #555; margin-top: 6px; }

.brush-control { display: flex; flex-direction: column; gap: 4px; font-size: 0.85rem; }

.result-img { width: 100%; border-radius: 6px; }

.scores { background: #f9f9f9; border-radius: 6px; padding: 10px; display: flex; flex-direction: column; gap: 6px; }
.score-row { display: flex; justify-content: space-between; font-size: 0.9rem; }
.feedback { font-size: 0.85rem; color: #555; margin-top: 4px; }

.history-strip { margin-top: 12px; }
.history-strip h4 { font-size: 0.85rem; margin-bottom: 6px; }
.thumbnails { display: flex; gap: 8px; flex-wrap: wrap; }
.thumb {
  width: 64px; cursor: pointer; text-align: center; border-radius: 4px;
  overflow: hidden; border: 2px solid transparent;
}
.thumb.active { border-color: #4a90e2; }
.thumb img { width: 64px; height: 64px; object-fit: cover; }
.thumb span { display: block; font-size: 0.75rem; color: #666; }

.session-sidebar { position: relative; }
.session-list {
  position: absolute; right: 0; top: 100%; background: white;
  border: 1px solid #ddd; border-radius: 6px; min-width: 220px;
  list-style: none; z-index: 100; box-shadow: 0 4px 12px rgba(0,0,0,0.1);
}
.session-list li { padding: 10px 14px; cursor: pointer; font-size: 0.85rem; }
.session-list li:hover { background: #f0f4ff; }
.session-list li.active { background: #e6eeff; font-weight: 600; }

.result-panel.empty { justify-content: center; align-items: center; color: #aaa; }

label { font-size: 0.85rem; font-weight: 500; color: #444; }
```

- [ ] **Step 4: Verify frontend compiles**

```bash
cd "d:/POLYU/Year2/FYP/FYP_Project/frontend"
npm run build
```

Expected: Build succeeds with no errors.

- [ ] **Step 5: Commit**

```bash
cd "d:/POLYU/Year2/FYP/FYP_Project"
git add frontend/src/
git commit -m "feat: complete frontend — App, SessionSidebar, layout, and styles"
```

---

## Task 16: End-to-End Verification

- [ ] **Step 1: Start the backend**

```bash
cd "d:/POLYU/Year2/FYP/FYP_Project/backend"
uvicorn main:app --reload
```

Expected: `Application startup complete` at `http://localhost:8000`.

- [ ] **Step 2: Open Swagger UI and confirm all routes**

Open `http://localhost:8000/docs` in browser.

Expected: 7 routes listed — POST /api/sessions, POST /api/sessions/{session_id}/analyze, POST refine, POST generate, POST evaluate, GET history, GET sessions.

- [ ] **Step 3: Start the frontend**

```bash
cd "d:/POLYU/Year2/FYP/FYP_Project/frontend"
npm run dev
```

Open `http://localhost:5173`.

Expected: Three-column layout renders — left panel has file input, middle has prompt input, right shows "Results will appear here".

- [ ] **Step 4: Upload a test image**

Click the file input and select any PNG/JPEG.

Expected: Image appears on the canvas. (The analyze call fires automatically — check the browser DevTools Network tab for a 200 response on `/api/sessions/{id}/analyze`.)

- [ ] **Step 5: Paint a mask**

Brush-stroke over part of the image.

Expected: Semi-transparent white overlay visible over painted area.

- [ ] **Step 6: Refine a prompt**

Type "add a cat" in the prompt box. Click "Refine Prompt".

Expected: Refined prompt text appears below the input within a few seconds. Suggestions list visible below.

- [ ] **Step 7: Generate**

Click "Generate ▶".

Expected: After 10–30 seconds, result image appears in the right panel with quality score, aesthetic score, and feedback text.

- [ ] **Step 8: Iterate**

Change the prompt to "add a dog". Click "Generate ▶" again.

Expected: New result appears. Two thumbnails (v1, v2) appear in the iteration history strip. Click v1 to view the first result again.

- [ ] **Step 9: Verify persistence**

Refresh the page. Click "Session History". Click the session from this test.

Expected: Previous session reloads — both iterations visible in history with their scores.

- [ ] **Step 10: Verify uploaded files on disk**

```bash
ls backend/uploads/
```

Expected: A folder named with the session UUID, containing `original.png` and subdirectories for each iteration with `mask.png` and `result_*.png`.

- [ ] **Step 11: Final commit**

```bash
cd "d:/POLYU/Year2/FYP/FYP_Project"
git add .
git commit -m "chore: end-to-end verification complete"
```

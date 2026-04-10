# AI Image Inpainting System

LLM-assisted inpainting powered by GPT-4o (prompt refinement) and multiple generation models — Nano-Banana 2, Nano-Banana Pro, nano-banana, and Grok Imagine — via the Poe API.

---

## Prerequisites

- Python 3.11+
- Node.js 18+
- A [Poe API key](https://poe.com/api_key)

---

## 1. Environment setup

Create a `.env` file in the **project root** (next to `backend/` and `frontend/`):

```
POE_API_KEY=your_poe_api_key_here
```

---

## 2. Backend

Open a terminal, navigate to the `backend/` folder, and run:

```bash
cd backend

# Create virtual environment (first time only)
python -m venv .venv

# Activate it (Windows)
.venv\Scripts\activate

# Install dependencies (first time only)
pip install -r requirements.txt

# Start the server
uvicorn main:app --reload
```

The API will be available at **http://localhost:8000**

> The SQLite database (`inpainting.db`) and uploaded images (`uploads/`) are created automatically on first run.

---

## 3. Frontend

Open a **second** terminal, navigate to the `frontend/` folder, and run:

```bash
cd frontend

# Install dependencies (first time only)
npm install

# Start the dev server
npm run dev
```

The app will be available at **http://localhost:5173**

---

## Running (after setup)

Every time you want to run the project, you need **two terminals**:

| Terminal | Command |
|---|---|
| Backend | `cd backend` → `.venv\Scripts\activate` → `uvicorn main:app --reload` |
| Frontend | `cd frontend` → `npm run dev` |

Then open **http://localhost:5173** in your browser.

---

## Running tests

```bash
cd backend
.venv\Scripts\activate
pytest tests/
```

# ADO Action Item CoPilot

A local-first meeting assistant that turns meeting transcripts into structured summaries, decisions, and action items.

## What it includes

- FastAPI backend for transcript analysis
- Angular frontend for transcript input and result display
- Optional OpenAI or Ollama integration
- Heuristic fallback for local-first use

## Run locally

### Backend

```bash
cd backend
.venv\Scripts\activate
uvicorn main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
ng serve
```

Then open http://localhost:4200/ in your browser.

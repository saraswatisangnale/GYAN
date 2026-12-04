# GYAN: an interactive chatbot

A conversational AI workspace with a FastAPI backend and a React (Vite) frontend: secure sign-in,
saved conversations and streaming answers. It can answer with Claude (Anthropic), Groq, or an
offline placeholder that needs no API key.

The project lives in [`gyan/`](gyan/). Its [README](gyan/README.md) explains how to run it, test it
and configure an AI provider.

## Quick start (Windows, PowerShell)

Backend:

```powershell
cd gyan/backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env
python -m alembic upgrade head
python -m uvicorn app.main:app --reload --port 8000
```

Frontend, in a second terminal:

```powershell
cd gyan/frontend
npm install
npm run dev
```

Then open http://localhost:5173.
Made by Saraswati Sangnale

## Docs

* [Status](gyan/docs/STATUS.md): what works today and what is planned
* [Architecture](gyan/docs/ARCHITECTURE.md)
* [Decisions](gyan/docs/DECISIONS.md)

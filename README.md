# Mangal AI

A personal AI workspace prototype, built without Ollama or paid AI APIs.

## Current version
- Turkish-first responsive chat interface.
- FastAPI backend.
- Built-in deterministic Mangal Core for safe arithmetic and a few basic commands.
- Browser-local conversation history.
- Render deployment configuration.

## Honest capability status
This repository does **not** contain a trained large language model. The built-in core is a small deterministic command handler, not a ChatGPT-level generative AI. It does not use Ollama, paid AI APIs, or an external model provider. Training a capable model from scratch requires a large curated dataset, substantial compute, evaluation, and ongoing infrastructure; it cannot be produced merely by writing a web app.

## Local development
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```
Open `http://127.0.0.1:8000`.

## Deployment and privacy
The current Render prototype is publicly accessible to anyone who knows its URL. Do not enter passwords, private information, or sensitive data. Chat history is stored in the current browser's local storage, not in a private user account. Add real authentication and access control before treating this as a private personal service. The free Render web service may sleep when idle.

## Not implemented yet
- A trained language model.
- Image generation model.
- Web search and source-grounded research.
- Document ingestion and retrieval.
- Sandboxed code execution.
- Automated tests and monitoring.

These features must not be represented as working until implemented and tested.

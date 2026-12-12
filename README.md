# Mangal AI

A personal, single-owner AI workspace prototype.

## What currently runs
- Turkish-first responsive chat interface.
- FastAPI web backend.
- Built-in deterministic Mangal Core with safe arithmetic and a few basic commands.
- Browser-local conversation history.
- Single-owner HTTP Basic authentication.
- Render deployment configuration.

## Honest capability status
This repository does **not** contain a trained large language model. The built-in core is a small deterministic command handler, not a ChatGPT-level generative AI. It does not use Ollama, paid AI APIs, or an external model provider. Training a capable model from scratch requires a large curated dataset, substantial compute, evaluation, and ongoing infrastructure; it cannot be produced merely by writing a web app.

## Local development
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export MANGAL_ACCESS_PASSWORD='choose-a-long-unique-password'
uvicorn main:app --reload
```
Open `http://127.0.0.1:8000`. The browser asks for username `owner` and the password configured above.

## Render
Set `MANGAL_ACCESS_PASSWORD` as a secret environment variable in the Render service. Use username `owner` at the browser login prompt. Do not commit passwords to GitHub. The free web service may sleep when idle.

## Not implemented yet
- A trained language model.
- Image generation model.
- Web search and source-grounded research.
- Document ingestion and retrieval.
- Sandboxed code execution.
- Automated tests and monitoring.

These features must not be represented as working until implemented and tested.

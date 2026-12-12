# Mangal AI

A personal, modular AI workspace. This repository deliberately separates the web application from the model runtime.

## Current capabilities
- Responsive Turkish-first chat interface.
- FastAPI backend and health checks.
- Ollama-compatible local/open model connector (no paid API key required).
- Browser-local conversation history.
- Honest model and image-backend connection status.
- Render Blueprint for a lightweight web app.

## Important model-runtime note
The web app does not contain or train a large language model. It sends chat requests to an Ollama server configured with `OLLAMA_BASE_URL`. The default `http://localhost:11434` only works when Ollama is running on the same machine/container. A normal Render web service does not include Ollama or a GPU, so the deployed site will show that the model is disconnected until a reachable inference host is configured.

For a local test:
1. Install Ollama on a computer you control.
2. Download a model, for example `ollama pull llama3.2:3b`.
3. Start Ollama.
4. Install dependencies: `pip install -r requirements.txt`.
5. Run: `uvicorn main:app --reload`.
6. Open `http://127.0.0.1:8000`.

For Render, set `OLLAMA_BASE_URL` to an Ollama endpoint that is securely reachable from the service. Do not expose an unauthenticated Ollama port to the public internet.

## Image generation
The UI reserves an image-generation module, but no diffusion model or ComfyUI workflow is bundled. Image generation requires separate model files and compute resources. The app reports this honestly rather than returning fake images.

## Security before public use
This is a single-owner prototype protected by HTTP Basic authentication. Before using it, set a strong, unique MANGAL_ACCESS_PASSWORD environment variable in the hosting dashboard. The username is owner. If the password variable is missing, the app stays locked. Do not put passwords or private tokens in GitHub. Configure secrets through the hosting provider's environment-variable settings.

## Roadmap
- Authentication and per-user sessions.
- Streaming chat and selectable model management.
- Retrieval-augmented document search.
- Sandboxed code execution with strict isolation.
- Web research connector with source citations.
- ComfyUI/Stable Diffusion integration.
- Automated tests, rate limits, logging and error monitoring.

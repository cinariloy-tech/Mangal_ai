# Mangal AI
Mangal AI is an API-free personal AI workspace prototype.

## Implemented in v0.2
- Responsive multi-page workspace for mobile and desktop.
- Local chat session history with export and delete.
- Safe arithmetic calculator (AST allowlist, bounded exponent/result).
- Length, mass, volume, and time unit conversion.
- Text file upload (.txt, .md, .csv, .json) and text statistics.
- JSON validation and pretty printing.
- Honest status reporting for language and image models.

## Important limitation
No trained large language model or image-generation model is included. The current Mangal Core is a deterministic Python tool router, not a general-purpose generative AI. It does not use Ollama or paid AI APIs. A model trained from scratch at useful quality requires a large curated dataset, GPU compute, training, evaluation and deployment infrastructure. The free Render web service does not provide the GPU resources needed for serious language or image model inference.

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```
Open http://127.0.0.1:8000.

## Privacy
Chat history is stored in the current browser localStorage. The deployed prototype is public; do not enter sensitive information. Add authentication and secure storage before using it for private data.

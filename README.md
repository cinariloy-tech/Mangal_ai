# Mangal AI

Mangal AI is an experimental Turkish-first language-model project. It is built as its own small decoder-only Transformer—not as a skin over Gemini, Qwen, or another hosted model.

## Project layout

- `index.html`: GitHub Pages chat interface.
- `mangal/tokenizer.py`: fixed UTF-8 byte tokenizer (256 token IDs).
- `mangal/model.py`: small causal Transformer language model.
- `train.py`: train from a local plain-text corpus.
- `server.py`: FastAPI inference API.

## Important reality check

A newly initialized model does not know Turkish or how to chat. It must be trained on a sufficiently large, legally usable text corpus, then instruction-tuned and evaluated. Random strings or the model's own unverified answers are not reliable training data. The learning/evaluation process must reject low-quality and unsupported examples.

GitHub Pages hosts only the website. It does not run Python, train the model, or host model weights. Run the API on a computer or a separate server. A CPU can run tiny experiments slowly; meaningful training benefits greatly from a suitable GPU.

## 1. Run the API locally

Python 3.10+ is recommended.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn server:app --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000/health`. The chat endpoint is `POST /chat`.

## 2. Prepare data and train

Put text you have permission to use in `data/corpus.txt`. Keep personal information out of the corpus. The trainer reads UTF-8 text and creates a small experimental checkpoint.

```bash
python train.py --input data/corpus.txt --steps 2000
```

This is a learning prototype, not a production-grade model. A few thousand steps on a small corpus will not create a capable assistant. Monitor loss and evaluate with separate held-out examples.

## 3. Connect the website

In the chat page, open **Ayarlar** and enter the URL of your running API, for example `http://localhost:8000`. For a public deployment, use your API's HTTPS URL. Do not put API keys or secrets in the frontend.

## GitHub Pages

In repository Settings → Pages, choose **Deploy from a branch**, select `main` and `/(root)`. The static chat page will then be published by GitHub Pages. The API must be hosted separately.

## Current stage

This is the clean foundation: model architecture, tokenizer, training entry point, API, and Turkish UI. It intentionally does not claim that a trained model already exists.

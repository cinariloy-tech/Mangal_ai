# Mangal AI

Mangal AI is an experimental Turkish-first language-model project. It trains its own small decoder-only Transformer; it is not a wrapper around Gemini or another hosted model.

## Current architecture

- A causal Transformer with 4 layers, 4 attention heads and 256-dimensional embeddings.
- PyTorch scaled-dot-product causal attention, which can use optimized device kernels where supported.
- A deterministic UTF-8 byte tokenizer (256 token IDs). This is simple and reliable for Turkish characters, but much less efficient than a learned subword tokenizer.
- A training pipeline with a held-out validation split, gradient clipping, AdamW, reproducible seeds, resumable checkpoints and best-checkpoint selection.
- Corpus preparation that normalizes paragraphs and removes exact duplicates.
- A separate evaluation command and automated unit tests, including a test that checks future tokens cannot affect earlier predictions.

## 1. Prepare permitted text

Put UTF-8 `.txt` files inside `data/raw/`. Use only material you have permission to use. Do not include private conversations, personal data, secrets, or unverified model-generated answers.

```bash
python prepare_data.py --input-dir data/raw --output data/corpus.txt
```

The preparation script normalizes whitespace, skips short paragraphs and removes exact duplicate paragraphs. It does not determine whether a claim is true or whether you have copyright permission; a human must review the source material.

## 2. Train

Install dependencies and run:

```bash
pip install -r requirements.txt
python train.py --input data/corpus.txt --steps 3000
```

The script keeps the last checkpoint at `checkpoints/mangal-last.pt` and the checkpoint with the best validation loss at `checkpoints/mangal-best.pt`. Continue an interrupted run with:

```bash
python train.py --input data/corpus.txt --steps 1000 --resume
```

The `--steps` value is the number of additional steps when resuming. Training uses the first 90% of the corpus for training and the final 10% for validation. Keep related or near-duplicate documents together when preparing a serious dataset to reduce leakage.

## 3. Evaluate

Create a separate `data/validation.txt` from permitted text that was not included in training, then run:

```bash
python evaluate.py --input data/validation.txt --checkpoint checkpoints/mangal-best.pt
```

Compare validation loss and inspect generated samples before accepting a new model version. A lower loss alone does not prove that answers are factual, safe, or useful.

## 4. Run the API

```bash
uvicorn server:app --host 0.0.0.0 --port 8000
```

Check `http://localhost:8000/health`. GitHub Pages serves only the static interface; it does not train or host the model. The API and checkpoint must run on a separate computer or server.

## 5. Tests

```bash
python -m unittest discover -s tests -v
```

GitHub Actions also runs the unit tests on pushes and pull requests to `main`.

## Important limitations

This is still a small research prototype, not a capable ChatGPT-level assistant. Byte-level tokenization wastes context, the model has only a small number of parameters, and the current training objective is next-token prediction—not instruction tuning. It will need a much larger, carefully licensed Turkish corpus, a subword tokenizer, instruction/response datasets, robust evaluations and suitable compute before it becomes a useful assistant. No trained model weights are included in this repository.

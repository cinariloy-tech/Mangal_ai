"""Measure a saved MangalLM checkpoint on a separate corpus."""
import argparse
from pathlib import Path
import torch

from mangal.model import MangalLM, MangalConfig
from mangal.tokenizer import ByteTokenizer


def main():
    parser = argparse.ArgumentParser(description="Evaluate a Mangal AI checkpoint")
    parser.add_argument("--input", default="data/validation.txt")
    parser.add_argument("--checkpoint", default="checkpoints/mangal-best.pt")
    parser.add_argument("--batches", type=int, default=30)
    parser.add_argument("--batch-size", type=int, default=8)
    args = parser.parse_args()
    corpus, checkpoint = Path(args.input), Path(args.checkpoint)
    if not corpus.is_file() or not checkpoint.is_file():
        raise SystemExit("Validation text or checkpoint is missing.")
    ids = torch.tensor(ByteTokenizer().encode(corpus.read_text(encoding="utf-8").strip()), dtype=torch.long)
    if len(ids) < MangalConfig.context + 2:
        raise SystemExit("Validation corpus is too small.")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    state = torch.load(checkpoint, map_location=device, weights_only=False)
    model = MangalLM().to(device)
    model.load_state_dict(state["model"])
    model.eval()
    losses = []
    with torch.no_grad():
        for _ in range(args.batches):
            starts = torch.randint(0, len(ids) - MangalConfig.context - 1, (args.batch_size,))
            x = torch.stack([ids[i:i + MangalConfig.context] for i in starts]).to(device)
            y = torch.stack([ids[i + 1:i + MangalConfig.context + 1] for i in starts]).to(device)
            _, loss = model(x, y)
            losses.append(loss.item())
    average = sum(losses) / len(losses)
    print(f"Validation loss: {average:.4f}")
    print(f"Perplexity: {torch.exp(torch.tensor(average)).item():.2f}")


if __name__ == "__main__":
    main()

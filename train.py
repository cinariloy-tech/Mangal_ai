"""Reproducible trainer for MangalLM. Uses a real held-out validation split."""
import argparse
import math
import random
from pathlib import Path

import torch

from mangal.model import MangalLM, MangalConfig
from mangal.tokenizer import ByteTokenizer


def evaluate(model, source, device, batch_size, batches=20):
    model.eval()
    losses = []
    with torch.no_grad():
        for _ in range(batches):
            starts = torch.randint(0, len(source) - MangalConfig.context - 1, (batch_size,))
            x = torch.stack([source[i:i + MangalConfig.context] for i in starts]).to(device)
            y = torch.stack([source[i + 1:i + MangalConfig.context + 1] for i in starts]).to(device)
            _, loss = model(x, y)
            losses.append(loss.item())
    model.train()
    return sum(losses) / len(losses)


def main():
    parser = argparse.ArgumentParser(description="Train the Mangal AI language model")
    parser.add_argument("--input", default="data/corpus.txt")
    parser.add_argument("--steps", type=int, default=3000)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--learning-rate", type=float, default=3e-4)
    parser.add_argument("--eval-every", type=int, default=100)
    parser.add_argument("--eval-batches", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", default="checkpoints")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    if args.steps < 1 or args.batch_size < 1 or args.eval_every < 1:
        raise SystemExit("steps, batch-size and eval-every must be positive.")
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(args.seed)

    path = Path(args.input)
    if not path.is_file():
        raise SystemExit(f"Corpus not found: {path}. Run prepare_data.py first.")
    text = path.read_text(encoding="utf-8").strip()
    ids = torch.tensor(ByteTokenizer().encode(text), dtype=torch.long)
    minimum = 2 * (MangalConfig.context + 2)
    if len(ids) < minimum:
        raise SystemExit(f"Corpus too small: {len(ids)} bytes. Need at least {minimum} bytes for separate train/validation data.")
    split = int(len(ids) * 0.9)
    train_ids, val_ids = ids[:split], ids[split:]
    if len(val_ids) < MangalConfig.context + 2:
        raise SystemExit("Validation split is too small; add more corpus text.")

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = MangalLM().to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate, weight_decay=0.1)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    last_path, best_path = out_dir / "mangal-last.pt", out_dir / "mangal-best.pt"
    start_step, best_val = 1, float("inf")
    if args.resume and last_path.exists():
        state = torch.load(last_path, map_location=device, weights_only=False)
        model.load_state_dict(state["model"])
        optimizer.load_state_dict(state["optimizer"])
        start_step = int(state["step"]) + 1
        best_val = float(state.get("best_val", best_val))
        print(f"Resuming from step {start_step}")

    def batch(source):
        starts = torch.randint(0, len(source) - MangalConfig.context - 1, (args.batch_size,))
        x = torch.stack([source[i:i + MangalConfig.context] for i in starts]).to(device)
        y = torch.stack([source[i + 1:i + MangalConfig.context + 1] for i in starts]).to(device)
        return x, y

    for step in range(start_step, start_step + args.steps):
        model.train()
        x, y = batch(train_ids)
        _, loss = model(x, y)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()

        if step == start_step or step % args.eval_every == 0 or step == start_step + args.steps - 1:
            val_loss = evaluate(model, val_ids, device, args.batch_size, args.eval_batches)
            print(f"step={step} train_loss={loss.item():.4f} val_loss={val_loss:.4f}")
            checkpoint = {
                "model": model.state_dict(),
                "optimizer": optimizer.state_dict(),
                "step": step,
                "best_val": min(best_val, val_loss),
                "config": {"context": 256, "width": 256, "heads": 4, "layers": 4, "dropout": 0.1},
                "seed": args.seed,
            }
            torch.save(checkpoint, last_path)
            if val_loss < best_val:
                best_val = val_loss
                checkpoint["best_val"] = best_val
                torch.save(checkpoint, best_path)
                print(f"New best checkpoint: {best_path} (val_loss={best_val:.4f})")
    print(f"Training finished. Best validation loss: {best_val:.4f}")


if __name__ == "__main__":
    main()

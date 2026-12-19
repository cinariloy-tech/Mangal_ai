"""Train MangalLM on a UTF-8 text file. Use only data you are allowed to use."""
import argparse
from pathlib import Path
import torch
from mangal.model import MangalLM, MangalConfig
from mangal.tokenizer import ByteTokenizer

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="data/corpus.txt")
    parser.add_argument("--steps", type=int, default=2000)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--learning-rate", type=float, default=3e-4)
    parser.add_argument("--out", default="checkpoints/mangal-small.pt")
    args = parser.parse_args()
    path = Path(args.input)
    if not path.exists():
        raise SystemExit(f"Corpus not found: {path}. See data/README.md.")
    tokenizer = ByteTokenizer()
    ids = torch.tensor(tokenizer.encode(path.read_text(encoding="utf-8")), dtype=torch.long)
    if len(ids) < MangalConfig.context + 2:
        raise SystemExit("Corpus is too small; add more UTF-8 text before training.")
    split = int(len(ids) * 0.9)
    train_ids, val_ids = ids[:split], ids[split:]
    if len(val_ids) < MangalConfig.context + 2:
        val_ids = train_ids
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = MangalLM().to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate)
    def batch(source):
        starts = torch.randint(0, len(source)-MangalConfig.context-1, (args.batch_size,))
        x = torch.stack([source[i:i+MangalConfig.context] for i in starts]).to(device)
        y = torch.stack([source[i+1:i+MangalConfig.context+1] for i in starts]).to(device)
        return x,y
    model.train()
    for step in range(1, args.steps+1):
        x,y = batch(train_ids)
        _, loss = model(x,y)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        if step == 1 or step % 100 == 0:
            model.eval()
            with torch.no_grad():
                vx,vy = batch(val_ids)
                _, val_loss = model(vx,vy)
            print(f"step {step}/{args.steps} train_loss={loss.item():.4f} val_loss={val_loss.item():.4f}")
            model.train()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"model": model.cpu().state_dict(), "config": {"context":256,"width":256,"heads":4,"layers":4,"dropout":0.1}}, out)
    print(f"Saved checkpoint: {out}")

if __name__ == "__main__":
    main()

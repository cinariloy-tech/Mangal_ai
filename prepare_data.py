"""Combine, normalize and deduplicate permitted UTF-8 text files."""
import argparse
import hashlib
from pathlib import Path
import re


def normalize(paragraph: str) -> str:
    return re.sub(r"\s+", " ", paragraph).strip()


def main():
    parser = argparse.ArgumentParser(description="Prepare a clean Mangal AI text corpus")
    parser.add_argument("--input-dir", default="data/raw")
    parser.add_argument("--output", default="data/corpus.txt")
    parser.add_argument("--min-chars", type=int, default=40)
    args = parser.parse_args()
    source = Path(args.input_dir)
    if not source.exists():
        raise SystemExit(f"Input directory not found: {source}")
    seen, paragraphs = set(), []
    scanned = 0
    for file in sorted(source.rglob("*.txt")):
        scanned += 1
        content = file.read_text(encoding="utf-8-sig")
        for raw in re.split(r"\n\s*\n", content):
            item = normalize(raw)
            if len(item) < args.min_chars:
                continue
            digest = hashlib.sha256(item.casefold().encode("utf-8")).hexdigest()
            if digest in seen:
                continue
            seen.add(digest)
            paragraphs.append(item)
    if not paragraphs:
        raise SystemExit("No usable paragraphs found. Add permitted .txt files under data/raw.")
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n\n".join(paragraphs) + "\n", encoding="utf-8")
    print(f"Files scanned: {scanned}")
    print(f"Unique paragraphs: {len(paragraphs)}")
    print(f"Output: {output} ({output.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()

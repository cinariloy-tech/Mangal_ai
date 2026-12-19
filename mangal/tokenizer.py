"""A deliberately simple, deterministic UTF-8 byte tokenizer."""
class ByteTokenizer:
    vocab_size = 256
    def encode(self, text: str) -> list[int]:
        return list(text.encode("utf-8"))
    def decode(self, ids: list[int]) -> str:
        return bytes(max(0, min(255, int(i))) for i in ids).decode("utf-8", errors="replace")

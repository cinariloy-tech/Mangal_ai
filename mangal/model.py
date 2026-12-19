"""Small decoder-only Transformer used for educational experiments."""
import torch
from torch import nn
from torch.nn import functional as F


class CausalSelfAttention(nn.Module):
    def __init__(self, width: int, heads: int, context: int, dropout: float):
        super().__init__()
        if width % heads:
            raise ValueError("width must be divisible by heads")
        self.heads = heads
        self.key = nn.Linear(width, width, bias=False)
        self.query = nn.Linear(width, width, bias=False)
        self.value = nn.Linear(width, width, bias=False)
        self.proj = nn.Linear(width, width)
        self.dropout = dropout

    def forward(self, x):
        b, t, c = x.shape
        h = self.heads
        head_width = c // h
        k = self.key(x).view(b, t, h, head_width).transpose(1, 2)
        q = self.query(x).view(b, t, h, head_width).transpose(1, 2)
        v = self.value(x).view(b, t, h, head_width).transpose(1, 2)

        # PyTorch selects an efficient attention kernel when the device supports it.
        out = F.scaled_dot_product_attention(
            q, k, v,
            attn_mask=None,
            dropout_p=self.dropout if self.training else 0.0,
            is_causal=True,
        )
        out = out.transpose(1, 2).contiguous().view(b, t, c)
        return self.proj(out)


class Block(nn.Module):
    def __init__(self, width, heads, context, dropout):
        super().__init__()
        self.ln1 = nn.LayerNorm(width)
        self.attn = CausalSelfAttention(width, heads, context, dropout)
        self.ln2 = nn.LayerNorm(width)
        self.ff = nn.Sequential(
            nn.Linear(width, 4 * width), nn.GELU(),
            nn.Linear(4 * width, width), nn.Dropout(dropout),
        )

    def forward(self, x):
        x = x + self.attn(self.ln1(x))
        return x + self.ff(self.ln2(x))


class MangalConfig:
    vocab_size = 256
    context = 256
    width = 256
    heads = 4
    layers = 4
    dropout = 0.1


class MangalLM(nn.Module):
    def __init__(self, config=MangalConfig):
        super().__init__()
        self.config = config
        self.token = nn.Embedding(config.vocab_size, config.width)
        self.position = nn.Embedding(config.context, config.width)
        self.blocks = nn.Sequential(*[
            Block(config.width, config.heads, config.context, config.dropout)
            for _ in range(config.layers)
        ])
        self.norm = nn.LayerNorm(config.width)
        self.lm_head = nn.Linear(config.width, config.vocab_size, bias=False)
        self.lm_head.weight = self.token.weight
        self.apply(self._init)

    @staticmethod
    def _init(module):
        if isinstance(module, nn.Linear):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)
            if module.bias is not None:
                nn.init.zeros_(module.bias)
        elif isinstance(module, nn.Embedding):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)

    def forward(self, idx, targets=None):
        _, t = idx.shape
        if t > self.config.context:
            raise ValueError("sequence exceeds context length")
        pos = torch.arange(t, device=idx.device)
        x = self.token(idx) + self.position(pos)[None, :, :]
        logits = self.lm_head(self.norm(self.blocks(x)))
        loss = F.cross_entropy(
            logits.reshape(-1, logits.size(-1)), targets.reshape(-1)
        ) if targets is not None else None
        return logits, loss

    @torch.no_grad()
    def generate(self, idx, max_new_tokens=120, temperature=0.8, top_k=40):
        was_training = self.training
        self.eval()
        for _ in range(max_new_tokens):
            cropped = idx[:, -self.config.context:]
            logits, _ = self(cropped)
            logits = logits[:, -1, :] / max(temperature, 0.05)
            if top_k:
                values, _ = torch.topk(logits, min(top_k, logits.size(-1)))
                logits[logits < values[:, [-1]]] = float("-inf")
            probs = F.softmax(logits, dim=-1)
            next_id = torch.multinomial(probs, num_samples=1)
            idx = torch.cat((idx, next_id), dim=1)
        if was_training:
            self.train()
        return idx

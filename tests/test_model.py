import unittest
import torch

from mangal.model import MangalLM, MangalConfig
from mangal.tokenizer import ByteTokenizer


class ModelTests(unittest.TestCase):
    def test_turkish_tokenizer_round_trip(self):
        sample = "Merhaba, dünya! Şğİıöçü"
        tokenizer = ByteTokenizer()
        self.assertEqual(tokenizer.decode(tokenizer.encode(sample)), sample)

    def test_model_logits_and_loss(self):
        model = MangalLM()
        x = torch.randint(0, 256, (2, 32))
        y = torch.randint(0, 256, (2, 32))
        logits, loss = model(x, y)
        self.assertEqual(tuple(logits.shape), (2, 32, MangalConfig.vocab_size))
        self.assertTrue(torch.isfinite(loss).item())

    def test_attention_is_causal(self):
        torch.manual_seed(7)
        model = MangalLM().eval()
        first = torch.randint(0, 256, (1, 16))
        changed_future = first.clone()
        changed_future[:, 8:] = torch.randint(0, 256, (1, 8))
        with torch.no_grad():
            a, _ = model(first)
            b, _ = model(changed_future)
        self.assertTrue(torch.allclose(a[:, :8], b[:, :8], atol=1e-6, rtol=1e-5))

    def test_generation_length_and_mode_restore(self):
        model = MangalLM().train()
        result = model.generate(torch.zeros((1, 4), dtype=torch.long), max_new_tokens=3)
        self.assertEqual(result.shape[1], 7)
        self.assertTrue(model.training)


if __name__ == "__main__":
    unittest.main()

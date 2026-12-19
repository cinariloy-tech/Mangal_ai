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

    def test_generation_length(self):
        model = MangalLM()
        result = model.generate(torch.zeros((1, 4), dtype=torch.long), max_new_tokens=3)
        self.assertEqual(result.shape[1], 7)


if __name__ == "__main__":
    unittest.main()

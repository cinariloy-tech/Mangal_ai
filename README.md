# Mangal AI

Mangal AI, Qwen3 tabanlı ve Türkçe destekli bir sohbet uygulamasıdır. Arayüz ve FastAPI sunucusu bu depoda bulunur; model ağırlıkları Git deposuna eklenmez.

## Kullanılan model

Varsayılan model: **Qwen/Qwen3-4B-Instruct-2507**.

- Qwen3 çok dilli bir model ailesidir ve Türkçeyi destekler.
- Model 4 milyar parametrelidir.
- Model ağırlıkları Apache 2.0 lisansıyla yayımlanmıştır.
- Model kartı: https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507
- Kaynak depo: https://github.com/QwenLM/Qwen3

Mangal AI, Qwen ekibi tarafından geliştirilmiş değildir. Qwen3'ü kullanan bağımsız bir projedir.

## Çalıştırma

Python 3.11 veya üzeri gerekir.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Hugging Face Inference Providers ile çalıştırmak için `.env.example` dosyasındaki değişkenleri kendi `.env` dosyana kopyala ve Hugging Face erişim token'ını `HF_TOKEN` alanına ekle. Token'ı GitHub'a yükleme veya sohbetlerde paylaşma.

Ardından:

```bash
uvicorn main:app --reload
```

Tarayıcıda http://127.0.0.1:8000 adresini aç.

## Ortam değişkenleri

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `HF_TOKEN` | boş | Hugging Face Inference Providers erişim token'ı |
| `AI_BASE_URL` | `https://router.huggingface.co/v1` | OpenAI uyumlu model sunucusu |
| `AI_MODEL` | `Qwen/Qwen3-4B-Instruct-2507` | Kullanılacak model kimliği |
| `AI_PROVIDER` | `Hugging Face Inference` | Arayüzde gösterilen sağlayıcı adı |

Yerel Ollama gibi OpenAI uyumlu bir sunucu kullanmak istersen:

- `AI_BASE_URL=http://localhost:11434/v1`
- `AI_MODEL=qwen3:4b`
- `AI_API_KEY=ollama` (yerel sunucun anahtar istemiyorsa boş bırakılabilir)

## Render kurulumu

Render Dashboard'da servisin Environment bölümüne şu değişkenleri ekle:

- `HF_TOKEN`: Hugging Face token'ı (secret)
- `AI_BASE_URL`: `https://router.huggingface.co/v1`
- `AI_MODEL`: `Qwen/Qwen3-4B-Instruct-2507`
- `AI_PROVIDER`: `Hugging Face Inference`

`HF_TOKEN` değerini kaynak koda, README'ye veya herkese açık bir dosyaya yazma.

**Önemli:** Render'ın ücretsiz web servisi Qwen3-4B ağırlıklarını kendi içinde çalıştırmaz. Bu kurulumda model, Hugging Face Inference Providers üzerinden sunulur. Sağlayıcının kullanım kotası ve ücretleri hesabına göre değişebilir; dağıtımdan önce Hugging Face fiyatlandırmasını kontrol et. Kendi GPU sunucunu kurarsan `AI_BASE_URL` değerini o sunucunun OpenAI uyumlu adresine çevirebilirsin.

## Özellikler

- Mobil ve masaüstüne uyumlu sohbet arayüzü
- Yerel tarayıcıda sohbet geçmişi
- Yeni sohbet ve sohbet silme
- Koyu/açık görünüm
- Qwen3 model bağlantı durumu
- Türkçe sistem yönergesi
- API anahtarının yalnızca sunucuda tutulması

## Test

```bash
python -m compileall -q .
python -m unittest discover -s tests -v
```

## Gizlilik notu

Sohbet geçmişi mevcut tarayıcıda `localStorage` içinde tutulur. Mesajlar yanıt üretmek için ayarladığın model sağlayıcısına gönderilir. Kimlik doğrulama ve kalıcı sunucu tarafı sohbet depolaması eklenmeden herkese açık bağlantıya hassas bilgi yazma.

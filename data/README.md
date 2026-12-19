# Mangal AI eğitim verisi

## Ham metinleri ekleme

1. Proje içinde `data/raw/` klasörünü oluştur.
2. Kullanma ve eğitim iznin olan UTF-8 `.txt` dosyalarını bu klasöre koy.
3. Kaynakları, lisans/izin durumunu ve dil kalitesini kendin kontrol et.
4. Hazırlama komutunu çalıştır:

```bash
python prepare_data.py --input-dir data/raw --output data/corpus.txt
```

Komut paragrafları normalize eder, çok kısa olanları atlar ve birebir tekrarları temizler. Metnin doğru, güvenilir veya telif açısından serbest olduğunu otomatik olarak doğrulamaz.

## Veri güvenliği ve kalite

- Özel mesaj, kişisel bilgi, şifre veya başkalarına ait gizli veri ekleme.
- Yalnızca eğitim için kullanma hakkına sahip olduğun kaynakları kullan.
- Modelin kendi ürettiği cevapları doğrulamadan eğitim verisine geri ekleme.
- Eğitimde kullanılan metinlerden ayrı bir `data/validation.txt` dosyası hazırla.
- Hatalı, tekrarlı, bozuk veya kaynağı belirsiz metinleri ayıkla.

Veri ve model checkpoint dosyaları Git'e eklenmez.

# Mangal AI — Halay Meydanı

YouTube canlı sohbetiyle etkileşen 3D halay sahnesi ve yayın kontrol paneli.

## Bu dalda yapılanlar
- Web önizlemesi 9:16 dikey Shorts kadrajına uyarlandı.
- FFmpeg test çıkışı 1080×1920 / 30 FPS dikey formata alındı.
- YouTube sohbetinden `!katıl` komutu mevcut.

## Önemli: Yayın henüz tam oyun yayını değildir
Bu sürümde FFmpeg, YouTube'a **test deseni ve sessiz ses** gönderir. Tarayıcıdaki Three.js sahnesi ve tarayıcıda üretilen halay ritmi henüz FFmpeg'e aktarılmıyor. Dolayısıyla bu değişiklik dikey test yayınını düzeltir; gerçek 3D oyun + müzik yayını için ayrıca tarayıcı görüntüsünü/sesini sunucuya güvenli biçimde aktaran bir yakalama katmanı gerekir. YouTube'da canlı yayına geçmeden önce test yayınını kontrol edin.

## YouTube yayını için gerekenler

1. YouTube kanalında canlı yayın özelliği açık ve etkin olmalı. İlk kez açılıyorsa YouTube'un etkinleştirme süresi olabilir.
2. YouTube Studio → Oluştur → Canlı yayın başlat bölümünden bir yayın oluşturun.
3. Yayın ayarlarında dikey 9:16 yayın / 1080×1920 çözünürlüğü destekleyen bir yayın akışı seçin.
4. Yayın anahtarını YouTube Studio'dan alın. Anahtar gizlidir; kimseyle paylaşmayın ve GitHub'a koymayın. Uygulamanın kontrol panelindeki anahtar alanına yalnızca kendi güvenli dağıtımınızda girin.
5. YouTube sohbet entegrasyonu için Google Cloud projesinde YouTube Data API v3'ü etkinleştirin, OAuth 2.0 istemcisi oluşturun ve YouTube hesabınızla yetkilendirerek refresh token üretin.
6. Render → ilgili Web Service → Environment bölümüne şu gizli değişkenleri ekleyin:
   - `YOUTUBE_CLIENT_ID`
   - `YOUTUBE_CLIENT_SECRET`
   - `YOUTUBE_REFRESH_TOKEN`
7. Kaydedip servisi yeniden dağıtın. Panelde YouTube canlı yayın bağlantısını girip **Sohbete bağlan** düğmesine basın.

OAuth istemcisinin yönlendirme/izin ayarları Google Cloud'da doğru yapılandırılmalıdır. Refresh token, client secret ve yayın anahtarını kaynak koduna, ekran görüntülerine veya herkese açık depoya eklemeyin.

## Sunucu gereksinimleri
- Python 3.11+
- FFmpeg kurulu olmalı ve `ffmpeg` komutu PATH üzerinden erişilebilir olmalı.
- Uzun süreli yayın için uyumlu, sürekli çalışan bir sunucu gerekir. Ücretsiz uykuya geçen servisler kesintisiz yayın için uygun değildir.
- Sunucunun YouTube RTMP çıkışına izin vermesi gerekir.

## Yerel çalıştırma

```bash
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```

Ardından `http://localhost:8000` adresini açın. Yerel makinede FFmpeg kurulu olmalıdır.

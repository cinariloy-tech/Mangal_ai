# Samanlıkta İnek Avı

YouTube canlı sohbetiyle etkileşen, sunucu tarafında kendi kendine çalışan izleyici oyunu. Telefon tarayıcısından izlenebilir; yayın görüntüsüne bindirmek için OBS veya mobil yayın uygulamasının tarayıcı/overlay desteği gerekir.

## Özellikler
- Oyun turu ve samanlık otomatik çalışır.
- `!katıl` yazan izleyiciler en fazla 15 kişilik sıraya alınır.
- Normal oyuncu 60 saniye, YouTube sohbetinde kanal üyesi rozeti görünen oyuncu 300 saniye yardım eder.
- Sohbetteki yorumlar destek sayacını doldurur; her 10 yorum aktif oyuncuya 10 saniye ekler (oyuncu yoksa sonraki oyuncuya).
- Video beğeni sayısı 30 saniyede bir kontrol edilir; artış kadar saman çuvalı eklenir (kontrol başına en fazla 100).
- İnek bulunduğunda yeni tur otomatik başlar.
- Mobil uyumlu oyun ekranı ve canlı durum bağlantısı.

## YouTube bağlantısı
YouTube Data API v3 için OAuth 2.0 gerekir. Google Cloud projesinde YouTube Data API v3 etkinleştirilmeli; OAuth istemcisi oluşturulmalı ve canlı sohbeti okuma + yayın istatistiklerini okuma izinleri verilmelidir. OAuth refresh token'ı güvenli şekilde üretip Render Environment alanına şu değişkenlerle ekleyin:
- `YOUTUBE_CLIENT_ID`
- `YOUTUBE_CLIENT_SECRET`
- `YOUTUBE_REFRESH_TOKEN`

İsteğe bağlı:
- `YOUTUBE_LIVE_CHAT_ID`: aktif sohbet kimliğini otomatik bulamazsa
- `YOUTUBE_VIDEO_ID`: beğeni sayısını izlenecek canlı yayın video kimliği

Gerçek YouTube API erişimi ayarlanana kadar oyun arayüzü açılır fakat sohbet ve beğeni otomasyonu bağlanmaz.

## YouTube API sınırları
- YouTube Data API, herkese açık canlı sohbet akışından kullanıcının normal kanal aboneliğini güvenilir biçimde bildirmez. API'nin sohbet verisinde görülen kanal üyeliği rozeti (`isChatSponsor`) 5 dakikalık ayrıcalık için kullanılabilir; bu, ücretsiz abone olma ile aynı şey değildir.
- Beğeni sayısı olay akışı olarak gelmez; video istatistiğindeki sayı aralıklarla okunur. Bu yüzden eklenen çuval sayısı gecikmeli olabilir.
- API kota limitleri geçerlidir. Yorum ve beğeni sorgulama sıklığı buna göre ayarlanmalıdır.

## Yerel çalıştırma
Python 3.11+
```bash
pip install -r requirements.txt
uvicorn main:app --reload
```
Sonra `http://localhost:8000` adresini açın.

## Render
Mevcut Render Web Service Python runtime ile `pip install -r requirements.txt` ve `uvicorn main:app --host 0.0.0.0 --port $PORT` komutlarını kullanabilir. Render ücretsiz web servisleri hareketsizlikte uykuya geçebilir; 7/24 kesintisiz yayın için sürekli çalışan uygun bir plan gerekir.

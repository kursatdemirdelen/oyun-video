# oyun-video

Oyun kayıtlarından YouTube derlemesi, Shorts ve DaVinci Resolve paketi üreten yerel araçlar. Kanala ve oyuna özel
her şey kanal klasöründeki `kanal.json`'dan okunur; bu repo kişisel veri içermez.

## Çalışma kuralları

- **Kanal kurulmamışsa** (`KanalHatasi: Kanal kurulmamış`) ya da kullanıcı yeni oyun eklemek istiyorsa:
  `kanal-kur` skill'i.
- **Yeni video / yeni seans:** `yeni-video` skill'indeki akışı izle; keşif yapma, adımları sırayla çalıştır.
- **Test yalnız `tools/` değişince** ve yalnız ilgili test dosyasıyla (`pytest tests/test_<modül>.py`). Tam takım
  birkaç dakika sürer; yalnız commit öncesi ve birden çok modül değiştiyse çalıştır.
- **Tasarım, kapak, logo, kurgu denemeleri:** test, plan dosyası, kontrol noktası yok. Denemeler kanal klasörünün
  `malzeme/kanal/` alt klasörüne ya da seansın klasörüne; seçim için **tek temas sayfası** üret, ona bir kez bak, seçimi
  kullanıcı yapar.
- **Rutin seans işinde** (hazırla, altyazı uygula, yeniden üret) soru sorma; sonucu bildir. Kurguya hangi anların
  gireceği, başlık ve müzik kullanıcının kararıdır.
- **Token:** görselleri gereksiz okuma (her görsel ~1.5k token); uzun komut çıktısını dosyaya yaz, kuyruğunu oku.
  Videoyu Claude izlemez: kullanıcı `2 - Seçim/adaylar.md` ve önizleme videolarından seçer.
- **Uzun işler** (transkript, render) arka planda çalışır; bitişte haber gelir, araya yoklama yok.
- **İndirme:** model ya da başka bir dosya indirmeden önce adını ve boyutunu söyleyip kullanıcıdan onay al.
- **YouTube'a yükleme ve kanal ayarları** kullanıcının işidir.

## Yapı

- `tools/kanal.py`: kanal klasörü (`yerel.json` ya da `OYUN_VIDEO_KANAL`) ve `kanal.json` okuma, doğrulama;
  `kanal()`, `oyun(ad)`, `seans_oyunu(seans)`. Modüller ayarı çağrı anında buradan okur.
- `tools/akis.py`: tek komutluk akış. `hazirla` (seans → transkript → analiz → tespit → adaylar) ve `uret`
  (derleme + Shorts + yayın paketi; istenirse Resolve). Adım süreleri seansın `.arac/sureler.json`'una yazılır.
- Kurgu hattı: `tools/kurgu.py` (`uret`: uzun video ve Shorts'u birleştirir) → `tools/parca.py` (tek parçanın klibi,
  araya giren mim ve donma) → `tools/klip.py` (ffmpeg çağrısı, ölçüler, kodlama, `tam_kare`/`tam_ses`).
  Yanında: `tools/plan.py` (`kurgu.json` denetimi, `derleme_parcalari`: zamanlama tek yerde), `tools/cizelge.py`
  (parça, mim ve donma süreleri, çizelgedeki yer), `tools/kelimeler.py` (transkript + düzeltmeler, kelime arama),
  `tools/ses.py` (konuşma karışımı, ses yüksekliği), `tools/muzik.py` (fon müziği).
- Efektler: `tools/efekt.py` (denetim, parçalara dağıtma, donma, tekrar bulma), `tools/efekt_ses.py`,
  `tools/efekt_gorsel.py`. Kanal kimliği çizimi `tools/marka.py`; `tools/kapak.py` kanal kapağı, `tools/yayin.py` video kapakları.
- `tools/onbellek.py`: uzun video parçaları `.arac/parca/`'da saklanır; ffmpeg komutu değişmeyen parça yeniden kodlanmaz,
  parçalar baştan 4K, birleştirme kopya. Parça klibinde ses ve görüntü tam aynı uzunlukta olmalı.
- `tools/tercih.py`: seans başı sorularının cevapları (`.arac/seans.json`); `hazirla` ve `uret` bunlara uyar.
- `tools/kirpma.py` (durgun kenar kırpma), `tools/marka_video.py` (kanal girişi/bitişi),
  `tools/yayin.py` (video/Short kapakları, `3 - Yükle/yayın metinleri.md`). Derleme zamanlaması tek yerde:
  `plan.derleme_parcalari`.
- `tools/altyazi_srt.py`: Shorts için YouTube'a yüklenecek `.tr.srt`/`.en.srt`; çeviriyi Claude şablona yazar
  (`disa` → `altyazi_en.txt` → `ice`), `akis uret` Shorts'tan sonra `disa` çalıştırır.
- `tools/dongu.py`: Shorts döngü noktası (ilk parçanın başı son kareye benzeyen kareye kayar; `kanal.json`
  `dongu`, Short'ta `dongu` ezer).
- `tools/mim.py`: mim ve ses kataloglarındaki `kelime`leri uzun videonun ve Short'ların konuşmasında arayıp önerir
  (`kullanma: true` ve dosyası olmayan dışarıda; aynı mim 5 sn içinde bir kez). Katalog biçimi: `ornek/kanal/`.
- `tools/ilerleme.py`: süren işin yüzdesi ve kalan süresi (`.arac/ilerleme.json`); `akis` yazar, terminal gösterir.
- `tools/altyazi_duzelt.py`: Shorts altyazısını düzenlenebilir metne döker (`disa`) ve düzeltmeleri
  `.arac/duzeltme.json`'a işler (`ice`).
- `tools/ortak.py`: `kodlayici(tur)` (genis ara parça, 4k derleme teslimi, dikey Shorts teslimi, hafif, taslak; YouTube
  önerilen ayarları: GOP 30, 2 B-kare, BT.709, ses 384k), `nvenc_var()`, `cuda_var()`; NVIDIA yoksa CPU yolu.
- Teslim boyutu: kurgu iç çözünürlükte (2560x1440, 1080x1920) yapılır, son kodlamada `GENIS_TESLIM` (4K) /
  `DIKEY_TESLIM` (1440x2560) boyutuna büyütülüp hafif keskinleştirilir (`tools/klip.py`).
- Kanal klasörü (repo dışında): `kanal.json`, `calisma/<tarih>_<ad>/` (`1 - Kayıtlar`, `2 - Seçim`, `3 - Yükle`,
  `4 - Resolve`, gizli `.arac/`; düzen `tools/yollar.py`, eski seans `python -m tools.yollar tasi <seans>`;
  `kurgu.json` kurgu planıdır, bütün alanlar `docs/kurgu-plani.md`), `malzeme/muzik/`, `malzeme/mim/` (mim görselleri), `malzeme/sansur.txt`,
  `malzeme/kanal/`.
- `ornek/kanal/`: yeni kanal için şablon (`kanal-kur` kopyalar).

## Ortam

- Windows, Python `.venv`: `.venv\Scripts\python -m ...`. ffmpeg `imageio-ffmpeg` ile gelir.
- NVIDIA GPU varsa NVENC ve CUDA kullanılır; yoksa libx264 ve CPU whisper (`transkript_modeli`).
- `models/` (whisper, YOLO) ve `yerel.json` git dışıdır.
- Commit mesajları Türkçe, öneksiz.

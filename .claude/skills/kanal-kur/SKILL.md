---
name: kanal-kur
description: Yeni bir kullanıcının YouTube kanalını bu araçlar için kurar (kanal klasörü, kanal.json, yerel.json, kanal görselleri) ya da var olan kanala yeni bir oyun ekler. Kullanıcı "kanalımı kur", "kurulum", "yeni oyun ekle" dediğinde ya da bir araç "Kanal kurulmamış" hatası verdiğinde kullan.
---

# Kanal kurulumu

Kanal klasörü repo dışında durur: `kanal.json`, `calisma/`, `malzeme/muzik/`, `malzeme/sansur.txt`, `malzeme/kanal/` (mim görselleri `malzeme/mim/`).
Repo kökündeki `yerel.json` (git dışı) o klasörü gösterir: `{"kanal": "<klasörün tam yolu>"}`.
Şablon: `ornek/kanal/`. Alanların anlamı ve varsayılanları: `tools/kanal.py`.

Komutlar repo kökünde, `.venv\Scripts\python` ile. `.venv` yoksa önce README'deki kurulumu yaptır.

## Kip: yeni kanal

### 1. Soruları tek seferde sor

Hepsini tek mesajda (AskUserQuestion varsa onunla) sor; bilmediklerine öneri sun:

- **Kanal adı** (ör. "ORNEK KANAL") ve **slogan** (ör. "OYUN & SOHBET"; boş olabilir).
- **Logo harfleri:** amblemde büyük yazılacak 1–3 harf (ör. "OK").
- **Renkler:** üç şerit rengi ve bir vurgu rengi (`#rrggbb`). Kararsızsa şablondakileri öner.
- **Kanal klasörü:** öneri `%USERPROFILE%\Videos\<KanalAdı>`.
- **Oyun:** oyunun adı, kayıtların düştüğü klasör, oyunda neyin takip edileceği:
  - `arac`: araba/kamyon (yarış, drift oyunları);
  - `kisi`: insan karakter (TPS, aksiyon);
  - `hareket`: nesne takibi yok, Shorts sabit orta kadraj (strateji, FPS, emin değilse bu).
- **Kayıt programı:** `nvidia` ya da `obs`.
- **Dil:** konuşma dili (varsayılan `tr`).

### 2. Mikrofon izini ölç

Kullanıcıdan bir deneme kaydının yolunu iste (birkaç saniyelik, konuşarak) ve:

```powershell
.venv\Scripts\python -m tools.seans --incele "<kayıt dosyası>"
```

Çıktıdaki öneriyi kullan: iki ses izi varsa `"mikrofon_izi": 1`, tek izse `null`. Tek izse ve kullanıcı ayrı mikrofon
istiyorsa `docs/kayit-rehberi.md`'deki NVIDIA/OBS ayarını anlat; ayarı yaptıktan sonra yeniden ölç.
Kayıtta HUD/performans yazısı üstte ya da altta sabit bir şerit kaplıyorsa `ust_kirp` (piksel, 1440p'ye göre) öner;
yoksa 0.

### 3. Klasörü ve ayarları yaz

1. `ornek/kanal/` içeriğini kanal klasörüne kopyala (klasör doluysa üzerine yazmadan önce sor). Mim ve ses
   kataloglarındaki (`malzeme/mim/katalog.json`, `malzeme/ses/katalog.json`) iki kayıt örnektir; dosyası olmadıkça önerilmez.
2. `kanal.json`'u cevaplarla doldur. Oyun anahtarı küçük harf, boşluksuz (ör. `"valorant"`); `varsayilan_oyun` o.
   Oyunun `klasor`'üne kayıt klasörünü yaz. Steam kullanıyorsa ekran görüntüleri için
   `"steam": {"kullanici": <id>, "oyun": <appid>}`: `C:\Program Files (x86)\Steam\userdata\<id>\760\remote\<appid>`
   klasörlerinden bulunur; yoksa `null`.
3. Repo köküne `yerel.json` yaz: `{"kanal": "<kanal klasörü>"}` (JSON'da ters bölüleri `\\` yaz ya da `/` kullan).
4. Doğrula: `.venv\Scripts\python -c "from tools.kanal import kanal; k = kanal(); print(k.ad, list(k.oyunlar))"`.
   `KanalHatasi` çıkarsa mesajdaki alanı düzelt.

### 4. Donanımı bildir

```powershell
.venv\Scripts\python -c "from tools.ortak import nvenc_var, cuda_var; print(nvenc_var(), cuda_var())"
```

- `True True`: NVIDIA ile hızlı yol (NVENC kodlama, GPU'da `large-v3` transkript).
- `nvenc_var` yanlış: video libx264 ile kodlanır (daha yavaş, aynı biçim).
- `cuda_var` yanlış: transkript CPU'da `transkript_modeli` ile (varsayılan `medium`). Yavaşsa `small` önerilebilir.
  NVIDIA kartı olduğu hâlde yanlışsa PyTorch CUDA'sız kurulmuştur: README'deki CUDA'lı kurulumu öner.

### 5. Modeller

Modeller `models/` klasörüne ilk kullanımda iner. İlk `hazirla`'dan önce kullanıcıya söyle ve onay al:

- whisper `large-v3` (GPU) ~3 GB ya da `medium` (CPU) ~1.5 GB (`small` ~0.5 GB);
- YOLO (`yolo26n.pt`, ~6 MB): yalnız takip `arac` ya da `kisi` ise.

Onay vermezse indirme yapma; `hazirla` ilk çalıştığında ineceğini söyle.

### 6. Kanal görselleri

Görselleri kanal klasörünün `malzeme/kanal/` alt klasörüne üret:

```powershell
.venv\Scripts\python -m tools.kapak kapak "<kanal>\malzeme\kanal\kapak.png"
.venv\Scripts\python -m tools.kapak sade marka "<kanal>\malzeme\kanal\kapak_sade.png"
.venv\Scripts\python -m tools.kapak profil "<kanal>\malzeme\kanal\profil.png"
.venv\Scripts\python -m tools.kapak filigran "<kanal>\malzeme\kanal\filigran_150.png"
```

Hepsini PIL ile tek bir temas sayfasında yan yana birleştir (`malzeme/kanal/secenekler.jpg`), ona bir kez bak, kullanıcıya
göster; seçimi kullanıcı yapar. Renk ya da logo değişikliği isterse `kanal.json`'u güncelleyip yeniden üret.
YouTube'a yükleme kullanıcının işi: kapak 2560x1440, profil 800x800, filigran 150x150.

### 7. Bitir

Kısaca bildir: kanal klasörü, oyun(lar), mikrofon ayarı, GPU durumu, üretilen görseller. Sonraki adım: kayıt
ayarları için `docs/kayit-rehberi.md`, ilk video için "yeni seans: <ad>".

## Kip: oyun ekle

Kanal zaten kurulu (`kanal()` çalışıyor). Yalnız oyun sorularını sor (ad, kayıt klasörü, takip, varsa Steam,
`ust_kirp` için deneme kaydı) ve `kanal.json`'daki `oyunlar`'a yeni bir anahtar ekle. Varsayılan oyunu değiştirmek
isteyip istemediğini sor. Mikrofon ve kayıt programı kanal düzeyindedir; değişmişse sor. Sonra 3.4'teki doğrulamayı
çalıştır.

## Yapma

- Kanal klasöründeki var olan seansları, müziği ve görselleri silme ya da üzerine yazma.
- `kanal.json`'a `tools/kanal.py`'nin tanımadığı değer yazma; şüphede şablona bak.

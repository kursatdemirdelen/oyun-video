# oyun-video

Oyun kayıtlarından (NVIDIA anlık tekrar ya da OBS) YouTube derlemesi, dikey Shorts ve DaVinci Resolve zaman
çizelgesi üreten yerel araçlar. Claude Code ile konuşarak kullanılmak üzere tasarlandı: kaydı at, "yeni seans" de,
önizlemelerden anları seç, videoyu al.

Kanalının adı, renkleri, oyunları ve kayıt ayarları kendi kanal klasöründeki `kanal.json`'da durur; repo herkes için
aynıdır.

## Ne yapar

- **Transkript:** faster-whisper ile kelime zamanlı; mikrofon ayrı iz kaydedildiyse ayrı işlenir.
- **Aday anlar:** aksiyon, temas, konuşma, sinematik; her biri için önizleme klibi ve `adaylar.md` listesi.
- **Kurgu:** `kurgu.json` planından 1440p derleme + 1080p sürüm, dikey Shorts (araç/kişi takibi ya da sabit orta
  kadraj), kelime vurgulu altyazı, küfür bip'i, tetik kelimelerle görsel katman ve sayaç, müzik.
- **Kalite:** mikrofon gürültü temizliği, −14 LUFS ses, durgun kenar kırpma, Shorts başına kısa fragman,
  kanal girişi (2 sn) ve YouTube bitiş ekranına uygun bitiş (12 sn).
- **Resolve paketi:** FCPXML zaman çizelgesi, parça sesleri, müzik, altyazı (.srt) ve katman PNG'leri.
- **Yayın paketi:** video ve Short kapakları, bölüm zamanlı yükleme metni taslağı.
- **Kanal görselleri:** kanal kapağı, logo, profil resmi, filigran (`tools/kapak.py`).

## Kurulum (Windows)

Gerekenler: Python 3.13, Git, [Claude Code](https://claude.com/claude-code).

```powershell
git clone https://github.com/kursatdemirdelen/oyun-video.git
cd oyun-video
py -3.13 -m venv .venv
```

NVIDIA ekran kartın varsa (CUDA'lı PyTorch; transkript ve takip çok daha hızlı):

```powershell
.venv\Scripts\python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
```

NVIDIA yoksa:

```powershell
.venv\Scripts\python -m pip install torch torchvision
```

Sonra:

```powershell
.venv\Scripts\python -m pip install -r requirements.txt
```

ffmpeg `imageio-ffmpeg` paketiyle gelir. GPU yoksa video libx264 ile, transkript CPU'da `medium` modelle yapılır
(daha yavaş; `kanal.json`'da `transkript_modeli` ile değiştirilebilir). Kod Windows'un Bahnschrift ve Arial
fontlarını kullanır.

## Başlangıç

Repo klasöründe Claude Code'u aç ve **"kanalımı kur"** de. `kanal-kur` skill'i:

1. kanal adı, slogan, logo harfleri, renkler, oyun ve kayıt klasörünü sorar;
2. bir deneme kaydına bakıp mikrofonun ayrı iz olup olmadığını söyler;
3. kanal klasörünü (`ornek/kanal` şablonundan) ve `yerel.json`'u yazar;
4. GPU durumunu bildirir, kanal görsellerini üretip seçtirir.

Yeni bir oyun eklemek için: "yeni oyun ekle". Kayıt ayarları için: [docs/kayit-rehberi.md](docs/kayit-rehberi.md).

## Video akışı

Claude Code'da "yeni seans: <ad>" demen yeter (`yeni-video` skill'i). Elle:

```powershell
.venv\Scripts\python -m tools.akis hazirla <ad> [--oyun <oyun>]   # kayıt → seans → aday önizlemeleri
# onizleme/adaylar.md'den anları seç, kurgu.json yaz (örnek: docs/kurgu-ornegi.json)
.venv\Scripts\python -m tools.altyazi_duzelt disa <seans>          # altyazıyı düzenlenebilir metne dök
.venv\Scripts\python -m tools.altyazi_duzelt ice <seans>           # düzeltmeleri işle
.venv\Scripts\python -m tools.akis uret <seans>                    # derleme, Shorts, Resolve paketi, kapaklar, taslak
```

## Güncelleme

```powershell
git pull
.venv\Scripts\python -m pip install -r requirements.txt
```

Kanal klasörün repo dışında olduğu için güncelleme ayarlarına ve seanslarına dokunmaz.

## Klasörler

| Yer | İçerik |
|---|---|
| `tools/` | araçlar (her biri `python -m tools.<ad>` ile çalışır) |
| `tests/` | `pytest` (GPU ve yavaş testler işaretli: `-m "not gpu and not yavas"`) |
| `ornek/kanal/` | yeni kanal şablonu: `kanal.json`, sansür sözlüğü, boş `muzik/` ve `mimler/` |
| `docs/` | kayıt rehberi, kurgu planı örneği |
| kanal klasörün | `kanal.json`, `seanslar/`, `muzik/`, `mimler/`, `sozluk/`, `gorseller/` (repo dışında) |

## Claude Code olmadan

Bütün araçlar komut satırından çalışır. `ornek/kanal`'ı bir yere kopyala, `kanal.json`'u düzenle ve
`OYUN_VIDEO_KANAL` ortam değişkenini o klasöre ayarla (ya da repo köküne `{"kanal": "<klasör>"}` içeren
`yerel.json` yaz). Sonra yukarıdaki akış komutlarını kullan.

## Lisans

Kod MIT lisanslıdır ([LICENSE](LICENSE)). Müzik ve mim görselleri kanal klasöründe durur, repoya girmez; kullandığın
içeriğin lisansı sana aittir.

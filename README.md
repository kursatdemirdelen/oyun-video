<div align="center">

# 🎮 oyun-video

**Oyun kayıtlarını, bir sohbetle YouTube videosuna ve Shorts'a çeviren yerel araç seti.**

Kaydı at, "yeni seans" de, en iyi anları seç. Derleme, dikey Shorts, kapaklar ve yükleme metni hazır olsun.

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4?logo=windows&logoColor=white)
![Claude Code](https://img.shields.io/badge/Claude%20Code-ile%20konu%C5%9Farak-D97757)
![Lisans](https://img.shields.io/badge/lisans-MIT-green)

</div>

---

## Neden?

Oyun oynarken güzel anlar yaşanıyor ama onları videoya çevirmek saatler sürüyor: saatlerce kaydı izlemek, iyi
anları bulmak, kesmek, altyazı yazmak, sesi dengelemek, Shorts için kadrajı elle kaydırmak, kapak tasarlamak.
Çoğu zaman o kayıtlar klasörde unutuluyor.

**oyun-video** bu işin sıkıcı kısmını üstleniyor. Kayıtlarını dinliyor, izliyor ve sana "şu anlar iyi görünüyor"
diye kısa önizlemeler sunuyor. Sen yalnızca hangilerini istediğini söylüyorsun; gerisini o yapıyor.

- ⏱️ **Saatler yerine dakikalar.** Kurguyla değil, oyunla uğraşırsın.
- 💬 **Program öğrenmek yok.** [Claude Code](https://claude.com/claude-code) ile Türkçe konuşarak kullanılır.
- 🏠 **Her şey senin bilgisayarında.** Kayıtların hiçbir sunucuya yüklenmez, abonelik yok.
- 🎨 **Senin kanalın, senin kimliğin.** Ad, renk, logo ve oyunlar tek bir ayar dosyasında.
- 🧩 **Bitmiş video ya da düzenlenebilir proje.** İstersen son dokunuşu DaVinci Resolve'da yaparsın.

## Nasıl çalışır?

```mermaid
flowchart TD
    A["🎥 Oyun kaydı<br/>NVIDIA ya da OBS"] --> B["🔍 Hazırla<br/>transkript ve analiz"]
    B --> C["⭐ Aday anlar<br/>kısa önizlemeler"]
    C --> D["✂️ Sen seçersin<br/>hangi anlar, başlık, müzik"]
    D --> E["🎬 Üret"]
    E --> F["📺 YouTube derlemesi"]
    E --> G["📱 Dikey Shorts"]
    E --> H["🖼️ Kapaklar ve yükleme metni"]
    E --> I["🎞️ DaVinci Resolve projesi"]
```

Bir örnek sohbet:

> **Sen:** yeni seans: cuma gecesi
>
> **Claude:** 14 aday an buldum, önizlemeler `2 - Seçim/` klasöründe.
>
> **Sen:** 2, 5, 9 ve 11'i al; 5 ile 9 Short olsun, başlık "Son virajda kaza", müzik hızlı olan.
>
> **Claude:** Kurgu planını yazdım. Altyazıları kontrol etmek ister misin?
>
> **Sen:** altyazı tamam, üret.

## Ne üretir?

| Çıktı | İçinde ne var |
|---|---|
| 🎬 **Derleme** | 4K (1440p kayıt büyütülüp keskinleştirilir), YouTube önerilen kodlama ayarlarıyla; kanal girişi ve YouTube bitiş ekranına uygun kapanışla |
| 📱 **Shorts** | 9:16 dikey, 1440x2560 60 fps; ortadan kırpma, tam görüntü (siyah bantlı), 4:3 ya da kare kesim, araç takibi; başta ve sonda üst yazı; ~10 sn'lik taslakla önce kontrol |
| 💬 **Altyazı** | Kelime kelime vurgulanan altyazı, küfürlere otomatik bip |
| 🔊 **Ses** | Mikrofon uğultusu temizliği, YouTube'un sevdiği −14 LUFS seviyesi, müzik |
| ✨ **Katmanlar** | Belirli kelimeler söylenince ekrana gelen görseller ve sayaçlar |
| 🤡 **Komik editler** | Ses efekti ve mim sesleri, yakınlaşma, pop/kay/sars/yay girişli görseller, bulanık geçiş, donma + tek kelime, tekrar edilen kelimeye büyüyen yazı, drift aralarında aksiyon müziği |
| 🗣️ **Konuşma bölümleri** | Sohbetli uzun kayıtlar konulara bölünür; seçtiğin bölümlerden uzun video, aralarda kısa nefes anları, YouTube bölüm listesi |
| 🖼️ **Yayın paketi** | Video ve Short kapakları, bölüm zamanlı açıklama taslağı, etiketler |
| 🎞️ **Resolve paketi** | FCPXML zaman çizelgesi, parça sesleri, müzik, ses efektleri, `.srt` altyazı, katman görselleri |
| 🎨 **Kanal görselleri** | Kanal kapağı, logo, profil resmi, filigran |

Yarış ve araç oyunlarında araç takibi, karakterli oyunlarda kişi takibi, ikisi de yoksa hareket analizi kullanılır.
Hangisinin kullanılacağını oyunu eklerken seçersin.

Uzun işlerde yüzde ve kalan süre: `python -m tools.ilerleme`.

## Hızlı başlangıç

**Gerekenler:** Windows, Python 3.13, Git, [Claude Code](https://claude.com/claude-code). NVIDIA ekran kartı
önerilir ama şart değil. İlk kez kuruyorsan adım adım anlatım, doğrulama ve sorun giderme:
[docs/kurulum-rehberi.md](docs/kurulum-rehberi.md).

```powershell
git clone https://github.com/kursatdemirdelen/oyun-video.git
cd oyun-video
py -3.13 -m venv .venv
```

NVIDIA ekran kartın varsa (transkript ve takip çok daha hızlı olur):

```powershell
.venv\Scripts\python -m pip install torch==2.11.0 torchvision==0.26.0 --index-url https://download.pytorch.org/whl/cu128
```

NVIDIA ekran kartın yoksa:

```powershell
.venv\Scripts\python -m pip install torch==2.11.0 torchvision==0.26.0
```

Ardından:

```powershell
.venv\Scripts\python -m pip install -r requirements.txt
```

Sonra repo klasöründe Claude Code'u aç ve **"kanalımı kur"** de. Kanal adını, renklerini, oynadığın oyunu ve
kayıt klasörünü sorar; bir deneme kaydına bakıp ayarları kontrol eder ve kanal görsellerini üretir.

Kayıt ayarları (NVIDIA ve OBS, mikrofonu ayrı iz almak) için: [docs/kayit-rehberi.md](docs/kayit-rehberi.md).

**Döngü noktası:** `kanal.json`'a `"dongu": true` eklersen Shorts'un başı, son kareye en çok benzeyen kareye
kaydırılır (en çok 2 sn); Short tekrar başladığında kesik daha az fark edilir. Tek bir Short'ta `kurgu.json`'daki
`"dongu": true/false` kanal ayarını ezer; fragmanlı Short'ta uygulanmaz.

<details>
<summary>💡 Ekran kartı olmadan</summary>

ffmpeg `imageio-ffmpeg` paketiyle gelir, ayrıca kurman gerekmez. NVIDIA kart yoksa video işlemcide (libx264)
kodlanır ve transkript işlemcide `medium` modelle yapılır. Çalışır ama daha yavaştır; `kanal.json`'daki
`transkript_modeli` ile daha küçük bir model seçebilirsin. Yazılar Windows'un Bahnschrift ve Arial fontlarıyla
çizilir. Shorts yazıları için kanal fontu seçebilirsin: kanal klasöründe `fontlar/` altına fontu koy, `kanal.json`'a
`"yazi": {"ust": {"font": "Anton-Regular.ttf"}, "alt": {"font": "Inter[opsz,wght].ttf", "wght": 500, "opsz": 20}}` ekle.

</details>

## Günlük kullanım

Claude Code'da şunları demen yeterli:

| Ne dersin | Ne olur |
|---|---|
| `yeni seans: <ad>` | Kayıtları taşır, hazırlığı başlatır; beklerken geceyi ve ne istediğini seçenekli sorar |
| anları, başlığı ve müziği söylersin | Kurgu planını (`kurgu.json`) yazar |
| `altyazı tamam` | Düzelttiğin altyazıları işler |
| `<ad> short'unun taslağı` | Tek Short'u küçük boyutta hızlıca üretir (kontrol için) |
| `<ad> short'unu üret` | Yalnız o Short'u son kalitede üretir |
| `üret` | Derlemeyi, Shorts'u ve kapakları üretir; istersen Resolve paketini de yazar |
| `yeni oyun ekle` | Kanalına başka bir oyun ekler |

<details>
<summary>⌨️ Komut satırından</summary>

```powershell
.venv\Scripts\python -m tools.akis hazirla <ad> [--oyun <oyun>]   # kayıt → seans → konuşma paragrafları / aday önizlemeleri
.venv\Scripts\python -m tools.tercih <seans> --gece sohbet --cikti shorts  # seans cevapları; hazırlık ve üretim uyar
# 2 - Seçim/adaylar.md'den anları seç, kurgu.json yaz (örnek: docs/kurgu-ornegi.json)
.venv\Scripts\python -m tools.bolumler onizle <seans>             # bolumler.json'dan bölüm önizlemeleri
.venv\Scripts\python -m tools.bolumler derleme <seans> 3 1 5      # seçilen bölümlerden uzun video planı
.venv\Scripts\python -m tools.altyazi_duzelt disa <seans>          # altyazıyı düzenlenebilir metne dök
.venv\Scripts\python -m tools.altyazi_duzelt ice <seans>           # düzeltmeleri işle
.venv\Scripts\python -m tools.akis uret <seans> --short <ad> --taslak  # tek Short, 540x960 hızlı taslak
.venv\Scripts\python -m tools.akis uret <seans> --short <ad>         # tek Short, son kalite
.venv\Scripts\python -m tools.mim oner <seans> [--short <ad>]      # konuşmada geçen kelimeye göre mim/ses önerisi
.venv\Scripts\python -m tools.ilerleme [<seans>]                  # süren işin yüzdesi ve kalan süresi
.venv\Scripts\python -m tools.akis uret <seans>                    # derleme, Shorts, kapaklar, taslak (--resolve: Resolve paketi)
.venv\Scripts\python -m tools.altyazi_srt disa <seans>            # Shorts .tr.srt + İngilizce çeviri şablonu
.venv\Scripts\python -m tools.altyazi_srt ice <seans>             # doldurulan şablondan .en.srt
```

Claude Code olmadan kurmak için `ornek/kanal`'ı bir yere kopyala, `kanal.json`'u düzenle ve
`OYUN_VIDEO_KANAL` ortam değişkenini o klasöre ayarla (ya da repo köküne `{"kanal": "<klasör>"}` içeren
`yerel.json` yaz).

</details>

## Güncelleme

```powershell
git pull
.venv\Scripts\python -m pip install -r requirements.txt
```

Kanal klasörün repo dışında durduğu için güncelleme ayarlarına ve seanslarına dokunmaz.

<details>
<summary>📁 Klasörler</summary>

| Yer | İçerik |
|---|---|
| `tools/` | araçlar (her biri `python -m tools.<ad>` ile çalışır) |
| `tests/` | `pytest` (GPU ve yavaş testler işaretli: `-m "not gpu and not yavas"`) |
| `ornek/kanal/` | yeni kanal şablonu: `kanal.json`, sansür sözlüğü, boş `muzik/` ve `gorseller/mim/` |
| `docs/` | kayıt rehberi, kurgu planı örneği |
| kanal klasörün | `kanal.json`, `seanslar/`, `muzik/`, `sozluk/`, `gorseller/` (mim görselleri `gorseller/mim/`; repo dışında) |

</details>

## Lisans

Kod MIT lisanslıdır ([LICENSE](LICENSE)). Müzik ve mim görselleri senin kanal klasöründe durur, repoya girmez;
kullandığın içeriğin lisansı sana aittir.

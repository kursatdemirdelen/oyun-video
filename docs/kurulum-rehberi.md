# Sıfırdan kurulum rehberi

Bilgisayarında hiçbir şey kurulu değilmiş gibi, adım adım. Toplam 20–40 dakika (çoğu indirme süresi).
Komutlar **PowerShell**'de çalışır (Başlat → "PowerShell").

## 1. Gerekli programlar

| Program | Neden | Kurulum |
|---|---|---|
| Python 3.13 | araçlar Python'la yazıldı | `winget install Python.Python.3.13` |
| Git | repoyu indirmek ve güncellemek | `winget install Git.Git` |
| Claude Code | araçları Türkçe konuşarak kullanmak | [claude.com/claude-code](https://claude.com/claude-code) sayfasındaki Windows adımları |

Kurulumdan sonra PowerShell'i kapatıp yeniden aç, sonra kontrol et:

```powershell
py -3.13 --version
git --version
```

İkisi de sürüm yazmalı. `py` bulunamazsa Python kurulumunu "Add python.exe to PATH" işaretli olarak tekrarla.

## 2. Repoyu indir ve sanal ortamı kur

Repoyu kayıtlarının **dışında** bir klasöre indir (ör. `Belgeler`):

```powershell
git clone https://github.com/kursatdemirdelen/oyun-video.git
cd oyun-video
py -3.13 -m venv .venv
```

## 3. PyTorch: ekran kartına göre birini seç

Ekran kartını öğrenmek için: Görev Yöneticisi → Performans → GPU.

**NVIDIA ekran kartı varsa** (önerilen; transkript ve araç takibi kat kat hızlı, ~3 GB indirme):

```powershell
.venv\Scripts\python -m pip install torch==2.11.0 torchvision==0.26.0 --index-url https://download.pytorch.org/whl/cu128
```

**NVIDIA yoksa** (AMD, Intel ya da dizüstü dahili kart):

```powershell
.venv\Scripts\python -m pip install torch==2.11.0 torchvision==0.26.0
```

NVIDIA kartta sürücünün güncel olması yeter (NVIDIA app → Sürücüler); ayrıca CUDA kurman gerekmez.

## 4. Diğer paketler

```powershell
.venv\Scripts\python -m pip install -r requirements.txt
```

ffmpeg bu adımla gelir (`imageio-ffmpeg`), ayrıca kurulmaz.

## 5. Kurulumu doğrula

```powershell
.venv\Scripts\python -m pytest -q -m "not yavas"
```

Hepsi `passed` ya da `skipped` olmalı. NVIDIA kartın yoksa GPU testleri **atlanır** (`skipped`), bu normal.
NVIDIA kartın varsa ortam testini ayrıca çalıştır; kartı ve kodlayıcıyı görüyor mu, burada anlaşılır:

```powershell
.venv\Scripts\python -m pytest tests/test_ortam.py -q
```

## 6. Modeller (ilk kullanımda kendiliğinden iner)

İlk transkriptte ve ilk araç takibinde modeller `models/` klasörüne indirilir; Claude Code indirmeden önce adını ve
boyutunu söyleyip onay ister:

| Model | Ne zaman | Boyut |
|---|---|---|
| Whisper `large-v3` | NVIDIA varsa transkript | ~3 GB |
| Whisper `medium` | NVIDIA yoksa transkript (varsayılan) | ~1,5 GB |
| Whisper `small` | NVIDIA yok ve bilgisayar yavaşsa (`kanal.json` → `"transkript_modeli": "small"`) | ~0,5 GB |
| YOLO `yolo26n` | Shorts'ta araç/kişi takibi | ~5 MB |

## 7. Kanalını kur

Repo klasöründe Claude Code'u aç:

```powershell
claude
```

ve **"kanalımı kur"** de. Kanal adını, renklerini, oyununu ve kayıt klasörünü sorar; kanal klasörünü (kayıtlar,
müzik, mimler, ayarlar) repo dışında oluşturur. Kayıt programının ayarları (mikrofonu ayrı iz almak önemli):
[kayit-rehberi.md](kayit-rehberi.md).

Sonra bir kaydın varsa: **"yeni seans: deneme"**.

## Sorun çıkarsa

| Belirti | Çözüm |
|---|---|
| `py` ya da `git` tanınmıyor | PowerShell'i kapatıp aç; olmazsa programı PATH seçeneğiyle yeniden kur |
| `.venv\Scripts\python` bulunamadı | 2. adımı `oyun-video` klasörünün içinde çalıştırdığından emin ol |
| NVIDIA var ama `test_torch_cuda` başarısız | torch CUDA'sız kurulmuş: `pip uninstall torch torchvision`, sonra 3. adımdaki NVIDIA komutu |
| `KanalHatasi: Kanal kurulmamış` | 7. adım: Claude Code'da "kanalımı kur" |
| Transkript çok yavaş | NVIDIA yoksa beklenen; `transkript_modeli`'ni `small` yap |
| Güncelleme | repo klasöründe `git pull`, ardından 4. adım (yeni paket eklenmiş olabilir) |

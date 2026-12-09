---
name: yeni-video
description: Yeni oyun kaydından Shorts (öncelikli), derleme ve DaVinci Resolve paketi hazırlama akışı. Kullanıcı "yeni seans", "yeni video", "kayıt attım", "short çıkar", "altyazı tamam" ya da "üret" dediğinde kullan.
---

# Yeni video akışı

Kayıtlar, `kanal.json`'daki oyun profilinin `klasor` alanında durur; seanslar kanal klasörünün `seanslar/` altına
gider. Komutlar repo kökünde, `.venv\Scripts\python` ile. Uzun adımları arka planda çalıştır; bitişte bildirilir.
Kanal kurulmamışsa (`KanalHatasi: Kanal kurulmamış`) önce `kanal-kur` skill'i.

Öncelik Shorts: kısa, tek olaylı videolar. Derleme yalnız gece genel olarak iyiyse ve kullanıcı isterse.

## 1. Hazırla (otomatik, soru sorma)

```powershell
.venv\Scripts\python -m tools.akis hazirla <ad> [--oyun <oyun>]
```

`--oyun` yalnız kanalda birden çok oyun varsa ve kullanıcı varsayılan dışındakini oynadıysa (`kanal.json`'daki
`oyunlar` anahtarı). Kayıtları seansa taşır; transkript, analiz, tespit ve aday önizlemelerini üretir.
Yarıda kalırsa seans klasörüyle tekrar: `hazirla <seans klasörü>` (taşıma atlanır).
Bitince kullanıcıya yalnız şunu söyle: kaç aday çıktı, `onizleme/adaylar.md` ve önizleme videolarından
seçim yapması. Videoları/görselleri sen açma.

## 2. Short planı (kullanıcının seçimiyle)

Kullanıcı Short yapılacak adayları söyler. Her biri için öner, kullanıcı seçsin:

- **Üst yazı** (`ust_yazi`): 2–3 seçenek. Gecenin konusundan, olayı merak ettiren kısa bir cümle; espri serbest.
  En fazla 3 satır (Anton, büyük harf); uzunsa `plan_dogrula` hata verir. Videonun ilk 3 ve son 2 saniyesinde görünür.
- **Düzen** (`duzen`): `kes` (varsayılan, 9:16 ortadan kırpma, araç ortadaysa), `sigdir` (yatay görüntü tam,
  üstte/altta siyah bant; geniş açılı anlar), `takip` (araç kadrajda geziniyorsa; yavaş).
- **Süre**: 30 sn altı ya da 45–60 sn. 30–45 sn "ölü bölge", 60 sn üstü ve 5 sn altı için `uret` uyarı basar.
- **Müzik**: Short'un kendi `muzik`'i planınkini ezer, `null` müziksiz. Künye videoya değil açıklamaya yazılır.

`onizleme/adaylar.json`'dan zamanları alıp `kurgu.json` yaz (biçim: `docs/kurgu-ornegi.json`; varsa önceki
seansların `kurgu.json`'u). Short adları benzersiz olmalı.

## 3. Altyazı düzeltme

```powershell
.venv\Scripts\python -m tools.altyazi_duzelt disa <seans>          # seans/altyazi_duzelt.txt
```

Kullanıcı metni düzeltir, "altyazı tamam" der:

```powershell
.venv\Scripts\python -m tools.altyazi_duzelt ice <seans>           # duzeltme.json'a işler
```

## 4. Taslak → son

Her Short önce taslak (540×960, ~10 sn), `cikti/taslak/` altına:

```powershell
.venv\Scripts\python -m tools.akis uret <seans> --short <ad> --taslak
```

Taslaktan 2–3 kare çıkarıp (başta üst yazı, ortada altyazı) bak; kadraj, yazı taşması ya da altyazı sorunu varsa
`kurgu.json`'u düzelt, taslağı tekrarla. Kullanıcı onaylayınca son üretim (1080×1920, 60 fps, ~30 Mbps, kapak ve
`yayin_taslak.md`):

```powershell
.venv\Scripts\python -m tools.akis uret <seans> --short <ad> [--short <ad2>]
```

`--short` birden çok verilebilir; yalnız seçilenler üretilir, diğer Short'lar ve derleme dokunulmaz.

## 5. Derleme (isteğe bağlı)

```powershell
.venv\Scripts\python -m tools.akis uret <seans> [--sadece derleme|shorts]
```

Derleme (1440p + 1080p), Shorts, `resolve/` paketi (FCPXML + sesler + altyazı + OKU.md), kapaklar ve
`yayin_taslak.md`. Hızlı kontrol: `.venv\Scripts\python -m tools.kurgu <seans> --onizleme` (720p derleme).
Bitince süreleri `sureler.json`'dan kısaca bildir.

## Kanal yazı stili

`kanal.json` → `"yazi": {"ust": {"font": "Anton-Regular.ttf"}, "alt": {"font": "Inter[opsz,wght].ttf", "wght": 500,
"opsz": 20}}`, fontlar kanal klasörünün `fontlar/` altında. Yoksa eski görünüm (Arial). Ayrıntı: `tools/stil.py`.

## Yapma

- Kodu değiştirmedikçe test çalıştırma; skill/plan/brainstorm zinciri başlatma.
- Kullanıcı istemedikçe tam üretim (`uret <seans>`) yapma; tek Short için `--short`.
- YouTube'a yükleme, silme: kullanıcının işi.

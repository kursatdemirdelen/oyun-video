---
name: yeni-video
description: Yeni oyun kaydından derleme, Shorts ve DaVinci Resolve paketi hazırlama akışı. Kullanıcı "yeni seans", "yeni video", "kayıt attım", "altyazı tamam" ya da "üret" dediğinde kullan.
---

# Yeni video akışı

Kayıtlar, `kanal.json`'daki oyun profilinin `klasor` alanında durur; seanslar kanal klasörünün `seanslar/` altına
gider. Komutlar repo kökünde, `.venv\Scripts\python` ile. Uzun adımları arka planda çalıştır; bitişte bildirilir.
Kanal kurulmamışsa (`KanalHatasi: Kanal kurulmamış`) önce `kanal-kur` skill'i.

## 1. Hazırla (otomatik, soru sorma)

```powershell
.venv\Scripts\python -m tools.akis hazirla <ad> [--oyun <oyun>]
```

`--oyun` yalnız kanalda birden çok oyun varsa ve kullanıcı varsayılan dışındakini oynadıysa (`kanal.json`'daki
`oyunlar` anahtarı). Kayıtları seansa taşır; transkript, analiz, tespit ve aday önizlemelerini üretir.
Yarıda kalırsa seans klasörüyle tekrar: `hazirla <seans klasörü>` (taşıma atlanır).
Bitince kullanıcıya yalnız şunu söyle: kaç aday çıktı, `onizleme/adaylar.md` ve önizleme videolarından
seçim yapması. Videoları/görselleri sen açma.

## 2. Kurgu planı (kullanıcının seçimiyle)

Kullanıcı aday numaralarını, Shorts'ları, başlığı ve müziği söyler. `onizleme/adaylar.json`'dan zamanları alıp
`kurgu.json` yaz (biçim: `docs/kurgu-ornegi.json`; varsa önceki seansların `kurgu.json`'u).
Hızlı kontrol için: `.venv\Scripts\python -m tools.kurgu <seans> --onizleme` (720p derleme).

## 3. Altyazı düzeltme

```powershell
.venv\Scripts\python -m tools.altyazi_duzelt disa <seans>          # seans/altyazi_duzelt.txt
```

Kullanıcı metni düzeltir, "altyazı tamam" der:

```powershell
.venv\Scripts\python -m tools.altyazi_duzelt ice <seans>           # duzeltme.json'a işler
```

## 4. Üret

```powershell
.venv\Scripts\python -m tools.akis uret <seans> [--sadece derleme|shorts]
```

Derleme (1440p + 1080p), Shorts, `resolve/` paketi (FCPXML + sesler + altyazı + OKU.md), kapaklar ve
`yayin_taslak.md`. Kullanıcı silinen bir Short'u yeniden istemiyorsa önce `kurgu.json`'dan çıkar. Bitince süreleri
`sureler.json`'dan kısaca bildir.

## Yapma

- Kodu değiştirmedikçe test çalıştırma; skill/plan/brainstorm zinciri başlatma.
- YouTube'a yükleme, silme: kullanıcının işi.

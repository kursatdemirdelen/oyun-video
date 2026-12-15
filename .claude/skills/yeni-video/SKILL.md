---
name: yeni-video
description: Yeni oyun kaydından Shorts (öncelikli), uzun video ve istenirse DaVinci Resolve paketi hazırlama akışı. Kullanıcı "yeni seans", "yeni video", "kayıt attım", "short çıkar", "altyazı tamam" ya da "üret" dediğinde kullan.
---

# Yeni video akışı

Komutlar repo kökünde, `.venv\Scripts\python` ile. Uzun adımları arka planda çalıştır; bitişte bildirilir.
Yüzde ve kalan süre: `.venv\Scripts\python -m tools.ilerleme`. `KanalHatasi: Kanal kurulmamış` çıkarsa önce
`kanal-kur` skill'i.

Yalnız gereken yan dosyayı oku: [uzun video](uzun-video.md), [efekt ve mim](efektler.md),
[kapak ve yazı tipi](kapak-ve-yazi.md).

## Çalışma sırası (onay kapıları)

Her adımda kullanıcı bir kez onaylar; onaysız bir sonraki adıma geçme, render başlatma.

1. **Plan:** önce kanalın `stil.md`'si, `docs/video-tarzi.md` (varsa) ve son onaylı `kurgu.json`. Her anı nedeniyle,
   karesiyle ve mim yeriyle tek mesajda sun.
2. **Mim:** yalnız emin olmadığın yerde 2–3 seçenek dinlet.
3. **Önizleme:** uzun videoda `tools.kurgu <seans> --onizleme` (720p), Short'ta taslak. Kullanıcıya vermeden kesim
   noktalarından kare alıp taşma ve kadraj hatasına bak. Tek düzeltme turu hedefle.
4. **Son render:** bir kez.
5. **Short:** onaylı uzun videonun anlarından.

Öneriyi net yaz, gerekçesini bir cümleyle ver; seçim gerekiyorsa `AskUserQuestion` ile seçtir. Kullanıcının her
düzeltmesini `stil.md`'ye tek satırlık kural olarak yaz; aynı düzeltme ikinci kez istenmemeli.

## 1. Hazırlığı başlat, beklerken sor

```powershell
.venv\Scripts\python -m tools.akis hazirla <ad> [--oyun <oyun>]
```

Hazırlık arkada başlar (kayıtları seansa taşır; transkript, analiz, tespit, konuşma). Yarıda kalırsa aynı komut seans
klasörüyle: taşıma atlanır. `--oyun` yalnız kullanıcı varsayılan dışında bir oyun oynadıysa; oyun `kanal.json`'da
yoksa türünü sor (araba, karakterli, diğer) ve `kanal-kur` ile profil ekle.

Hemen ardından tek ekranda sor (`AskUserQuestion`; kullanıcının zaten söylediğini sorma):

| Soru | Seçenekler | Cevap |
|---|---|---|
| Gece nasıl geçti? | Baştan sona sohbet / Yer yer sohbet / Daha çok sürüş | `--gece sohbet\|karisik\|surus` |
| Ne çıkaralım? (çoklu seçim) | Short'lar / Uzun video / Resolve projesi | `--cikti hepsi\|derleme\|shorts`, `--resolve evet` |
| Uzun video nasıl aksın? | Gecenin sırasıyla / En iyi anlar önde | `--sira gece\|en_iyi` |
| Edit yoğunluğu? | Sade / Normal / Bol mim | `--edit sade\|normal\|bol` |

Aynı mesajda serbest metinle iste: "Aklında kalan an var mı? Kabaca ne oldu, gecenin neresindeydi?" Resolve projesi
uzun videonun zaman çizelgesidir: seçildiyse uzun video da çıkar. Cevapları yaz, boş geçileni yazma (varsayılan: yer
yer sohbet, hepsi, gece sırası, normal, Resolve yok):

```powershell
.venv\Scripts\python -m tools.tercih <seans> --gece sohbet --cikti shorts --edit bol --an "RX-7'nin sesi"
```

`gece` cevabı hazırlık bittikten sonra geldiyse: `.venv\Scripts\python -m tools.bolumler hazirla <seans>` (saniyeler).

## 2. Cevaba göre ilerle

- **`anlar`**: önce bunları bul (kelimelerde ara, yoksa anlatılan zamana bak) ve kayıt · zaman ile doğrulat.
- **Sohbet**: `2 - Seçim/konusma.md`'yi oku. Yalnız Short çıkacaksa bölüm dosyası yazma, doğrudan an öner.
- **Sürüş**: `2 - Seçim/adaylar.md` ve önizlemeleri sun. Yer yer sohbette kayıt başına hangisi üretildiyse o.
- **Uzun video** çıkacaksa [uzun-video.md](uzun-video.md). Çıkmayacaksa derlemeden söz etme.
- **Edit**: [efektler.md](efektler.md); yoğunluk `edit` cevabından.

## 3. Short planı (kullanıcının seçimiyle)

Kullanıcı Short yapılacak adayları söyler. `anlar` cevabındakilerle başla. Her biri için öner, kullanıcı seçsin:

- **Üst yazı** (`ust_yazi`): 2–3 seçenek. Gecenin konusundan, olayı merak ettiren kısa bir cümle; espri serbest.
  En fazla 3 satır (Anton, büyük harf); uzunsa `plan_dogrula` hata verir. Videonun ilk 3 ve son 2 saniyesinde görünür.
- **Düzen** (`duzen`): `kes` (varsayılan, 9:16 ortadan kırpma, araç ortadaysa), `sigdir` (yatay görüntü tam,
  üstte/altta siyah bant; geniş açılı anlar), `orantili` (ortadan 4:3, bantlı; araç `sigdir`'dan büyük), `kare`
  (ortadan 1:1, bantlı; araç daha da büyük), `takip` (araç kadrajda geziniyorsa; yavaş).
- **Süre**: 30 sn altı ya da 45–60 sn. 30–45 sn "ölü bölge", 60 sn üstü ve 5 sn altı için `uret` uyarı basar.
- **Müzik**: Short'un kendi `muzik`'i planınkini ezer, `null` müziksiz. Künye videoya değil açıklamaya yazılır.

Sohbette bölümün paragraflarından 10–30 sn'lik tek olaylı anı kelime zamanlarıyla (`.arac/*.kelimeler.json`),
sürüşte `2 - Seçim/adaylar.json`'dan seçip `kurgu.json` yaz (alanlar: `docs/kurgu-plani.md`; varsa önceki
seansların `kurgu.json`'u). Short adları benzersiz olmalı.

## 4. Altyazı düzeltme

```powershell
.venv\Scripts\python -m tools.altyazi_duzelt disa <seans>          # seans/altyazi_duzelt.txt
```

Kullanıcı metni düzeltir, "altyazı tamam" der:

```powershell
.venv\Scripts\python -m tools.altyazi_duzelt ice <seans>           # .arac/duzeltme.json'a işler
```

## 5. Taslak → son

Her Short önce taslak (540×960, ~10 sn), `2 - Seçim/taslak/` altına:

```powershell
.venv\Scripts\python -m tools.akis uret <seans> --short <ad> --taslak
```

Taslaktan 2–3 kare çıkarıp (başta üst yazı, ortada altyazı) bak; kadraj, yazı taşması ya da altyazı sorunu varsa
`kurgu.json`'u düzelt, taslağı tekrarla. Kullanıcı onaylayınca son üretim (1440×2560 teslim, 60 fps, ~30–45 Mbps, kapak ve
`3 - Yükle/yayın metinleri.md`):

```powershell
.venv\Scripts\python -m tools.akis uret <seans> --short <ad> [--short <ad2>]
```

`--short` birden çok verilebilir; yalnız seçilenler üretilir, diğer Short'lar ve derleme dokunulmaz.

## 6. İngilizce altyazı (.srt)

Son üretim uzun videonun ve her Short'un klasörüne `<ad>.tr.srt`, seansa `altyazi_en.txt` şablonunu yazar. İngilizce altyazı uzun videoya
(`## Uzun video` bölümü) ve esprisi konuşmada olan Short'lara: onların `EN:` satırlarını Claude doldurur, diğerlerini boş bırak (`.en.srt` çıkmaz).
Satırlar: (kısa, konuşma dili; argoya argo karşılık, küfür yıldızlı kalır; araç ve parça adları
çevrilmez). Sonra:

```powershell
.venv\Scripts\python -m tools.altyazi_srt ice <seans>             # 3 - Yükle/.../<ad>.en.srt
```

Kullanıcı `.srt`'leri YouTube'da videoya altyazı olarak yükler (Türkçe ve İngilizce). YouTube'da dil: düz
"İngilizce"; videonun dili Türkçe kalır.

Son çıktılar yükleme düzeninde: `3 - Yükle/Uzun video/` (video + `kapak.jpg`), `3 - Yükle/Shorts/<ad>/` (video +
`kapak.jpg`), `3 - Yükle/yayın metinleri.md`. Seans düzeninin tamamı: `tools/yollar.py`.

## 7. Hepsini üret (kullanıcı isteyince)

```powershell
.venv\Scripts\python -m tools.akis uret <seans> [--sadece derleme|shorts] [--resolve]
```

Seçenek verilmezse seans cevaplarına uyar. Bitince süreleri `.arac/sureler.json`'dan kısaca bildir.

## Yapma

- Kodu değiştirmedikçe test çalıştırma; skill/plan/brainstorm zinciri başlatma.
- Kullanıcı istemedikçe tam üretim (`uret <seans>`) yapma; tek Short için `--short`.
- YouTube'a yükleme, silme: kullanıcının işi.

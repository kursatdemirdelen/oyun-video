---
name: yeni-video
description: Yeni oyun kaydından Shorts (öncelikli), derleme ve DaVinci Resolve paketi hazırlama akışı. Kullanıcı "yeni seans", "yeni video", "kayıt attım", "short çıkar", "altyazı tamam" ya da "üret" dediğinde kullan.
---

# Yeni video akışı

Kayıtlar, `kanal.json`'daki oyun profilinin `klasor` alanında durur; seanslar kanal klasörünün `seanslar/` altına
gider. Komutlar repo kökünde, `.venv\Scripts\python` ile. Uzun adımları arka planda çalıştır; bitişte bildirilir.
Kullanıcı yüzdeyi ve kalan süreyi görmek isterse: `.venv\Scripts\python -m tools.ilerleme`.
Kanal kurulmamışsa (`KanalHatasi: Kanal kurulmamış`) önce `kanal-kur` skill'i.

Öncelik Shorts: kısa, tek olaylı videolar. Derleme yalnız gece genel olarak iyiyse ve kullanıcı isterse.

## 1. Hazırla (otomatik, soru sorma)

```powershell
.venv\Scripts\python -m tools.akis hazirla <ad> [--oyun <oyun>]
```

`--oyun` yalnız kanalda birden çok oyun varsa ve kullanıcı varsayılan dışındakini oynadıysa (`kanal.json`'daki
`oyunlar` anahtarı). Kayıtları seansa taşır; transkript, analiz, tespit ve konuşma paragraflarını üretir.
Yarıda kalırsa seans klasörüyle tekrar: `hazirla <seans klasörü>` (taşıma atlanır). Yalnız paragraf adımı:
`.venv\Scripts\python -m tools.bolumler hazirla <seans>`.

Sohbetli kayıtlar `2 - Seçim/konusma.md`'ye (paragraflar) düşer; az konuşulan kayıtlar (< 20 kelime/dk) eski aday
listesine (`2 - Seçim/adaylar.md` + önizleme videoları). Oyun profilindeki `terimler` (araç, parça adları) Whisper'a
ipucu olarak gider.

## 1b. Konuşma bölümleri (sohbetli kayıtlar)

`konusma.md`'yi oku; konu değişince paragrafları bölümlere ayır (genelde 1–3 dk). Konu dışı/istenmeyen laf ayrı
bölüm olsun ki kullanıcı atabilsin (bölüm içinden kesim yok). `2 - Seçim/bolumler.json` yaz:
`[{"no": 1, "baslik": "Spoiler ve tampon", "ozet": "tek satır", "paragraflar": [3, 7]}]` (aralık kapsayıcı, tek
kayıtta, çakışmasız; paragraf atlanabilir). Sonra:

```powershell
.venv\Scripts\python -m tools.bolumler onizle <seans>    # bolum_NN.jpg/.mp4 + bolumler.md; hata varsa düzelt
```

Kullanıcıya `2 - Seçim/bolumler.md`'yi sun (toplam süreyi söyle, süre sınırı koyma); özetleri okur, yalnız
kararsız kaldıklarını izler. Seçtiği bölümlerden uzun video (sıra kullanıcının; nefes parçaları ve bölüm içi 2 sn+
sessizlik kısaltması otomatik):

```powershell
.venv\Scripts\python -m tools.bolumler derleme <seans> 3 1 5 [--sessiz-kalsin]
```

`kurgu.json`'da `derleme` yazılır, altyazı yok, `olu_kirp: false`; başlık, Short'lar, müzik korunur. Müziği seçerken
sor: konuşmada kısılsın (varsayılan) mı, tamamen sussun mu (`"muzik": {..., "konusmada": "sus"}`; yalnız nefes ve
giriş/bitişte duyulur; sakin müzik için). Yayın taslağına YouTube bölümleri bölüm başlıklarından otomatik girer.
Üretimden sonra `.venv\Scripts\python -m tools.bolumler kesimler <seans>` → `2 - Seçim/kesimler.jpg` (her kesimin
önce/sonra karesi; sıçrama kontrolü).

Short'lar da bölümlerden: bölümün paragraflarından 10–30 sn'lik tek olaylı anı kelime zamanlarıyla seç
(`.arac/*.kelimeler.json`), 2. adımdaki biçimle.

## 2. Short planı (kullanıcının seçimiyle)

Kullanıcı Short yapılacak adayları söyler. Her biri için öner, kullanıcı seçsin:

- **Üst yazı** (`ust_yazi`): 2–3 seçenek. Gecenin konusundan, olayı merak ettiren kısa bir cümle; espri serbest.
  En fazla 3 satır (Anton, büyük harf); uzunsa `plan_dogrula` hata verir. Videonun ilk 3 ve son 2 saniyesinde görünür.
- **Düzen** (`duzen`): `kes` (varsayılan, 9:16 ortadan kırpma, araç ortadaysa), `sigdir` (yatay görüntü tam,
  üstte/altta siyah bant; geniş açılı anlar), `orantili` (ortadan 4:3, bantlı; araç `sigdir`'dan büyük), `kare`
  (ortadan 1:1, bantlı; araç daha da büyük), `takip` (araç kadrajda geziniyorsa; yavaş).
- **Süre**: 30 sn altı ya da 45–60 sn. 30–45 sn "ölü bölge", 60 sn üstü ve 5 sn altı için `uret` uyarı basar.
- **Müzik**: Short'un kendi `muzik`'i planınkini ezer, `null` müziksiz. Künye videoya değil açıklamaya yazılır.

`2 - Seçim/adaylar.json`'dan zamanları alıp `kurgu.json` yaz (biçim: `docs/kurgu-ornegi.json`; varsa önceki
seansların `kurgu.json`'u). Short adları benzersiz olmalı.

## 2b. Komik editler (efektler)

Kanal klasöründe `stil.md` varsa önce onu oku (kanalın tarzı, sıklık, sevilen/sevilmeyen editler). Öneri akışı:

1. Short'a ve derlemeye giren anların kelimelerini (`.arac/*.kelimeler.json`) tara: yanlış söyleyiş, benzetme,
   abartı, şaşırma, küfür, ani olay. Short'larda katalog kelimesi geçen mim ve sesler:
   `.venv\Scripts\python -m tools.mim oner <seans> [--short <ad>]` (katalogda `"kullanma": true` olan önerilmez). Tekrar edilen kelimeler: `.venv\Scripts\python -m tools.efekt tekrarlar <seans>`.
2. `2 - Seçim/edit_listesi.md` yaz: an (kayıt · zaman), edit türü, görsel (konum, giriş, süre), ses (katalog adı),
   nerede (D derleme, S Shorts). Görsel ve sesi kullanıcı sağlar (`gorseller/mim/`, `efektler/katalog.json`); eksikleri sor.
3. Kullanıcı onaylayınca `kurgu.json`'a üst düzey `efektler` listesi (biçim: `docs/kurgu-ornegi.json`):
   - `zaman` kaydın kendi saniyesidir; efekt, o an hangi parçaya düşerse orada (derleme ve Shorts) uygulanır.
     `yalniz: "derleme" | "shorts"` sınırlar.
   - `ses`: katalog adı; `bas`/`sure`/`seviye` katalogu ezer. Mim ve kısa müzik çalarken fon müziği, konuşmalı
     mimde konuşma kısılır. `kapat: true`: ses küfrü kapatır (bip çalmaz, ses kelimeden 0,05 sn önce başlar).
   - `zoom`: `sure` (0,8), `oran` (1,25), `merkez` ([x, y], karenin 0–1 oranı; varsayılan orta). Altyazı büyümez.
   - Araya giren mim: parçada `"mim": "x.mp4"`, video mimde `"mim_kesit": [bas, son]` ile yalnız o saniyeler.
   - `gorsel`: `gorseller/mim/` dosyası; `konum` sag_alt, sol_alt, sag_ust, sol_ust, ust_orta, alt_orta, tam (tam: arka
     plan kararır); `giris` pop, kay, sars, yay (esneyerek oturur), yok; `sure` (2). Dikeyde altyazı bandının üstünde durur.
   - `tekrar`: `kelime`; her söyleyişte büyüyen, renk değiştiren yazı (öncekiler kalır).
   - `donma`: `kelime` (boş olabilir), `sure` (0,7; en çok 2): o anda kare donar, ses susar, ortada tek kelime
     belirir; video `sure` kadar uzar. Punch line anı için, videoda bir-iki kez.
   - Parçaya özel müzik: parçada `"muzik": {"dosya", "bas"?, "seviye"?}` (kanal `muzik/`): o parça boyunca fon
     susar. Drift aralarında aksiyon müziği için.
   - Bulanık geçiş: derleme parçasında `"gecis": "bulanik"` → o parçadan sonraki kesim ~0,35 sn yatay bulanıklıkla
     geçer (süre değişmez). Yalnız sahne/yer değişen kesimlerde, seyrek.
4. Sıklık: Shorts'ta 30 sn'de 2–4 efekt, derlemede dakikada 1–2; aynı ses art arda olmaz (`uret` uyarır).
5. Taslakta (`--short <ad> --taslak`) efekt anlarından kare çıkarıp kontrol et.

Resolve paketinde ses efektleri ayrı iz (A3), görseller sabit kare (V3); zoom, giriş canlandırmaları, bulanık geçiş ve
donma pakete girmez (OKU.md).

## 3. Altyazı düzeltme

```powershell
.venv\Scripts\python -m tools.altyazi_duzelt disa <seans>          # seans/altyazi_duzelt.txt
```

Kullanıcı metni düzeltir, "altyazı tamam" der:

```powershell
.venv\Scripts\python -m tools.altyazi_duzelt ice <seans>           # .arac/duzeltme.json'a işler
```

## 4. Taslak → son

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

## 4b. İngilizce altyazı (.srt)

Son üretim her Short'un klasörüne `<ad>.tr.srt` ve seansa `altyazi_en.txt` şablonunu yazar. Şablondaki her `EN:`
satırını Claude doldurur (kısa, konuşma dili; argoya argo karşılık, küfür yıldızlı kalır; araç ve parça adları
çevrilmez). Sonra:

```powershell
.venv\Scripts\python -m tools.altyazi_srt ice <seans>             # 3 - Yükle/Shorts/<ad>/<ad>.en.srt
```

Kullanıcı `.srt`'leri YouTube'da Short'a altyazı olarak yükler (Türkçe ve İngilizce).

Son çıktılar yükleme düzeninde: `3 - Yükle/Uzun video/` (video + `kapak.jpg`), `3 - Yükle/Shorts/<ad>/` (video +
`kapak.jpg`), `3 - Yükle/yayın metinleri.md`. Seans düzeninin tamamı: `tools/yollar.py`.

## 5. Derleme (isteğe bağlı)

```powershell
.venv\Scripts\python -m tools.akis uret <seans> [--sadece derleme|shorts]
```

Derleme (4K), Shorts, `4 - Resolve/` paketi (FCPXML + sesler + altyazı + OKU.md), kapaklar ve
`3 - Yükle/yayın metinleri.md`. Hızlı kontrol: `.venv\Scripts\python -m tools.kurgu <seans> --onizleme` (720p derleme).
Bitince süreleri `.arac/sureler.json`'dan kısaca bildir.

## Kapak seçenekleri (`kurgu.json`)

Kapak otomatik üretilir; gerekirse elle:

- `kapak_kare`: `{"video", "zaman"}`; yalnız derleme. Otomatik seçim yanlış kareyi bulursa.
- `kapak_mim`: `{"dosya": "x.png"}` ya da `{"dosya": "x.mp4", "zaman": 2.5}`; kapağa küçük mim. Derleme ve Short.
- `kapak_dosya`: seans klasörüne göre yol (ör. `"2 - Seçim/kapak/x.jpg"`); hazır kapak aynen kullanılır, yeniden
  üretimde ezilmez. Derleme ve Short.

## Kanal yazı stili

`kanal.json` → `"yazi": {"ust": {"font": "Anton-Regular.ttf"}, "alt": {"font": "Inter[opsz,wght].ttf", "wght": 500,
"opsz": 20}}`, fontlar kanal klasörünün `fontlar/` altında. Yoksa eski görünüm (Arial). Ayrıntı: `tools/stil.py`.

## Yapma

- Kodu değiştirmedikçe test çalıştırma; skill/plan/brainstorm zinciri başlatma.
- Kullanıcı istemedikçe tam üretim (`uret <seans>`) yapma; tek Short için `--short`.
- YouTube'a yükleme, silme: kullanıcının işi.

# Kurgu planı (`kurgu.json`)

Seans klasöründeki `kurgu.json`, uzun videonun ve Short'ların tek kaynağıdır. Üretim (`tools.akis uret`,
`tools.kurgu`), Resolve paketi, kapaklar ve yayın metinleri hep bu dosyadan okur. Tam bir örnek:
[`kurgu-ornegi.json`](kurgu-ornegi.json). Üretimden önce `tools/plan.py` (`plan_dogrula`) dosyayı denetler; hata
varsa hiçbir şey kodlanmaz. Süre uyarıları (Short 5 sn altı, 30–45 sn arası, 60 sn üstü) üretimi durdurmaz.

Zamanlar kaydın kendi saniyesidir (`1 - Kayıtlar/` altındaki dosyanın başından). Dosya adları: kayıtlar
`1 - Kayıtlar/`'a, mimler kanalın `malzeme/mim/`'ine, müzikler kanalın `malzeme/muzik/`'ine, sesler `malzeme/ses/`'ine göredir.

## Üst düzey

| Alan | Tür | Varsayılan | Anlamı |
|---|---|---|---|
| `baslik` | metin | zorunlu | Uzun videonun adı; dosya adı ve başlık kartı buradan |
| `derleme` | parça listesi | `[]` | Uzun videonun parçaları, sırasıyla. Boşsa uzun video üretilmez |
| `shorts` | Short listesi | `[]` | Bkz. [Short](#short) |
| `efektler` | efekt listesi | `[]` | Bkz. [Efektler](#efektler); derlemede de Short'ta da kaydın zamanına göre yerleşir |
| `muzik` | müzik | yok | Uzun videonun fon müziği; Short'lar kendi `muzik`'i yoksa bunu kullanır. Bkz. [Müzik](#müzik) |
| `giris`, `bitis` | bool | `true` | Kanal girişi (2 sn) / bitişi |
| `baslik_karti` | bool | `true` | `false`: ilk parçada başlık yazısı çıkmaz |
| `olu_kirp` | bool | `true` | Parçaların başındaki/sonundaki konuşmasız, durgun kenarları kırpar (kenar başına en çok birkaç sn) |
| `kapak` | metin listesi | başlıktan | Video kapağının satırları, ör. `["PİST", "GECESİ #2"]` |
| `kapak_kare` | `{"video", "zaman"}` | otomatik | Kapak karesi elle; yalnız uzun video |
| `kapak_mim` | `{"dosya", "zaman"?}` | yok | Kapağa küçük mim; video mimde `zaman` kareyi seçer |
| `kapak_dosya` | yol | yok | Seans klasörüne göre hazır kapak (ör. `"2 - Seçim/kapak/x.jpg"`); aynen kullanılır |

## Parça

`derleme` ve Short `parcalar` listelerinin öğesi.

| Alan | Tür | Varsayılan | Anlamı |
|---|---|---|---|
| `video` | metin | zorunlu | Kayıt dosyasının adı |
| `bas`, `sure` | sn | zorunlu | Kayıttaki başlangıç ve uzunluk; kaydın sonunu aşamaz |
| `yavas` | bool | `false` | Yarı hızda ağır çekim (çizelgede iki kat sürer); bir videoda en çok 2 |
| `altyazi` | `true` / `0` / `1` / `false` | Short'ta `true`, uzun videoda `false` | `true` iki iz (oyun + mikrofon), `0`/`1` yalnız o iz, `false` altyazı yok |
| `mim` | dosya | yok | Parçadan sonra araya giren mim (görsel 1,5 sn; video kendi süresi) |
| `mim_kesit` | `[bas, son]` | tamamı | Video mimin yalnız bu kesiti |
| `gecis` | `kes` / `bulanik` | `kes` | Parçadan sonraki geçiş |
| `muzik` | dosya ya da `{"dosya", "bas"?, "seviye"?}` | yok | Parçaya özel şarkı: fon susar, şarkı `bas` sn'den çalar |
| `bolum` | sayı | yok | Konuşma bölümünün numarası (`tools.bolumler` yazar); YouTube bölüm listesi buradan |

## Short

| Alan | Tür | Varsayılan | Anlamı |
|---|---|---|---|
| `ad` | metin | zorunlu | Benzersiz; klasör ve dosya adı |
| `parcalar` | parça listesi | zorunlu | Bkz. [Parça](#parça) |
| `baslik` | metin | `ad` | Başlık kartı (üst yazı yoksa) ve yayın metni |
| `ust_yazi` | metin | yok | Üstteki yazı; başta ve sonda görünür, en çok 3 satır. Varken başlık kartı çıkmaz |
| `duzen` | `kes` / `sigdir` / `orantili` / `kare` / `takip` | `kes` | Dikey kadraj: ortadan kes, bantlı sığdır, orantılı, kare, arabayı takip et |
| `muzik` | müzik ya da `null` | planınki | Short'un kendi müziği; `null` müziksiz |
| `dongu` | bool | kanal ayarı | Son kareye benzeyen başlangıca kaydırarak döngüyü yumuşatır |
| `kapak`, `kapak_mim`, `kapak_dosya` | | | Üst düzeydekilerle aynı, Short kapağı için |

## Müzik

| Alan | Tür | Varsayılan | Anlamı |
|---|---|---|---|
| `dosya` | dosya | zorunlu | Kanalın `malzeme/muzik/` klasörüne göre |
| `alti_db` | dB | `-9` | Müziğin, oyun ve konuşma ortalamasının ne kadar altında duracağı |
| `kunye` | metin | yok | Videoda görünmez; yayın taslağında açıklamaya girer |
| `konusmada` | `sus` | kısılır | `sus` ve bölümlü videoda müzik bölümler boyunca susar, yalnız aralarda duyulur |

## Efektler

Her efektin ortak alanları: `video` (kayıt), `zaman` (kayıttaki sn), `tur`. İsteğe bağlı `yalniz`: `derleme` ya da
`shorts` (yoksa ikisinde de). Efekt, zamanı bir parçanın içine düşen her çıktıda uygulanır.

| `tur` | Alanlar | Anlamı |
|---|---|---|
| `ses` | `ses` (katalog adı) ya da `dosya`; `bas`, `sure`, `seviye`; `kapat` | Ses efekti. `kapat: true`: sesi bir küfrü kapatır, o kelimenin bipi çalmaz |
| `zoom` | `sure` (0,8), `oran` (1,25), `merkez` `[x, y]` (0–1) | Yakınlaşma |
| `gorsel` | `dosya`, `konum`, `giris`, `sure` (2) | Zamanlı görsel. `konum`: `sag_alt`, `sol_alt`, `sag_ust`, `sol_ust`, `ust_orta`, `alt_orta`, `tam`; `giris`: `pop`, `kay`, `sars`, `yay`, `yok` |
| `tekrar` | `kelime` | Transkriptte art arda tekrar edilen kelimeye büyüyen yazı |
| `donma` | `kelime`, `sure` (0,7; en çok 2) | Kare donar, ses susar, tek kelime yazılır; video bu kadar uzar |

Ses kataloğu (`malzeme/ses/katalog.json`) ve mim kataloğu (`malzeme/mim/katalog.json`) biçimi: `ornek/kanal/`.
Konuşmada geçen kelimeye göre öneri: `python -m tools.mim oner <seans> [--short AD | --uzun]`.

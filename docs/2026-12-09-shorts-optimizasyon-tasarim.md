# Shorts optimizasyonu: tasarım

Tarih: 2026-12-09. Durum: onaylandı (2026-12-09).

## Neden

2026-12-08 gecesi seansında dört Short'u üç kez baştan üretmek ~40 dakika sürdü; her düzeltme (taşan başlık,
satır aralığı) 13 dakikalık tam üretim istedi. Ölçüm (`kem_goz`, 23 sn Short → 89 sn üretim, ~4× gerçek süre):

| Adım | Süre | Pay |
|---|---|---|
| `kare_kadrajla` (numpy kesme + ölçekleme, kare kare) | 38 sn | %43 |
| Kaynak okuma + dikey ham kodlama (`dikey_ham_uret` geri kalanı) | 17 sn | %19 |
| `takip_et` (YOLO + ByteTrack, her parça) | 14 sn | %16 |
| Müzik + künye son geçişi | 14 sn | %16 |
| Altyazı + başlık parça geçişi | 8 sn | %9 |

Aynı gece 16 parçada araç merkezi, sabit orta 9:16 kesimin dışına hiç çıkmadı (en büyük sapma, kesim
yarı genişliğinin %81'i). Transkriptin 34,6 dk sürmesi araçtan değil: aynı ses şimdi 3 dakikada çözüldü; hazırla
sırasında GPU %100 ve 7,5 GB doluydu (büyük ihtimalle oyun açıktı).

Kanal yönü de değişti (kullanıcı kararı, 2026-12-09): **Shorts öncelikli**. Örnek kanallar (Hawk Pawk, Kujees,
Derrion Bass, Smq lul, ARMY REMON, Ahmet Can Kaba, Efe Erdoğan, Simulator Adventures, Lacopaxd) incelendi:
popüler Shorts 7–30 sn, tek olay, ilk karede olay başlamış, giriş/logo yok; başlık iddia ya da soru, sonda oyun
hashtag'leri. Görüntü düzeni ikiye ayrılıyor: çoğu tam dikey kesim (araç ekranı doldurur), Hawk Pawk ve ARMY REMON
yatay görüntüyü kırpmadan siyah bantla sığdırıyor ve üst bantta video boyunca kalan büyük yazı kullanıyor.

## Hedefler (Aşama 1)

1. **Düzeltme döngüsü:** yalnız yazı değişen tek bir Short'un taslağı ≤ 30 sn'de, 20 sn'lik bir Short'un son
   kalitesi ≤ 60 sn'de görülebilsin (RTX 3070, `kes`/`sigdir` düzeni).
2. **Hata üretimden önce yakalansın:** yazı sığmaması, ses izinde konuşma olmaması, GPU'nun meşgul olması.
3. **Yeni Short biçimi:** iki düzen (`kes`, `sigdir`) + video boyunca kalan üst yazı; fragman/yavaş giriş yok.
4. **Kalite tavizsiz:** son çıktı 1080×1920, kaynak kare hızı (60 fps), H.264, Google önerisi ~15 Mbps (60 fps
   1080p) ya da üstü; ses −14 LUFS (bugünkü `ses_normalle`).
5. **Kısa, tek olaylı aday:** akış Shorts için 7–20 sn'lik anları öne alsın.

## Hedef dışı

- Parça önbelleği (yaklaşım A). `kes`/`sigdir` takip ve kare kare işlem gerektirmediği için gereksiz kalıyor;
  ölçüm sonrası gerekirse ayrı iş.
- Derleme akışını değiştirmek: derleme bugünkü gibi kalır (yalnız gece çok iyiyse üretilir; bu bir kullanım
  kararı, kod değişikliği değil).
- YouTube'a otomatik yükleme, Analytics API.
- Transkript hızlandırma (gerek yok; yalnız GPU meşgul uyarısı eklenir).

## Kaçınılacaklar (iş "çalışsa bile" başarısızlık sayılır)

- Son çıktının kalitesinin düşmesi (çözünürlük, bit hızı, kare hızı) — taslak hızlıdır, son çıktı değil.
- Mevcut `kurgu.json` dosyalarının kırılması: derleme ve `duzen` belirtmeyen eski Shorts planları hata vermeden
  üretilmeli.
- Yazının YouTube arayüzünün altına girmesi: üst yazı ve künye kanal ızgarasındaki görünen bantta
  (`KISA_GORUNUR = (150, 1770)`) ve sağdaki beğen/yorum düğmelerinden uzakta kalmalı.
- Uydurma espriyi kullanıcıya sormadan basmak: espri yazısı serbest ama önerilir, kullanıcı seçer.

## Yaklaşımlar

| | Yaklaşım | Kazanç | Bedel | Karar |
|---|---|---|---|---|
| A | Parça/takip önbelleği | 2. üretimden itibaren saniyeler | Geçersizleme kuralları; eski parçayı yanlışlıkla kullanma riski | Hayır (şimdilik) |
| B | Tek Short (`--short`) + taslak + kontrol sayfası | Döngü kısalır, hata erken görülür | Az | **Evet** |
| C | Kare kare işlemi ffmpeg'e taşıma / takipsiz düzen | İlk üretim de hızlanır | Takipli düzen kalırsa yavaş kalır | **Evet, takipsiz düzenlerle** |

Kullanıcı "önce ölç" dedi; ölçüm ve örnek kanal incelemesi B + takipsiz düzenleri (C'nin ucuz hali) gösterdi.
Kullanıcı yönü onayladı.

## Tasarım (Aşama 1)

### 1. Komut satırı

- `python -m tools.akis uret <seans> --sadece shorts [--short <ad>]... [--taslak]`
  - `--short` tekrarlanabilir; verilmezse tüm Shorts. Bilinmeyen ad → anlaşılır hata, hiçbir şey üretilmez.
  - `--taslak`: 540×960, 30 fps, hızlı kodlama (ör. x264 `veryfast`/`ultrafast`, CRF ~28) ve hızlı tek geçişli
    ses (loudnorm ölçümü yok). Çıktı `cikti/taslak/short_<ad>.mp4`; son çıktıların üstüne yazmaz.
  - Kapaklar ve `yayin_taslak.md` taslakta üretilmez (ya da `--short` ile yalnız seçilen Short'un kapağı;
    karar: oluşturucunun, tutarlı olsun).
- `tools.kurgu` modülünün `__main__`'i de aynı seçenekleri alır (akış bunu çağırıyor).

### 2. Kontrol sayfası

Her Short üretiminde (taslak ve son) `cikti/kontrol/short_<ad>.jpg`: kapak + ilk kare (üst yazı görünür) +
her parçanın orta karesi + son kare, etiketli tek ızgara. Claude bu dosyaya bakarak doğrular; kullanıcıya
gerekirse gösterilir. Konsol çıktısında yolu yazılır.

### 3. Üretim öncesi kontroller

`plan_dogrula` genişler; ihlalde **hiçbir şey üretilmeden** anlaşılır mesajla durur (uyarılar durmaz, yazılır):

- Hata: Short adları benzersiz; `duzen` geçerli değer; parça videoları ve müzikler var (bugünkü).
- Hata: üst yazı, sarıldıktan sonra en fazla 3 satıra sığmıyor (uzun yazı).
- Uyarı: Short toplam süresi 30–45 sn arasında ("ölü bölge": bitirme oranı ve gelir düşük), > 60 sn ya da < 5 sn.
- Müzik Short başına isteğe bağlıdır; `"muzik": null` o Short'u müziksiz yapar (planın genel müziğini ezer).
  Konuşma ve oyun sesi güçlüyse müziksiz Short önerilir (lisanslı müzik Shorts gelir payını düşürür).
- Üst yazı ve (derlemedeki) künye, başlık gibi sarılır (`baslik_sar`'ın genel hali); taşma imkânsız hale gelir.

`hazirla` başında ve transkriptten sonra:

- Uyarı: GPU kullanımı yüksek (ör. `nvidia-smi` kullanım > %50 ya da başka süreç belleği tutuyor) → "oyun açık
  olabilir; transkript çok yavaşlar". `nvidia-smi` yoksa sessizce atla.
- Uyarı: iz0 (oyun/Discord) transkriptinde 0 kelime ama iz1'de konuşma var → "Discord sesi kayda girmemiş
  olabilir; NVIDIA/Discord ses ayarlarını kontrol et".

### 4. Short düzenleri

Short düzeyinde `"duzen"` anahtarı:

- `"kes"` (**varsayılan**): sabit orta 9:16 kesim (HUD için `ust_kirp` uygulanır) → 1080×1920. Takip yok,
  tamamen ffmpeg filtresi (crop + scale), Python'da kare işlemi yok.
- `"sigdir"`: yatay görüntü kırpılmadan 1080 genişliğe ölçeklenir, siyah zemine yerleştirilir. Görüntü dikeyde
  ortanın biraz üstünde; üst bant üst yazıya, alt bant YouTube arayüzüne kalır. Tamamen ffmpeg (scale + pad).
- `"takip"`: bugünkü davranış (YOLO takip + `dikey_ham_uret`). Geriye uyum ve gerektiğinde.

Varsayılanın `kes` olması eski planların çıktısını değiştirir (takip yerine sabit orta); bilinçli karar,
ölçüm verisine dayanır. Eski davranış için plan `"duzen": "takip"` der.

### 5. Üst yazı

Short düzeyinde `"ust_yazi": "..."`: videonun ilk karesinden sonuna kadar görünür, büyük, kalın, beyaz, kalın
siyah çerçeveli; ortalanmış; sarılır (en fazla 3 satır); görünen bantta ve sağ kenardaki düğmelerden uzakta.
`sigdir`'de üst bantta, `kes`'te görüntünün üstünde çerçeveyle okunur. `baslik` (2,8 sn beliren başlık) geriye uyum
için kalır; `ust_yazi` varsa başlık kartı gösterilmez. Kapak yazısı belirtilmemişse üst yazıdan türetilir.

### 6. Fragman ve giriş

Shorts'ta `fragman` varsayılanı `false` olur (kanca ilk karede olaydır). Plan açıkça `true` derse bugünkü gibi.
Shorts'a kanal girişi/bitişi eklenmez (bugün de eklenmiyor).

### 7. Kalite

Son çıktı: 1080×1920, kaynak kare hızı, H.264 High, ortalama ~20 Mbps (bugünkü `kodlayici("dikey")` 8,6 Mbps;
yükseltilir, ayrıntı "netleşenler" 3), AAC 48 kHz 320 kbps, −14 LUFS. Kalite, kanalın öne çıkacağı nokta olarak
görülür. Ara dosyalar gereksiz yere
yeniden kodlanmaz (parça → birleştirme → son geçiş zincirinde kayıpsız ya da tek kayıplı adım hedeflenir;
ayrıntı oluşturucunun).

### 8. Aday seçimi ve akış (skill)

- `onizleme/adaylar.md`'ye Short uygunluğu: tek olaylı, 7–20 sn'lik pencere önerisi (temas adayları bugün 4 sn;
  Short penceresi olayın ~3 sn öncesinden ~5 sn sonrasına genişletilir). Ayrıntı oluşturucunun.
- `yeni-video` skill'i güncellenir: hazırla → uyarıları kullanıcıya bildir → Claude her Short adayı için 2–3
  üst yazı önerisi (espri serbest) ve düzen önerisi sunar → kullanıcı seçer → `kurgu.json` → `--taslak` →
  Claude kontrol sayfasına bakar → kullanıcı onayı → son üretim yalnız gereken Shorts için (`--short`).
- Mim/efekt: orta düzey, videoya göre (mevcut `mim` ve tetik katmanları); Aşama 1'de yeni efekt yok.

### 9. Kanal stili (eklendi, kullanıcı kararı 2026-12-09)

Kullanıcı: "kalitemizle kitle toplamak"; "minimal ve ince… modern ve tasarım ilkelerine uyan iOS tarzı". Seçim
(`docs/stil_karsilastirma.jpg`, sol pano): Inter (OFL; SF Pro'nun lisansı video için uygun değil), üst yazı
SemiBold, altyazı Medium; kalın siyah kontur yerine buzlu cam kutu (arka görüntü bulanık, koyu ton, yuvarlak
köşe); altyazıda sarı vurgu yerine konuşulan kelime tam beyaz, diğerleri %60 beyaz. Stil tek yerden tanımlanır;
üst yazı, başlık, altyazı, kapak ve sayaç buradan beslenir. Fontlar kanal klasöründe (`KursatDD/fontlar/`).

## Yol haritası (kullanıcı onayı 2026-12-09: "önerdiğin sırayla")

Her aşama kendi kısa tasarımı ve planıyla, bir önceki bitince başlar.

### Aşama 1.5: imza ve an seçimi

- **Geçişler ve efektler:** aynı iOS diliyle kısa, yumuşak, amaçlı hareket: yaylı giriş, hafif bulanık geçiş, vuruşa
  oturan zoom, olay anında kısa donma + tek kelime. Espri abartılı efektten değil, yazıdan ve zamanlamadan gelir.
  Seçenekler kullanıcıya örnek kliplerle gösterilir.
- **G923 direksiyon/pedal göstergesi (kanal imzası):** oyun sırasında çalışan küçük bir kaydedici direksiyon açısı,
  gaz, fren ve el frenini zaman damgasıyla yazar; seans hazırlanırken kayıtlarla saat üzerinden eşlenir. Videoda
  Dynamic Island benzeri minimal hap: ince direksiyon çizgisi + iki ince pedal çubuğu. Tasarımda netleşecek: kaydedici
  nasıl başlar (elle / otomatik), video ile saat kayması nasıl düzeltilir, Short başına aç/kapat.
- **Gülme ve heyecan tespiti:** ses izinde kahkaha, ani tepki ve ses sıçramaları aranır; adaylar "olay var" anlarına
  göre sıralanır.

### Aşama 1.6: hız ve erişim

- **Sabah hazır Short'lar:** hazırla sonunda en iyi 3 aday için taslak Short + üst yazı önerisi + kontrol sayfası.
- **Döngü noktası:** son kareye en benzer başlangıç karesi bulunur, Short ona göre kesilir (yeniden izleme).
- **İngilizce altyazı izi:** transkriptten Türkçe ve İngilizce `.srt`; kullanıcı yüklerken ekler.

### Sonra: kanal kararları

- **Seriler:** "Tandem günlüğü #N", "Haftanın kazası", "1 araç 3 ayar"; kapak ve üst yazıda tutarlı seri etiketi.
- **Ne tuttu raporu:** YouTube Studio CSV dışa aktarımından format/uzunluk/üst yazı tarzına göre "izlendi" oranı.

### Bekleyen fikirler (seçilmedi, ileride)

Hız/drift açısı göstergesi (HUD'dan OCR + açı tahmini), kanal ses kimliği, Discord'un ayrı iz olarak kaydı.

## Aşama 2 (içerik şablonları; ayrıntı sırası gelince)

Kullanıcının istediği içerik türleri: bilgi/liste, karşılaştırma/grafik, ayar/nasıl yapılır, deneme/challenge,
araç inceleme/sohbet. Gerekecek araç parçaları: sıra sayacı ve bilgi kartı (1/5…), ikiye bölünmüş karşılaştırma
düzeni (üst/alt), madde madde yazı kartı, soru (kalıcı) + sonda cevap kartı, kayıt öncesi "çekim listesi"
(`docs/kayit-rehberi.md`'ye ek).

Kullanıcının Logitech G923 direksiyon seti var. Örneklerdeki "How to drift with G29 in CarX?" (244 B) türü için:
direksiyon/pedal ayar rehberi Shorts'u (ayar ekranı + madde kartları) ve üst-alt bölünmüş düzende el/pedal
kamerası (telefonla çekilen ikinci kaynak; iki kaynağın ses dalgasıyla eşitlenmesi) ya da ekranda direksiyon
açısı/pedal göstergesi. Hangisinin yapılacağı Aşama 2'de kullanıcıyla netleşir (kamera var mı, oyun girdi
göstergesi kaydedilebiliyor mu).

## Aşama 3 (yayın)

Short başına başlık (iddia/soru, üst yazıyla uyumlu), oyun hashtag'leri, kısa açıklama ve müzik künyesi
`yayin_taslak.md`'de (künye Aşama 1'de de açıklamaya eklenir);
YouTube Studio'daki "İzlendi / Kaydırıldı" oranını format başına not etmek için seans klasöründe basit bir takip
dosyası (elle doldurulur).

Yayın kontrolleri (claude-youtube kaynağıyla eklendi):
- Başlık 4–6 kelime, ≤ 40 karakter, anahtar kelime başta; aşarsa uyarı.
- Açıklamada 3–5 hashtag (başlıkta değil); ilk 125 karakter önizlemede görünür, en önemli cümle orada.
- Kapak yalnız kanal sayfası ve aramada görünür; akışta ilk kare kapaktır (üst yazı ilk karede olduğu için karşılanıyor).
- Zamanlanmış yayın önerisi: bir seansın Short'ları günlere yayılır (ör. her gün bir tane, akşam 19–22 arası);
  `yayin_taslak.md` sıra ve gün önerir, kullanıcı YouTube Studio'da zamanlar. Gerekçe: Shorts ~28–30 gün sonra
  öne çıkarılmayı bırakır ve düzenlilik ödüllendirilir; "seans oldukça" kuralı bozulmaz.

## Dış kaynak: claude-youtube (incelendi 2026-12-09)

[agricidaniel/claude-youtube](https://github.com/agricidaniel/claude-youtube) (MIT) — üçüncü taraf derlemesi,
resmi YouTube verisi değil. Alınanlar: Shorts sinyal sırası (bitirme oranı ≥ %70, tekrar izleme, izlendi/kaydırıldı
≥ %75; Shorts'ta CTR neredeyse önemsiz), süre zirveleri (~13 sn ve 50–60 sn; 30–45 sn ölü bölge), lisanslı müziğin
gelir payını düşürmesi (tek parça → %50), başlık/hashtag/açıklama ölçüleri, 28–30 günlük tazelik penceresi, seri
formatlarının önemi. Alınmayanlar: günde 1–3 Short ve "üretim kalitesi yerine hacim" (kanalın kalite hedefiyle
çelişir), klişe başlık kalıpları. Skill kurulmadı. "Ne tuttu raporu" için ileride YouTube Analytics API (OAuth,
kullanıcının Google Cloud projesi) CSV'ye seçenek olarak değerlendirilecek; izlendi/kaydırıldı metriğinin API'de
olup olmadığı doğrulanmadı. Pixabay müziğinin gelir payı kuralına girip girmediği doğrulanmadı.

## Yapıcı kontrolünden sonra netleşenler (Claude kararı, kullanıcı onayına tabi)

1. **Üst bölgedeki çakışma:** Shorts videosuna müzik künyesi yazılmaz (kullanıcı kararı); künye Short'un
   açıklama taslağına eklenir (`yayin_taslak.md`). Derlemede künye bugünkü gibi kalır. Tetik görselleri/sayaçlar
   üst yazının kapladığı alanın altından başlar. `sigdir`'de altyazı ve tetikler görüntünün altındaki siyah banda değil,
   görüntünün alt kısmına yerleşir (bugünkü dikey altyazı yerleşimi görüntüye göre hesaplanır).
2. **Hız hedeflerinin ölçüldüğü durum:** tek olaylı, 1–2 parçalı, müzikli, ~20 sn'lik Short (`kes` ve `sigdir`).
   5 parçalı 60 sn'lik Short'lar için hedef yok; yalnız bugünkünden belirgin hızlı olmalı.
3. **Bit hızı (kullanıcı: "kalite iyi olsun, bizi öne çıkarır"):** son çıktı Google önerisinin (15 Mbps) üstünde,
   ortalama ~20 Mbps hedefli VBR, tepe ~30 Mbps; hem NVENC (yüksek kalite ön ayarı) hem x264 yedeğinde (x264:
   > Ölçüm sonrası karar (kullanıcı, 2026-12-09): kalite hedefi `cq 18` belirleyici, gerçek ortalama ~30 Mbps (tavan). Kalite önceliğiyle bu kabul edildi.
   CRF 16, `preset slow` ya da daha iyisi, `maxrate`/`bufsize`). Kalite için son üretimin birkaç saniye uzaması
   kabul; hız hedefi taslak içindir. Ara adımlarda kayıp birikmez (yalnız tek kayıplı son kodlama hedeflenir).
4. **Tek olay zorlaması yok:** çok parçalı Short normal kabul edilir. Süre uyarıları (claude-youtube kaynağıyla
   güncellendi, aşağıya bak): 30–45 sn arası "ölü bölge"; > 60 sn; < 5 sn. 7–20 sn ve 50–60 sn uyarısız.
5. **`sigdir`'de HUD:** `ust_kirp` `sigdir`'de de uygulanır (oyunun üst HUD şeridi görünmez); "kırpılmadan" yatay
   kadrajın yanlardan kesilmemesi anlamındadır.

## Oluşturucuya bırakılanlar

Taslak kodlama ayarlarının tam değerleri, kontrol sayfası yerleşimi, `sigdir`'de görüntünün tam dikey konumu ve
üst yazı puntosu (görünen bant ve 3 satır kısıtı içinde), Short penceresi genişletme kuralının ayrıntısı, ara
dosya biçimleri. Her biri plan dosyasının Kararlar bölümüne yazılır.

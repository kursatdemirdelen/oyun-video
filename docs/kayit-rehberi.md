# Kayıt rehberi

Kayıtlarından eğlenceli derleme ve Shorts çıkarabilmek için çekimden önce ve çekim sırasında yapılacaklar.

## Bir kerelik ayarlar

- **Kalite:** 1440p ya da 1080p, 60 fps. Kurgu 2560x1440 çıktı verir; daha düşük kayıt büyütülür.
- **Performans göstergesini kapat.** FPS/CPU/GPU yazısı (NVIDIA istatistik katmanı, Afterburner vb.) görüntüye girer.
  Kapatamıyorsan `kanal.json`'da oyunun `ust_kirp` değeriyle üst ve alttan o kadar piksel kırpılır.
- **Oyun HUD'unu kapat.** Skorun ve göstergelerin görünmesini istediğin anlar hariç; temiz görüntü derlemede ve
  Shorts'ta daha iyi durur.
- **Kamera değiştirme tuşu:** kolay ulaşılan bir tuşa ata.

## Mikrofon: tek iz mi, ayrı iz mi?

Mikrofon sesi ayrı bir ses izinde kaydedilirse konuştuğun anlar daha iyi bulunur, sesin temizlenip yükseltilir ve
altyazı daha doğru olur. Tek iz de çalışır; o zaman her şey tek karışık ses olarak işlenir.

`kanal.json`'da:

- `"kayit": {"mikrofon_izi": 1}`: iz 0 = oyun + sohbet (Discord vb.), iz 1 = mikrofon.
- `"kayit": {"mikrofon_izi": null}`: tek karışık iz.

Bir kaydın kaç ses izi olduğunu görmek için:

```powershell
.venv\Scripts\python -m tools.seans --incele "<kayıt dosyası>"
```

### NVIDIA (GeForce Experience / NVIDIA App)

- Ayarlar → Ses (Audio): mikrofon için **ayrı iz** (separate track) seçeneğini aç. Sohbet sesi oyun sesiyle aynı
  ize girer; bu normal.
- `kanal.json`: `"program": "nvidia"`. Kayıt adındaki tarih (`2026.12.06 - 21.14.03`) otomatik okunur.
- Anlık tekrar kısayolu genelde **Alt+F10**, ekran görüntüsü **Alt+F1**.

### OBS

- Ayarlar → Çıktı → Kayıt: biçim **mkv** ya da **mp4**; ses izleri **1** ve **2**'yi işaretle.
- Ses Karıştırıcı → ⚙ Gelişmiş Ses Özellikleri: masaüstü sesini (oyun + sohbet) yalnız **iz 1**'e, mikrofonu yalnız
  **iz 2**'ye ver. (OBS izleri 1'den sayar; araçlar 0'dan: OBS iz 1 = iz 0, OBS iz 2 = iz 1.)
- Bu ayar yapılmazsa OBS tek karışık iz kaydeder: `"mikrofon_izi": null` kullan.
- `kanal.json`: `"program": "obs"`. OBS'nin varsayılan dosya adı (`2026-12-06 21-14-03.mkv`) okunur; adı değiştirdiysen
  `"kayit": {"zaman_deseni": "..."}` ile kendi desenini ver (Python `strptime` biçimi).
- Anlık tekrar için Replay Buffer'ı aç ve bir kısayol ata.

## Çekim sırasında

- **Güzel ya da komik bir andan hemen sonra anlık tekrar kısayoluna bas.** Uzun kayıtlar da olur, ama anlık tekrar en
  iyi anları kaçırmamanı sağlar.
- **Açıyı değiştir.** Farklı kamera açıları arasında geçiş yap; tek açı çabuk sıkar.
- **Tekrar kamerası:** iyi bir andan sonra aynı anı oyunun tekrar/sinematik kamerasıyla bir kez daha kaydet.
- **Konuşmaktan çekinme.** Gerçek tepkiler ve espriler videonun en eğlenceli kısmı. Küfürler herkese açık sürümde bip
  ile kapatılır (`sozluk/sansur.txt`).

## Ekran görüntüsü (video kapağı için)

Kapak, çekimde aldığın ekran görüntüsünden çıkar; görüntü yoksa videodan en keskin kare seçilir.

- NVIDIA görüntüleri kayıtlarla birlikte seansa taşınır. Steam (**F12**) görüntüleri, oyun profiline `steam` bilgisi
  eklendiyse kayıt saatlerine göre kopyalanır.
- **İyi kare:** ana nesne (araba, karakter) büyük ve net, ekranın üst kısmı boş; kapak yazısı oraya gelir.
  Seans başına 3–5 görüntü yeter.

## Seans başına tema

Her seansta tek bir tema ya da konsept seç: bir yarışma ("kim daha yakın"), bir meydan okuma, haftanın en komik
anları ya da sabit adlı seri bölümler ("Pist Gecesi #2").

## Arkadaşlarına haber ver

Herkese açık videolarda sohbet seslerini kullanacaksın. Arkadaşlarının bundan haberi ve onayı olsun.

## Seansı başlatma

Çekim bitince Claude Code'a "yeni seans: <ad>" demen yeterli. Arka planda şu komut çalışır; kayıtları oyunun kayıt
klasöründen kanal klasörünün `seanslar/` altına taşır ve aday önizlemelerini hazırlar:

```powershell
.venv\Scripts\python -m tools.akis hazirla "<ad>"
```

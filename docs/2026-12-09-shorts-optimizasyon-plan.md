# Shorts optimizasyonu (Aşama 1) Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tek Short'un saniyeler içinde taslağı ve tavizsiz son kalitesi; takipsiz iki dikey düzen (`kes`, `sigdir`), video boyunca kalan üst yazı ve üretimden önce yakalanan hatalar.

**Architecture:** `tools/kurgu.py` Short üretimi düzene göre ffmpeg filtresiyle kadrajlar (takip yalnız `duzen: takip`); ara parçalar kayıpsız, video tek kez son kodlamada sıkıştırılır. `uret()` Short seçimi ve taslak kipini alır; yeni `tools/kontrol.py` kontrol sayfası çizer; `tools/akis.py` hazırla uyarılarını ve yeni seçenekleri taşır.

**Tech Stack:** Python 3, ffmpeg (imageio_ffmpeg, 9.x; `drawtext text_align` var), PIL, pytest; NVENC varsa h264_nvenc, yoksa libx264.

**Spec:** `docs/2026-12-09-shorts-optimizasyon-tasarim.md` (onaylı).

## Global Constraints

- Son Short: 1080×1920, kaynak kare hızı (60 fps), H.264 High, ortalama ~20 Mbps, tepe ~30 Mbps; AAC 48 kHz 320 kbps; −14 LUFS.
- Ara adımlarda kayıp birikmez: video yalnız son kodlamada kayıplı sıkıştırılır.
- Taslak: 540×960, 30 fps, hızlı kodlama; `cikti/taslak/` altına yazar, son çıktının üstüne yazmaz.
- Yalnız yazı değişen ~20 sn'lik tek olaylı Short: taslak ≤ 30 sn, son ≤ 60 sn (RTX 3070, `kes`/`sigdir`).
- `duzen` yoksa `"kes"`; eski planlar (derleme, `duzen`siz Shorts) hata vermeden üretilir.
- Shorts videosuna müzik künyesi yazılmaz; künye `yayin_taslak.md`'deki Short açıklamasına girer. Derlemede künye kalır.
- Shorts'ta `fragman` varsayılanı `false`.
- Yazılar `KISA_GORUNUR = (150, 1770)` bandında, en fazla 3 satır; metin dosyaları `newline="\n"` ile yazılır.
- Kanal stili (kullanıcı seçimi, 2026-12-09): iOS tarzı minimal. Font Inter (OFL, `KursatDD/fontlar/Inter[opsz,wght].ttf`); üst yazı Inter SemiBold (600, opsz 32), altyazı Inter Medium (500, opsz 20); yazılar kalın siyah kontur yerine buzlu cam kutu üstünde (arka görüntü bulanık + koyu ton, yuvarlak köşe). Altyazı vurgusu: konuşulan kelime tam beyaz, diğerleri %60 beyaz (sarı yok). Örnek: `docs/stil_karsilastirma.jpg` (sol pano).
- Testler: `.venv\Scripts\python -m pytest -q` (GPU testleri `-m gpu` işaretli; bu makinede çalışır).
- Commit mesajları Türkçe, öneksiz, AI attribution satırı yok. Her görev testler yeşilken ayrı commit. `main`'e commit yok: plan dalında çalışılır (dal adı kullanıcıya sorulur).

## Review Focus

- `--short` ile verilen ad planda yoksa hiçbir dosya üretilmeden anlaşılır hata (Görev 8 testi).
- Üst yazı içinde `:`, `'`, `%`, `\` gibi ffmpeg'e özel karakterler birebir basılmalı (Görev 5 testi).
- Çok açık zemin (gökyüzü, beyaz duvar) üstünde yazı okunur kalmalı: cam kutunun koyu tonu beyaz zeminde de kontrast vermeli (Görev 4 testi).
- `sigdir`'de kaynak 2560×1440 değil (ör. 1920×1080 kayıt): görüntü 1080 genişliğe ölçeklenir, oran korunur (Görev 3 testi).
- Mikrofon izi olmayan tek izli kayıtta ses uyarısı yanlış alarm vermemeli (Görev 10 testi).
- `nvidia-smi` bulunmayan makinede hazırla uyarısız devam etmeli (Görev 10 testi).

---

### Task 1: Bekleyen değişiklikleri kaydet

Önceki oturumda yapılan, testleri yazılmış ama commit edilmemiş değişiklikler: Short başına `muzik`, `baslik_sar` + `text_align=C` + `newline="\n"`.

**Files:**
- Modify (zaten değişmiş): `tools/kurgu.py`, `tests/test_kurgu.py`
- Add: `docs/2026-12-09-shorts-optimizasyon-tasarim.md`, `docs/2026-12-09-shorts-optimizasyon-plan.md`

- [x] **Step 1:** `git switch -c <kullanıcının onayladığı dal adı>` (öneri: `shorts-optimizasyon`).
- [x] **Step 2:** `.venv\Scripts\python -m pytest -q` → hepsi geçer (son ölçüm 262 + 1 yeni = 263).
- [x] **Step 3:** Commit: `Short başına müzik ve uzun başlıkların satıra bölünmesi` (+ tasarım ve plan belgeleri). → b76b228; pytest 263 geçti (tam takım), test_kurgu 49 geçti.

### Task 2: Kodlama: tek kayıplı adım, 20 Mbps, taslak kodlayıcısı

**Files:**
- Modify: `tools/ortak.py` (KODLA_DIKEY, `_X264_CRF`, `kodlayici`), `tools/kurgu.py` (`ARA_VIDEO`, `parca_uret`, `mim_uret`, `_bolum_uret`)
- Test: `tests/test_ortak.py`, `tests/test_kurgu.py`

**Interfaces:**
- Produces: `kodlayici(tur)` için `tur ∈ {"genis","dikey","hafif","taslak"}`; `ARA_VIDEO: list[str]` (kurgu.py); `_bolum_uret(..., kodla: list[str] | None)` her zaman son geçişte videoyu `kodla or _video_kodla(dikey)` ile tek kez kodlar.

- [x] **Step 1: Failing testler**

```python
def test_dikey_kodlayici_20_mbps(monkeypatch):
    import tools.ortak as o
    monkeypatch.setattr(o, "nvenc_var", lambda: True)
    k = o.kodlayici("dikey")
    assert k[k.index("-b:v") + 1] == "20M" and k[k.index("-maxrate") + 1] == "30M"
    assert k[k.index("-b:a") + 1] == "320k"
    monkeypatch.setattr(o, "nvenc_var", lambda: False)
    k = o.kodlayici("dikey")
    assert "libx264" in k and k[k.index("-crf") + 1] == "16" and "-maxrate" in k

def test_taslak_kodlayici_hizli():
    from tools.ortak import kodlayici
    k = kodlayici("taslak")
    assert "-r" in k and k[k.index("-r") + 1] == "30"
```

```python
@pytest.mark.gpu
def test_short_videosu_tek_kez_kayipli_kodlanir(...):
    # _ff çağrılarını yakala; parca_uret çıktısı ARA_VIDEO ile (kayıpsız), son geçiş _video_kodla(True) ile.
    # Beklenen: kayıplı video kodlayıcı (h264_nvenc ya da -crf'li libx264) içeren _ff çağrısı tam 1 tane.
```

- [x] **Step 2:** Çalıştır → FAIL (`"16M" != "20M"`, `taslak` bilinmiyor).
- [x] **Step 3: Uygula.**
  - `KODLA_DIKEY`: NVENC `-preset p7 -tune hq -multipass fullres -rc vbr -cq 18 -b:v 20M -maxrate 30M -bufsize 40M`; ses 320k (dikeye özel; genis değişmez).
  - x264 yedeği: tur başına ayar sözlüğü; dikey `-preset slow -crf 16 -maxrate 30M -bufsize 40M`.
  - `KODLA_TASLAK`: x264 `-preset ultrafast -crf 28 -r 30`, AAC 128k (NVENC olsa da x264; küçük çözünürlükte yeterince hızlı ve deterministik).
  - `ARA_VIDEO = ["-c:v", "libx264", "-preset", "ultrafast", "-qp", "0", "-pix_fmt", "yuv420p"]`; `parca_uret` ve `mim_uret` dikeyde ara kodlamayı bununla yapar; `_bolum_uret` katman/müzik olmasa bile son geçişte videoyu `kodla or _video_kodla(dikey)` ile kodlar (bugünkü `-c:v copy` yolu dikeyde kalkar; yatay derleme davranışı değişmez).
- [x] **Step 4:** İlgili testler + `pytest tests/test_kurgu.py -q` → PASS.
- [x] **Step 5:** Commit: `Shorts kodlaması: kayıpsız ara parça, 20 Mbps son çıktı, taslak kodlayıcısı`. → f43acb5.

### Task 3: Dikey düzenler: `kes` ve `sigdir`

**Files:**
- Modify: `tools/dikey.py` (yeni filtre üreticisi), `tools/kurgu.py` (`parca_uret`, `uret`)
- Test: `tests/test_dikey.py`, `tests/test_kurgu.py`

**Interfaces:**
- Produces: `DUZENLER = ("kes", "sigdir", "takip")` (dikey.py); `dikey_filtre(duzen: str, ust_kirp: int, boyut: tuple[int, int]) -> str` — `[0:v]`den `[s]` üreten ffmpeg filtre zinciri (kes: orta 9:16 crop + scale; sigdir: `fps=60,crop=HUD,scale=W:-2,pad=W:H:0:y` siyah zemin). `SIGDIR_MERKEZ_ORAN = 0.45` (görüntü merkezinin yükseklikteki yeri; üst bant yazıya kalır). `parca_uret(..., duzen: str = "kes", boyut: tuple[int,int] | None)`; dikeyde `boyut` taslak için (540, 960).

- [x] **Step 1: Failing testler** (kırmızı kutulu sentetik video `lavfi color+drawbox` ile 2560×1440 ve 1920×1080 üretilir):

```python
def test_kes_ortadan_dikey_keser(...):          # kutu kaynağın ortasında → çıktıda yatay ortada, 1080x1920, siyah bant yok
def test_sigdir_tum_genisligi_gosterir(...):   # kaynakta sol ve sağ kenara konan iki işaret çıktıda görünür; üst %20 ve alt %25 siyah (ortalama < 10)
def test_sigdir_1080p_kaynak(...):              # 1920x1080 kaynak: görüntü 1080 genişlikte, oran korunur (görüntü yüksekliği 608±2)
def test_takipsiz_duzende_model_yuklenmez(monkeypatch, ...):  # tüm Shorts kes/sigdir → model_yukle çağrılmaz; biri takip → 1 kez
def test_gecersiz_duzen_hata(...):              # plan_dogrula: "duzen": "yan" → ValueError("duzen")
def test_sigdir_altyazi_goruntu_ustunde():      # ass_yaz(..., alt_bosluk=b) → Style satırında MarginV == b; sigdir için b = H − görüntü alt kenarı + 40
```

`ass_yaz` yeni parametre: `alt_bosluk: int | None = None` (None → bugünkü 560). `sigdir_alt_bosluk(kaynak_boyut, ust_kirp, H) -> int` dikey.py'de.

- [x] **Step 2:** FAIL (fonksiyon yok).
- [x] **Step 3:** `dikey_filtre` yaz; `parca_uret` dikeyde `duzen != "takip"` ise `takip_et`/`dikey_ham_uret` yerine bu filtreyi kullanır (tek ffmpeg çağrısı); `uret` her Short için `s.get("duzen", "kes")` geçirir, `model_yukle()` yalnız `takip` varsa; `plan_dogrula` düzeni doğrular.
- [x] **Step 4:** PASS + `pytest -q`.
- [x] **Step 5:** Commit: `Takipsiz dikey düzenler: kes ve sigdir`. → 07d4ec8; pytest 271 geçti. Gerçek kayıtta iki düzen gözle kontrol edildi.

### Task 4: Kanal stili (Inter + buzlu cam)

**Files:**
- Create: `tools/stil.py`
- Modify: `tools/kanal.py` (`kanal.json` → `"yazi"` alanı, varsayılanlı), `tools/altyazi.py` (font, vurgu rengi), `requirements.txt` (`fonttools` açıkça; bugün matplotlib üzerinden kurulu)
- Test: `tests/test_stil.py`, `tests/test_altyazi.py`, `tests/test_kanal.py`

**Interfaces:**
- Produces:
  - `kanal.json` `"yazi": {"font": "Inter[opsz,wght].ttf", "ust": [600, 32], "alt": [500, 20]}` (dosya kanal klasöründe `fontlar/`; yoksa bugünkü `FONT`'a düşer, eski kanallar kırılmaz).
  - `stil_fontu(rol: str) -> Path` — `rol ∈ {"ust","alt"}`; değişken fonttan `fontTools.varLib.instancer` ile sabit örnek üretir, kanal klasöründe `fontlar/.onbellek/<ad>-<agirlik>-<opsz>.ttf` olarak bir kez yazar (libass ve PIL aynı dosyayı kullanır).
  - `yazi_png(metin: str, rol: str, punto: int, genislik: int) -> tuple[Image, tuple[int,int,int,int]]` — şeffaf PNG'ye beyaz, ortalanmış, sarılmış yazı; döner: görüntü ve cam kutusunun yazıya göre dolgulu kutusu (`CAM_DOLGU = (52, 40)` üst yazı, `(36, 26)` altyazı).
  - `cam_filtresi(giris: str, kutu: tuple[int,int,int,int], yaricap: int, cikis: str) -> str` — ffmpeg filtre parçası: `split` → kutuyu `crop` → `gblur=sigma=30` → koyu ton (`CAM_TON = (18,18,22)`, opaklık 0.49) → yuvarlak köşe maskesiyle (`alphamerge`) → `overlay`. Hareketli görüntüde her karede yeniden bulanıklaşır.
  - `ass_yaz` stil satırı: `Fontname` = Inter Medium örneğinin aile adı, `fontsdir` ile `.onbellek/`; vurgu `{\c&HFFFFFF&}`, diğer kelimeler `{\1a&H66&}` (%60).

- [x] **Step 1: Failing testler**

```python
def test_stil_fontu_sabit_ornek(tmp_kanal):      # Inter değişken font → .onbellek/Inter-600-32.ttf oluşur; ikinci çağrı aynı yol, dosya yeniden yazılmaz (mtime aynı)
def test_stil_fontu_yoksa_varsayilan(tmp_kanal): # kanal.json'da "yazi" yok → FONT döner
def test_turkce_harfler_cizilir(tmp_kanal):      # "ğĞşŞıİçÇöÖüÜ" her harf için font.getmask boş değil ve .notdef glifinden farklı
def test_cam_beyaz_zeminde_kontrast(...):         # tamamen beyaz 1080x1920 kaynak + cam_filtresi + beyaz yazı: kutu içi ortalama parlaklık ≤ 150 (yazı/kutu kontrastı ≥ 3:1)
def test_altyazi_vurgu_iose_uygun():              # ass_yaz çıktısında "&H00FFFF&" (sarı) yok, "\1a&H66&" var; Style satırı Inter
```

- [x] **Step 2:** FAIL.
- [x] **Step 3:** Uygula. Altyazının cam kutusu: ifade (phrase) başına bir kutu; boyutu `yazi_png` ölçüsünden, görünürlüğü ifadenin zaman aralığıyla (`enable='between(t,a,b)'`); yazının kendisi ASS'den (kelime vurgusu libass'te kalır).
- [x] **Step 4:** PASS + `pytest -q`.
- [x] **Step 5:** Commit: `Kanal stili: Inter ve buzlu cam yazı kutusu`.
  - Sonuç: 999c701 (cam), sonra kullanıcı seçimiyle 71e448a (Anton + hale, cam kaldırıldı). Testler: `tests/test_stil.py` 9 geçti; tam takım 292 geçti.

### Task 5: Üst yazı

**Files:**
- Modify: `tools/kurgu.py` (`yazi_sar` — `baslik_sar`'ın yerini alır, `parca_uret`, `uret`, `plan_dogrula`), `tools/yayin.py` (`kapak_uret` yazı kaynağı ve kapak yazısı da Inter + cam)
- Test: `tests/test_kurgu.py`, `tests/test_yayin.py`

**Interfaces:**
- Produces: `yazi_sar(metin: str, boy: int, genislik: float, font: Path | str = FONT) -> str` (eski `baslik_sar` adı kaldırılır, çağrılar güncellenir); `UST_YAZI_PUNTO = 96` (1080 genişlik için; taslakta ölçeklenir); `UST_YAZI_MAKS_SATIR = 3`; `ust_yazi_y(duzen: str, H: int) -> int` (kes: `KISA_GORUNUR[0] + 70` ölçekli; sigdir: üst bandın dikey ortası).
- Consumes: Görev 3 `parca_uret(duzen, boyut)`; Görev 4 `yazi_png`, `cam_filtresi`, `stil_fontu`.

- [x] **Step 1: Failing testler**

```python
def test_ust_yazi_tum_video_boyunca(...):       # 2 parçalı Short, ust_yazi="Kem göz": t=0.1 ve son kare-0.1'de üst bölgede beyaz piksel > 2000
def test_ust_yazi_varsa_baslik_karti_yok(...):  # baslik ve ust_yazi birlikte → drawtext enable='lt(t,...)' içeren filtre yok
def test_ust_yazi_ozel_karakterler(...):        # "100%: Ali'nin \\ yolu" hata vermeden basılır (PNG olarak; ffmpeg kaçışı yok)
def test_ust_yazi_cok_uzun_hata():              # 4+ satıra taşan yazı → plan_dogrula ValueError("ust_yazi")
def test_kapak_yazisi_ust_yazidan(...):         # kapak yok, ust_yazi var → kapak_satirlari ust_yazi'dan
def test_tetikler_ust_yazinin_altinda(monkeypatch, ...):  # ust_yazi varken _katmanlar'a giden ust_oran > üst yazı alt kenarı / H
```

- [x] **Step 2:** FAIL.
- [x] **Step 3:** Short'un her parçasına `ust_yazi` süre boyunca eklenir: `cam_filtresi` + `yazi_png("ust")` overlay (drawtext değil); `ust_yazi` varken `baslik` kartı gösterilmez; `baslik` kartı da aynı stile geçer. `plan_dogrula` 3 satır sınırını `yazi_sar` ile ölçer.
- [x] **Step 4:** PASS + `pytest -q`.
- [x] **Step 5:** Commit: `Shorts: video boyunca kalan üst yazı`.
  - Sonuç: 9ba2d5f, 71e448a (yalnız başta/sonda). `test_ust_yazi_basta_ve_sonda`, `test_ust_yazi_cok_uzun_hata`, `test_short_kapak_yazisi_kaynagi` geçti.

### Task 6: Fragman kapalı, künye açıklamaya

**Files:**
- Modify: `tools/kurgu.py` (`uret` Shorts döngüsü, `_katmanlar` çağrısı), `tools/yayin.py` (`taslak_yaz`)
- Test: `tests/test_kurgu.py`, `tests/test_yayin.py`

- [x] **Step 1: Failing testler**

```python
def test_short_fragman_varsayilan_kapali(monkeypatch, ...):   # fragman belirtilmemiş → fragman_sec çağrılmaz; "fragman": true → çağrılır
def test_short_kunye_videoya_yazilmaz(monkeypatch, ...):      # Short için _katmanlar'a giden plan["muzik"]'te "kunye" yok; derlemede var
def test_taslak_short_kunyesi(tmp_path, ...):                 # yayin_taslak.md "## Short: x" bölümünde "Müzik: ..." satırı (Short'un kendi müziği, yoksa planınki)
```

- [x] **Step 2:** FAIL. (Not: Görev öncesi yazılmış `test_short_kendi_muzigini_kullanir` künye beklentisi `kunyeler == [ozel, ana, None]` bu görevde künyesiz müziğe güncellenir; değişiklik Sapmalar'a yazılır.)
- [x] **Step 3:** Uygula.
- [x] **Step 4:** PASS + `pytest -q`.
- [x] **Step 5:** Commit: `Shorts: fragman varsayılan kapalı, müzik künyesi açıklamada`.
  - Sonuç: fb3f3c7. Fragman ve künye testleri geçti.

### Task 7: Plan uyarıları

**Files:**
- Modify: `tools/kurgu.py` (`plan_uyarilari`, `plan_dogrula`)
- Test: `tests/test_kurgu.py`

**Interfaces:**
- Produces: `plan_uyarilari(plan: dict, seans: Path) -> list[str]` (durdurmaz; `uret` başında yazdırılır). `plan_dogrula` ek hatalar: Short adları benzersiz.

- [x] **Step 1: Failing testler**

```python
def test_short_adlari_benzersiz():               # iki "a" → ValueError("ad")
def test_sure_uyarilari():                        # 35 sn → "ölü bölge" içeren uyarı; 45.5 sn → []; 55 sn → []; 65 sn → "60 sn"; 4 sn → "5 sn"; 15 sn → []
def test_short_muziksiz(monkeypatch, ...):        # plan müzikli, Short'ta "muzik": null → o Short için _bolum_uret muzik=None; muzik anahtarı yoksa planınki
```

- [x] **Step 2–4:** FAIL → uygula → PASS + `pytest -q`.
- [x] **Step 5:** Commit: `Kurgu planı uyarıları: Short süresi ve benzersiz adlar`.
  - Sonuç: 1a1d331. `test_short_adlari_benzersiz`, `test_sure_uyarilari` geçti; `test_short_muziksiz` yazılmadı, mevcut `test_short_kendi_muzigini_kullanir` (null → müziksiz) aynı davranışı sabitliyor.

### Task 8: Komut satırı: `--short` ve `--taslak`

**Files:**
- Modify: `tools/kurgu.py` (`uret` imzası, `__main__`), `tools/akis.py` (`uret`, `_kurgu`, `_yayin`, argparse), `tools/yayin.py` (`kapak_uret(seans, model=None, shorts: list[str] | None = None)`)
- Test: `tests/test_kurgu.py`, `tests/test_akis.py`

**Interfaces:**
- Produces: `kurgu.uret(seans, sansursuz=False, sadece=None, onizleme=False, shorts: list[str] | None = None, taslak: bool = False) -> list[Path]`; `TASLAK_BOYUT = (540, 960)`; taslak çıktısı `cikti/taslak/short_<ad>.mp4`; taslakta ses tek geçişli `loudnorm` (ölçümsüz). `akis.uret(seans, sadece=None, sansursuz=False, shorts=None, taslak=False)`: taslakta Resolve/kapak/yayın yok; `shorts` verilince yalnız o Shorts'un kapağı, `yayin_taslak.md` her zaman tam plandan.
- Consumes: Görev 2 `kodlayici("taslak")`, Görev 3 `parca_uret(boyut=...)`.

- [x] **Step 1: Failing testler**

```python
def test_bilinmeyen_short_adi_hata(tmp_path, ...):     # shorts=["yok"] → ValueError("yok"); cikti/ boş kalır
def test_yalniz_secilen_short(monkeypatch, ...):       # 3 Short, shorts=["b"] → _bolum_uret yalnız b için 1 kez
def test_taslak_yolu_ve_boyutu(...):                   # gpu: taslak=True → cikti/taslak/short_a.mp4, 540x960, 30 fps; cikti/short_a.mp4 oluşmaz
def test_akis_short_secenegi(monkeypatch):             # argparse: --short a --short b --taslak → uret(..., shorts=["a","b"], taslak=True)
def test_akis_taslakta_kapak_yok(monkeypatch, ...):    # taslak → _yayin çağrılmaz
```

- [x] **Step 2–4:** FAIL → uygula (`--short` `action="append"`; `--short` verilince `sadece` kendiliğinden `shorts`) → PASS + `pytest -q`.
- [x] **Step 5:** Commit: `Tek Short ve taslak üretimi: --short, --taslak`. → 39777e7; pytest 279 geçti. Gerçek ölçüm: kem_goz (23 sn) taslağı 8 sn (önce tam üretim 89 sn).

### Task 9: Kontrol sayfası

**Files:**
- Create: `tools/kontrol.py`
- Modify: `tools/kurgu.py` (`uret` her Short sonunda çağırır)
- Test: `tests/test_kontrol.py`

**Interfaces:**
- Produces: `kontrol_sayfasi(video: Path, anlar: list[float], hedef: Path, kapak: Path | None = None) -> Path` — etiketli (saniye) tek satır ızgara JPEG; `anlar` = [0.3, her parçanın ortası, son−0.3]. Yol: `cikti/kontrol/short_<ad>.jpg` (taslakta `cikti/taslak/kontrol_<ad>.jpg`); `uret` yolu yazdırır. Kapak hücresi yalnız son üretimde ve kapak dosyası varsa.

- [ ] **Step 1: Failing test**

```python
def test_kontrol_sayfasi(ornek_video, tmp_path):
    from PIL import Image
    from tools.kontrol import kontrol_sayfasi
    v = ornek_video(sure=4, boyut="1080x1920")
    y = kontrol_sayfasi(v, [0.3, 2.0, 3.7], tmp_path / "k.jpg")
    im = Image.open(y)
    assert im.width > 2.5 * im.height / 1.78 and y.stat().st_size > 10_000   # 3 dikey hücre yan yana
```

- [ ] **Step 2–4:** FAIL → uygula (ffmpeg ile kare çek, PIL ile birleştir; kapak varsa ilk hücre) → PASS.
- [ ] **Step 5:** Commit: `Short kontrol sayfası`.
  - **Atlandı** (kullanıcı, 2026-12-09): taslak (8 sn) kontrol sayfası işini görüyor; hazırla uyarıları ve pencere önerisi sonraki aşamaya (1.5/1.6).

### Task 10: Hazırla uyarıları (GPU, Discord sesi)

**Files:**
- Create: `tools/onkontrol.py`
- Modify: `tools/akis.py` (`hazirla`: transkriptten önce GPU, sonra ses uyarısı; yazdır ve `seans/uyarilar.txt`)
- Test: `tests/test_onkontrol.py`

**Interfaces:**
- Produces: `gpu_mesgul(esik: int = 50) -> str | None` (nvidia-smi `utilization.gpu,memory.used`; yoksa/çalışmazsa None); `ses_uyarisi(seans: Path) -> str | None` (her kayıt için iz0 kelime sayısı 0 ve iz1 > 20 ise uyarı; iz1 dosyası yoksa — tek izli kayıt — None).

- [ ] **Step 1: Failing testler**

```python
def test_gpu_mesgul(monkeypatch):           # sahte nvidia-smi çıktısı "97, 7520" → uyarı metni "oyun açık"; "3, 400" → None
def test_nvidia_smi_yok(monkeypatch):       # FileNotFoundError → None
def test_ses_uyarisi(tmp_path):             # iz0 [] + iz1 30 kelime → "Discord" içeren uyarı; iz0 5 kelime → None
def test_tek_izli_kayitta_uyari_yok(tmp_path):   # yalnız iz0.kelimeler.json → None
```

- [ ] **Step 2–4:** FAIL → uygula → PASS + `pytest -q`.
- [ ] **Step 5:** Commit: `Hazırla öncesi uyarılar: meşgul GPU ve eksik Discord sesi`.
  - **Atlandı** (kullanıcı, 2026-12-09): hazırla adımına ait, sonraki aşamaya (1.5/1.6).

### Task 11: Short penceresi önerisi

**Files:**
- Modify: `tools/adaylar.py` (`short_penceresi`, `onizleme_uret` tablosu)
- Test: `tests/test_adaylar.py`

**Interfaces:**
- Produces: `SHORT_MIN, SHORT_MAX = 7.0, 20.0`; `short_penceresi(a: Aday, video_sure: float) -> tuple[float, float]` (bas, sure): temas → olayın 3 sn öncesi ile 5 sn sonrası; diğerleri → süre 7'den kısaysa ortadan 7'ye uzatılır, 20'den uzunsa 20; [0, video_sure] içine kırpılır. `adaylar.md`'ye "Short" sütunu (`bas–son`).

- [ ] **Step 1: Failing testler**

```python
def test_temas_penceresi():        # temas bas=100, sure=4 → (97.0, 12.0)
def test_kisa_aday_uzar():          # drift bas=50, sure=4 → (48.5, 7.0)
def test_pencere_videoya_kirpilir():  # temas bas=1 → bas 0.0
```

- [ ] **Step 2–4:** FAIL → uygula → PASS + `pytest -q`.
- [ ] **Step 5:** Commit: `Aday listesinde Short penceresi önerisi`.
  - **Atlandı** (kullanıcı, 2026-12-09): hazırla adımına ait, sonraki aşamaya (1.5/1.6).

### Task 12: Akış belgeleri

**Files:**
- Modify: `.claude/skills/yeni-video/SKILL.md`, `docs/kurgu-ornegi.json`, `README.md` (Shorts bölümü)

- [x] **Step 1:** SKILL.md akışı: hazırla → uyarıları bildir → Short adayları için 2–3 üst yazı (espri serbest) + düzen önerisi → kullanıcı seçer → `kurgu.json` → `uret --short <ad> --taslak` → Claude kontrol sayfasına bakar → onay → `uret --short <ad>` (son). Derleme yalnız gece iyiyse.
- [x] **Step 2:** `kurgu-ornegi.json`'a `duzen`, `ust_yazi`, Short `muzik` örnekleri; README'de yeni seçenekler.
- [x] **Step 3:** `pytest -q` → PASS (belge değişikliği testleri bozmaz; örnek JSON'u okuyan test varsa geçer).
- [x] **Step 4:** Commit: `Akış belgeleri: Shorts öncelikli yeni akış`.
  - Sonuç: SKILL.md (taslak → son akışı, üst yazı/düzen/süre önerileri), `kurgu-ornegi.json` (`ust_yazi`, `duzen`, Short `muzik`), README (tek Short komutları, kanal fontu). `pytest -q` → 294 geçti.

### Task 13: Gerçek seansta hız ve kalite ölçümü

- [x] **Step 1:** `2026-12-08_gece` seansında `kem_goz` için `duzen: kes` ve ayrı bir denemede `sigdir`, `ust_yazi` ile: `akis uret <seans> --short kem_goz --taslak` ve son üretim süreleri (`sureler.json`).
- [x] **Step 2:** Beklenen: taslak ≤ 30 sn, son ≤ 60 sn; son çıktı `ffprobe` ile 1080×1920, 60 fps, ortalama bit hızı 15–25 Mbps. Kontrol sayfasına bakılır.
- [x] **Step 3:** Sonuçlar bu dosyaya (görev satırına) yazılır; hedef tutmazsa Sapmalar'a ve kullanıcıya.
  - Sonuç (2026-12-09, `kem_goz`, 22 sn, Anton/hale stiliyle `ust_yazi`):

    | Düzen | Taslak (duvar saati) | Son üretim (`sureler.json` kurgu_shorts) | Son çıktı |
    |---|---|---|---|
    | kes | 8 sn | 20,8 sn (yayın dahil 27 sn) | 1080×1920, 60 fps, video 30,1 Mbps |
    | sigdir | 7 sn | ~18 sn (yayın dahil 24 sn) | 1080×1920, 60 fps, video 29,9 Mbps |

    Hız hedefi tuttu (önce: tam üretim 89 sn). Bit hızı hedefi (15–25 Mbps) tutmadı: `-cq 18` kalite hedefi hareketli sahnede 20M'yi aşıyor, kodlayıcı `-maxrate 30M` tavanına dayanıyor. Kontrol sayfası yok (Görev 9 seçilmedi). Önceki `short_kem_goz.mp4`, kapak ve yayın taslağı `cikti/yedek_2026-12-09/`'da.

---

## Kararlar

- Ara parça kodlaması `libx264 -qp 0 -preset ultrafast` (kayıpsız, hızlı; geçici dosya büyüklüğü kabul). Gerekçe: spec "tek kayıplı son kodlama".
- Dikey NVENC: `p7 + multipass fullres + cq 18`, 20M/30M/40M; x264 yedeği `slow`, CRF 16, maxrate 30M.
- Taslak kodlaması NVENC varken de x264 ultrafast (540×960'ta yeterince hızlı, sonuç her makinede aynı).
- `sigdir`'de görüntü merkezi yüksekliğin %45'inde; üst bant yazıya, alt bant YouTube arayüzüne.
- `baslik_sar` → `yazi_sar` adıyla genelleşir (üst yazı, başlık, derleme künyesi).
- Hazırla uyarıları `seans/uyarilar.txt`'ye de yazılır (Claude sonradan okuyabilsin).
- Yazı stili (kullanıcı, 2026-12-09): iOS tarzı minimal, Inter SemiBold + Medium, buzlu cam kutu. SF Pro'nun lisansı Apple platformları dışına izin vermediği için Inter (OFL) seçildi. **Sonradan değişti, aşağıya bakın.**
- Üst yazı ve başlık PIL ile PNG çizilip overlay edilir (drawtext yerine): değişken font ve özel karakter sorunu kalmaz. Altyazı metni libass'te kalır (kelime vurgusu zamanlaması), kutusu ffmpeg cam filtresiyle.
- Değişken fonttan sabit örnek `fontTools` ile kanal klasöründe önbelleğe yazılır; `fonttools` `requirements.txt`'ye açıkça eklenir (zaten kurulu, yeni bağımlılık değil).
- Süre uyarıları claude-youtube derlemesine göre: 30–45 sn "ölü bölge", > 60 sn, < 5 sn (tasarım "Dış kaynak" bölümü). `test_short_muziksiz` bugünkü kodda zaten geçebilir (`s.get("muzik", ...)` null'ı korur); test davranışı sabitlemek içindir, RED görülmezse bu not yeterli.
- Başlık/hashtag kontrolleri ve zamanlanmış yayın önerisi Aşama 3'e aittir, bu planda yok.
- Fontlar repo'ya değil kanal klasörüne (`KursatDD/fontlar/`) konur; kanal ayarı olmayan kurulumda bugünkü Arial kullanılır.
- Yazı stili, son hali (kullanıcı, 2026-12-09, örnekler `docs/stil_font_secimi.jpg`, `docs/stil_son.jpg`): buzlu cam görüntüyü fazla kapattığı için kaldırıldı. Üst yazı Anton (OFL), büyük harf, dengeli iki satır, gölgeli beyaz, ekranın üst %32'si yukarıdan aşağı hafifçe kararır (sigdir'de kararma yok, siyah bant zemin). Altyazı Inter Medium, yumuşak koyu hale (yarı saydam kontur + blur), konuşulan kelime tam, diğerleri %80 beyaz.
- Altyazı konumu (kullanıcı: "alt yazı arabayı kapatmış"): kes/takip'te üstte (üst kenarı 500 px), sigdir'de alttaki siyah bantta.
- Üst yazı süresi (kullanıcı): ilk 3 sn ve son 2 sn, 0,3 sn saydamlık geçişiyle (videonun ilk karesinde ve son karesinde geçiş yok, döngüde başa bağlanır). İlk parça 3 sn'den kısaysa yazı parça bitince kaybolur.
- `kanal.json` `yazi` biçimi rol başına font: `{"ust": {"font": "Anton-Regular.ttf"}, "alt": {"font": "Inter[opsz,wght].ttf", "wght": 500, "opsz": 20}}`; sabit fontlar olduğu gibi, değişkenler önbellekte sabit örnekle kullanılır.
- Fontlar (Anton, Montserrat, Poppins ExtraBold, Bricolage Grotesque) kullanıcı onayıyla Google Fonts deposundan `KursatDD/fontlar/`'a indirildi; yalnız Anton ve Inter kullanılıyor.
- Bit hızı (kullanıcı, 2026-12-09, Görev 13 sonrası): dikey son çıktı ~30 Mbps'te kalır (`cq 18` + `maxrate 30M`); kalite önceliği, YouTube yeniden kodladığı için temiz kaynak. 22 sn ≈ 83 MB.

## Sonraki aşamalar

Bu plan yalnız Aşama 1'dir. Sonrası tasarım belgesindeki "Yol haritası"nda: 1.5 (geçiş/efekt, G923 göstergesi, gülme tespiti), 1.6 (sabah hazır Short'lar, döngü noktası, İngilizce altyazı), sonra seriler ve "ne tuttu" raporu. Her biri kendi kısa tasarımı ve planıyla başlar.

## Sapmalar

- Kullanıcı (2026-12-09, Görev 1 sırasında): planın hepsi yapılmayacak; kalan görevler kullanıcıya tek tek seçtirilir, yorumu alınır. Seçilmeyen görevler planda kalır, "atlandı" diye işaretlenir.
- Görev 3: `sigdir_alt_bosluk` H yerine `boyut` (W, H) alır (görüntü yüksekliği genişliğe bağlı). Eski iki takip testi (`test_takip_kesimi_kayar`, `test_dikey_uzaklasma_bulanik_dolgu`) varsayılan artık `kes` olduğu için `"duzen": "takip"` ile güncellendi. Ölçeklemede `flags=lanczos` (kalite).
- Görev 2+8 (kullanıcı: token tasarrufu): görev içinde yalnız ilgili testler, tam takım grup sonunda bir kez; task-done betiği atlandı. argparse testi `--help` çıktısıyla yapıldı. Taslakta takip düzeni de 540x960e ölçeklenir; başlık puntosu genişliğe göre ölçeklenir; mim_uret boyut alır.
- Görev başlıkları yürütme betiği için "### Task N:" biçimine çevrildi (içerik aynı).

- Spec "bugünkü `kodlayici("dikey")` 8,6 Mbps" diyor; gerçekte dikey NVENC 16M VBR (8,6M `hafif`'in). Hedef (20M) değişmedi.
- Görev 4/5: tasarımdaki buzlu cam ve "video boyunca üst yazı" kullanıcı geri bildirimiyle değişti (Kararlar'a bakın). `cam_filtresi`, `yazi_png`, `alt_kutulari` kaldırıldı; yerine `stil.ust_yazi_png`, `dengeli_sar`, `kurgu.ust_pencereleri`. Kontrast testi (`test_cam_beyaz_zeminde_kontrast`) yerine kararma/yazı testi.
- Görev 5: `test_tetikler_ust_yazinin_altinda` yazılmadı; üst yazı artık yalnız başta/sonda göründüğü için sayaç/görsel çakışması nadir. Gerekirse Görev 7 ile birlikte bakılır.
- Görev 5: `kurgu.json` (`2026-12-08_gece`) `kem_goz`'a deneme için `ust_yazi` eklendi.
- Görev 13: dikey son çıktı ortalaması ~30 Mbps (hedef 20M). Neden: NVENC VBR'de `-cq 18` belirleyici, `-b:v 20M` fiilen etkisiz, tavan `-maxrate 30M`. Kullanıcı 30M'de kalmayı seçti (Kararlar).
- Görev 9, 10, 11 kullanıcı onayıyla atlandı; SKILL.md'de kontrol sayfası yerine taslaktan 2–3 kareye bakma adımı var.

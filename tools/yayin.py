"""Yayın paketi: video kapakları (thumbnail) ve yükleme metni taslağı.

Kullanım: python -m tools.yayin <seans>
    → 3 - Yükle/Uzun video/kapak.jpg (1280x720), 3 - Yükle/Shorts/<ad>/kapak.jpg (1080x1920),
      3 - Yükle/yayın metinleri.md
Kapak stili (seçilen: "etiket"): araba büyük, üstte siyah konturlu kalın kısa yazı, köşede logo.
Kaynak kare: `ekran/` görüntüleri öncelikli, yoksa parçalardan en büyük/keskin araçlı kare.
Kapak yazısı planda `"kapak": ["SATIR 1", "SATIR 2"]` (Short'ta da); yoksa başlıktan.
Elle seçilmiş hazır kapak planda `"kapak_dosya": "2 - Seçim/kapak/x.jpg"` (seans klasörüne göre; Short'ta da): yeniden
üretimde otomatik kapak onun üstüne yazmaz.
Kapak mimi planda `"kapak_mim": {"dosya": "x.png"}` ya da video için `{"dosya": "x.mp4", "zaman": 2.5}`
(Short'ta da): sağ altta beyaz çerçeveli, hafif eğik yapıştırma etiketi.
Taslaktan Claude `yayin.md` yazar (başlık önerileri, açıklama, bölümler, etiketler, Shorts metinleri).
"""
from __future__ import annotations

import argparse
import shutil
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from tools import yollar as Y
from tools.marka import EGIM, bahn, golgeli, metin_maske, yapistir, amblem, vurgu_rengi
from tools.kapak import arka_plan, kare_al
from tools.ortak import json_oku
from tools.stil import tr_buyuk

KAPAK = (1280, 720)
KAPAK_DIKEY = (1080, 1920)
KISA_GORUNUR = (150, 1770)   # kanal sayfasındaki 2:3 Short kırpmasında görünen dikey aralık (px)
CIZIM = (2560, 1440)   # yatay kapak bu boyda çizilip küçültülür
RESIM = (".png", ".jpg", ".jpeg")


@dataclass
class Aday:
    kare: Image.Image          # kaynak kare (tam boy, HUD şeritleri dahil)
    kutu: tuple | None         # en büyük araç kutusu (x0, y0, x1, y1), kaynak piksel
    keskinlik: float
    kaynak: str                # ekran görüntüsü adı ya da "<video>@<sn>"
    ust_kirp: int = 0          # kaynakta üst/alt HUD şeridi (px), oyun profilinden


def _keskinlik(im: Image.Image) -> float:
    g = im.convert("L").resize((640, 360))
    return float(np.asarray(g.filter(ImageFilter.FIND_EDGES), float).var())


def _arac_kutusu(im: Image.Image, model, siniflar: list[int], ust_kirp: int) -> tuple | None:
    w, h = im.size
    kucuk = im.crop((0, ust_kirp, w, h - ust_kirp)).resize((960, round((h - 2 * ust_kirp) * 960 / w)))
    r = model.predict(np.asarray(kucuk)[:, :, ::-1], classes=siniflar, verbose=False, conf=0.35)[0]
    if not len(r.boxes):
        return None
    o = w / 960
    kutular = [(x0 * o, y0 * o + ust_kirp, x1 * o, y1 * o + ust_kirp) for x0, y0, x1, y1 in r.boxes.xyxy.tolist()]
    return max(kutular, key=lambda k: (k[2] - k[0]) * (k[3] - k[1]))


def _aday(im: Image.Image, model, kaynak: str, oyun=None) -> Aday:
    """`oyun` profili hareket takibindeyse (ya da model yoksa) nesne aranmaz; seçim yalnız keskinliğe göre."""
    from tools.kanal import TAKIP_SINIFLARI
    siniflar = TAKIP_SINIFLARI[oyun.takip] if oyun else TAKIP_SINIFLARI["arac"]
    k = oyun.ust_kirp if oyun else 0
    kutu = _arac_kutusu(im, model, siniflar, k) if siniflar and model is not None else None
    return Aday(im, kutu, _keskinlik(im), kaynak, k)


def adaylar(seans: Path, parcalar: list[dict], model, ekran: bool = True, kare_sayisi: int = 2) -> list[Aday]:
    """`ekran/` görüntüleri (ekran=True ise) ve parçalardan eşit aralıklı kareler."""
    from tools.kanal import seans_oyunu
    seans = Path(seans)
    o = seans_oyunu(seans)
    sonuc = []
    if ekran and Y.ekran(seans).is_dir():
        sonuc += [_aday(Image.open(f).convert("RGB"), model, f.name, o)
                  for f in sorted(Y.ekran(seans).iterdir()) if f.suffix.lower() in RESIM]
    for p in parcalar:
        for i in range(kare_sayisi):
            t = float(p["bas"]) + float(p["sure"]) * (i + 1) / (kare_sayisi + 1)
            sonuc.append(_aday(kare_al(Y.kayitlar(seans) / p["video"], t), model, f"{p['video']}@{t:.1f}", o))
    return sonuc


def puan(a: Aday, en_keskin: float) -> float:
    """Araç büyüklüğü (kare alanının %25'ine kadar) × keskinlik; ekran görüntüsü 1.5 kat öncelikli."""
    if not a.kutu:
        return 0.0
    w, h = a.kare.size
    alan = (a.kutu[2] - a.kutu[0]) * (a.kutu[3] - a.kutu[1]) / (w * h)
    oncelik = 1.0 if "@" in a.kaynak else 1.5
    return min(alan, 0.25) * (a.keskinlik / en_keskin) ** 0.5 * oncelik


def en_iyi(adaylar_: list[Aday]) -> Aday:
    """En yüksek puanlı aday; hiçbirinde araç yoksa en keskini."""
    k = max(a.keskinlik for a in adaylar_) or 1.0
    if not any(a.kutu for a in adaylar_):
        return max(adaylar_, key=lambda a: a.keskinlik)
    return max(adaylar_, key=lambda a: puan(a, k))


def _arka(a: Aday, araba_gen: float = 0.62) -> Image.Image:
    """CIZIM boyunda 16:9 kadraj: araba yatayda ortada, genişliği kadrajın `araba_gen` oranı."""
    if not a.kutu:
        return arka_plan(a.kare, a.ust_kirp).resize(CIZIM)
    x0, y0, x1, y1 = a.kutu
    w = (x1 - x0) / araba_gen
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return arka_plan(a.kare, a.ust_kirp, (round(cx - w / 2), round(cy - w * 9 / 16 * 0.55), round(w))).resize(CIZIM)


def kapak_satirlari(bolum: dict) -> list[str]:
    """Plandaki `kapak` satırları (yoksa başlığın ilk iki kelime grubu), Türkçe büyük harfle."""
    satirlar = bolum.get("kapak") or None
    if not satirlar:
        k = bolum.get("baslik", "").split()
        satirlar = [" ".join(k[:len(k) // 2 or 1]), " ".join(k[len(k) // 2 or 1:])] if len(k) > 1 else k
    return [tr_buyuk(s) for s in satirlar if s]


def _yazi_katmani(boyut: tuple[int, int], satirlar: list[str], punto: float, y0: float, vurgu: int) -> Image.Image:
    """Ortalı, eğik, kalın; kalın siyah konturlu satırlar (gölgeli RGBA katman)."""
    W, _ = boyut
    k = Image.new("RGBA", boyut, (0, 0, 0, 0))
    y = y0
    kontur = round(punto * 0.045) * 2 + 1
    for i, s in enumerate(satirlar):
        m = metin_maske(s, bahn(punto, "Bold"), punto * 0.02, EGIM)
        if m.width > W * 0.9:
            m = m.resize((round(W * 0.9), round(m.height * W * 0.9 / m.width)), Image.LANCZOS)
        x = (W - m.width) / 2
        pay = kontur
        kk = Image.new("L", (m.width + 2 * pay, m.height + 2 * pay), 0)
        kk.paste(m, (pay, pay))
        yapistir(k, kk.filter(ImageFilter.MaxFilter(kontur)), x - pay, y - pay, (12, 12, 14))
        yapistir(k, m, x, y, vurgu_rengi() if i == vurgu % len(satirlar) else (250, 250, 250))
        y += m.height + punto * 0.14
    return golgeli(k, punto * 0.09, 0.7, (0, round(punto * 0.045)))


def mim_resmi(km: dict) -> Image.Image:
    """Plandaki `kapak_mim`: kanal mim klasöründen görsel ya da video karesi (`zaman` yoksa videonun ortası)."""
    from tools.kanal import kanal
    from tools.ortak import incele
    yol = kanal().mimler / km["dosya"]
    if not yol.exists():
        raise ValueError(f"kapak_mim dosyası yok: {km['dosya']}")
    if yol.suffix.lower() in RESIM:
        return Image.open(yol).convert("RGB")
    z = km.get("zaman")
    return kare_al(yol, float(z) if z is not None else incele(yol).sure / 2)


def _mim_yapistir(im: Image.Image, mim: Image.Image | None, boy: int, sag: float, alt: float) -> None:
    """Mimi `boy` yüksekliğinde (genişlik en çok 1.6 boy) beyaz çerçeveli, hafif eğik, gölgeli etiket olarak
    sağ alt köşesi (sag, alt) olacak biçimde yapıştırır."""
    if mim is None:
        return
    w = round(boy * min(mim.width / mim.height, 1.6))
    c = round(boy * 0.04)
    e = Image.new("RGBA", (w + 2 * c, boy + 2 * c), (250, 250, 250, 255))
    e.paste(ImageOps.fit(mim, (w, boy), Image.LANCZOS), (c, c))
    e = e.rotate(-4, resample=Image.BICUBIC, expand=True)
    pay = round(boy * 0.06)
    k = Image.new("RGBA", (e.width + 2 * pay, e.height + 2 * pay), (0, 0, 0, 0))
    k.alpha_composite(e, (pay, pay))
    k = golgeli(k, boy * 0.03, 0.6, (0, round(boy * 0.02)))
    im.alpha_composite(k, (round(sag - e.width - pay), round(alt - e.height - pay)))


def kapak_ciz(a: Aday, satirlar: list[str], vurgu: int = 0, mim: Image.Image | None = None) -> Image.Image:
    """1280x720 kapak: araba büyük, üstte konturlu kısa yazı (`vurgu` numaralı satır sarı), sol altta logo."""
    W, H = CIZIM
    im = _arka(a).convert("RGBA")
    im.alpha_composite(_yazi_katmani(CIZIM, satirlar, H * 0.22, H * 0.05, vurgu))
    im.alpha_composite(amblem(round(H * 0.12)), (round(W * 0.04), round(H * 0.84)))
    _mim_yapistir(im, mim, round(H * 0.35), W * 0.96, H * 0.95)
    return im.convert("RGB").resize(KAPAK, Image.LANCZOS)


def _dikey_kadraj(a: Aday, araba_gen: float = 0.75, en_fazla_zoom: float = 1.4) -> Image.Image:
    """Kaynaktan 9:16 kesit (KAPAK_DIKEY boyunda): araba yatayda ortada, dikeyde kesitin %60'ında; araba
    küçükse kesit daraltılır (araba genişliği ≈ `araba_gen`, en çok `en_fazla_zoom` kat)."""
    W, H = KAPAK_DIKEY
    k = a.kare.crop((0, a.ust_kirp, a.kare.width, a.kare.height - a.ust_kirp))
    ch = float(k.height)
    if a.kutu:
        ch /= min(max(ch * 9 / 16 * araba_gen / (a.kutu[2] - a.kutu[0]), 1.0), en_fazla_zoom)
        cx, cy = (a.kutu[0] + a.kutu[2]) / 2, (a.kutu[1] + a.kutu[3]) / 2 - a.ust_kirp
    else:
        cx, cy = k.width / 2, k.height * 0.6
    cw = ch * 9 / 16
    x0 = min(max(cx - cw / 2, 0), k.width - cw)
    y0 = min(max(cy - ch * 0.6, 0), k.height - ch)
    return k.crop((round(x0), round(y0), round(x0 + cw), round(y0 + ch))).resize((W, H), Image.LANCZOS)


def _canlandir(im: Image.Image) -> Image.Image:
    """Renk/kontrast artışı, kenar vinyeti ve üstte yazı için koyu geçiş."""
    W, H = im.size
    im = ImageEnhance.Contrast(ImageEnhance.Color(im).enhance(1.3)).enhance(1.12)
    y = np.linspace(0, 1, H)[:, None]
    x = np.linspace(-1, 1, W)[None, :]
    vinyet = 1 - 0.35 * np.clip(x ** 2 + ((y - 0.55) * 1.6) ** 2 - 0.25, 0, 1)
    ust = 1 - 0.65 * np.clip(1 - (y - 0.08) / 0.30, 0, 1)
    return Image.fromarray((np.asarray(im, float) * (vinyet * ust)[:, :, None]).clip(0, 255).astype("uint8"))


def kapak_ciz_dikey(a: Aday, satirlar: list[str], vurgu: int = 0, mim: Image.Image | None = None) -> Image.Image:
    """1080x1920 Short kapağı: kare tüm kapağı kaplar (canlandırılmış), üstte konturlu yazı, sol altta logo.
    Yazı ve logo KISA_GORUNUR bandında: kanal sayfası Short kapağını 2:3 kırpar."""
    W, H = KAPAK_DIKEY
    g0, g1 = KISA_GORUNUR
    im = _canlandir(_dikey_kadraj(a)).convert("RGBA")
    im.alpha_composite(_yazi_katmani(KAPAK_DIKEY, satirlar, W * 0.21, g0 + 80, vurgu))
    lb, pay = round(W * 0.11), round(W * 0.04)
    im.alpha_composite(amblem(lb), (pay, g1 - lb - pay))
    _mim_yapistir(im, mim, round(W * 0.35), W - pay, g1 - pay)
    return im.convert("RGB")


def _kaydet(im: Image.Image, yol: Path) -> Path:
    yol.parent.mkdir(parents=True, exist_ok=True)
    im.save(yol, quality=92, optimize=True)  # YouTube sınırı 2 MB; 1280x720 JPEG bunun çok altında
    return yol


def short_kapak_yazisi(s: dict) -> list[str]:
    """Short kapağının satırları: `kapak`, yoksa üst yazı, yoksa başlık, yoksa ad."""
    return kapak_satirlari({**s, "baslik": s.get("ust_yazi") or s.get("baslik") or s["ad"].replace("_", " ")})


def _hazir_kapak(seans: Path, bolum: dict, hedef: Path) -> Path | None:
    """Planda `kapak_dosya` varsa onu hedefe kopyalar; yoksa None."""
    if not bolum.get("kapak_dosya"):
        return None
    kaynak = seans / bolum["kapak_dosya"]
    if not kaynak.exists():
        raise ValueError(f"kapak_dosya yok: {bolum['kapak_dosya']}")
    hedef.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(kaynak, hedef)
    return hedef


def kapak_uret(seans: Path, model=None, shorts: list[str] | None = None) -> list[Path]:
    """Derleme (varsa) ve her Short için kapak yazar; `shorts` verilirse yalnız o Shorts. Döner: yazılan dosyalar."""
    from tools.kurgu import MARKA_VARSAYILAN
    from tools.plan import derleme_parcalari
    from tools.yollar import dosya_adi
    from tools.plan import derleme_parcalari
    from tools.kanal import seans_oyunu
    seans = Path(seans)
    if model is None and seans_oyunu(seans).takip != "hareket":
        from tools.tespit import model_yukle
        model = model_yukle()
    plan = json_oku(seans / "kurgu.json")
    sonuc = []
    if plan.get("derleme") and not shorts and (hazir := _hazir_kapak(seans, plan, Y.uzun(seans) / "kapak.jpg")):
        sonuc.append(hazir)
    elif plan.get("derleme") and not shorts:
        kk = plan.get("kapak_kare")  # {"video", "zaman"}: kapak karesi elle (otomatik seçim yanlış aracı bulursa)
        kaynak = ([{"video": kk["video"], "bas": float(kk["zaman"]), "sure": 0.5}] if kk
                  else derleme_parcalari(plan, seans))
        a = en_iyi(adaylar(seans, kaynak, model, ekran=not kk))
        mim = mim_resmi(plan["kapak_mim"]) if plan.get("kapak_mim") else None
        sonuc.append(_kaydet(kapak_ciz(a, kapak_satirlari(plan), mim=mim), Y.uzun(seans) / "kapak.jpg"))
    for s in plan.get("shorts", []):
        if shorts and s["ad"] not in shorts:
            continue
        if hazir := _hazir_kapak(seans, s, Y.short(seans, s["ad"]) / "kapak.jpg"):
            sonuc.append(hazir)
            continue
        a = en_iyi(adaylar(seans, s["parcalar"], model, ekran=False, kare_sayisi=3))
        yazi = short_kapak_yazisi(s)
        mim = mim_resmi(s["kapak_mim"]) if s.get("kapak_mim") else None
        sonuc.append(_kaydet(kapak_ciz_dikey(a, yazi, mim=mim),
                             Y.short(seans, s["ad"]) / "kapak.jpg"))
    return sonuc


# --- Yükleme metni taslağı -------------------------------------------------------------------------------------

def _dk(sn: float) -> str:
    sn = int(sn)
    return f"{sn // 3600}:{sn % 3600 // 60:02d}:{sn % 60:02d}" if sn >= 3600 else f"{sn // 60:02d}:{sn % 60:02d}"


def bolum_hatalari(bolumler: list[tuple[float, str]], toplam: float) -> list[str]:
    """YouTube bölüm kuralları: ilk bölüm 00:00, en az 3 bölüm, her biri ≥10 sn. Boş liste = geçerli."""
    hata = []
    if not bolumler or bolumler[0][0] != 0:
        hata.append("ilk bölüm 00:00'da başlamalı")
    if len(bolumler) < 3:
        hata.append("en az 3 bölüm gerekli")
    sinirlar = [t for t, _ in bolumler] + [toplam]
    hata += [f"{ad} ({_dk(t)}) 10 sn'den kısa" for (t, ad), son in zip(bolumler, sinirlar[1:]) if son - t < 10]
    return hata


def _konusma(seans: Path, p: dict, sinir: int = 300) -> str:
    from tools.kelimeler import kelimeleri_oku
    bas, son = float(p["bas"]), float(p["bas"]) + float(p["sure"])
    kel = sorted((k for iz in (0, 1) for k in kelimeleri_oku(seans, Path(p["video"]).stem, iz) if bas <= k.bas < son),
                 key=lambda k: k.bas)
    metin = " ".join(k.metin for k in kel)
    return metin if len(metin) <= sinir else metin[:sinir].rsplit(" ", 1)[0] + " …"


def _sure(p: dict) -> float:
    from tools.cizelge import ek_suresi
    sn = round(float(p["sure"]) * (2 if p.get("yavas") else 1) * 60) / 60
    return sn + ek_suresi(p)


def youtube_bolumleri(plan: dict, seans: Path) -> list[str]:
    """Konuşma bölümlerinden kurulmuş derlemenin YouTube bölüm listesi (`00:00 Başlık`). Başlangıçlar son videonun
    zaman çizgisinde (giriş ve nefesler dahil); ilk bölüm 00:00'dan sayılır (giriş klibi ayrı bölüm olamayacak kadar
    kısa). YouTube kuralları (`bolum_hatalari`) sağlanmazsa ya da bölümlü parça yoksa boş liste."""
    from tools.kurgu import MARKA_VARSAYILAN
    from tools.plan import derleme_parcalari
    from tools.bolumler import BolumHatasi, bolumleri_oku
    from tools.marka_video import BITIS_SN, GIRIS_SN
    parcalar = derleme_parcalari(plan, seans) if plan.get("derleme") else []
    if not any(p.get("bolum") is not None for p in parcalar):
        return []
    try:
        basliklar = {b.no: b.baslik for b in bolumleri_oku(seans)}
    except (BolumHatasi, FileNotFoundError):
        return []
    t = GIRIS_SN if plan.get("giris", MARKA_VARSAYILAN) else 0.0
    liste: list[tuple[float, str]] = []
    onceki = None
    for p in parcalar:
        no = p.get("bolum")
        if no is not None and no != onceki:
            liste.append((t, basliklar.get(no, f"Bölüm {no}")))
            onceki = no
        t += _sure(p)
    if plan.get("bitis", MARKA_VARSAYILAN):
        t += BITIS_SN
    liste[0] = (0.0, liste[0][1])
    return [] if bolum_hatalari(liste, t) else [f"{_dk(a)} {ad}" for a, ad in liste]


TASLAK_ISARETI = "# Otomatik taslak"  # bu başlığın üstü elle yazılan yayın metni; motor yalnız altını yeniler


def _korunarak(yol: Path, taslak: str) -> str:
    """Elle yazılan kısım korunur: işaret başlığı varsa yalnız altı yenilenir; işaretsiz elle dosyaya taslak
    eklenir; dosya yoksa ya da yalnız eski otomatik taslaksa taslak tek başına yazılır."""
    if not yol.exists():
        return taslak
    eski = yol.read_text(encoding="utf-8")
    satirlar = eski.splitlines()
    for i, s in enumerate(satirlar):
        if s.startswith(TASLAK_ISARETI):
            return "\n".join(satirlar[:i + 1]) + "\n\n" + taslak
    if eski.startswith("# Yayın taslağı"):
        return taslak
    return eski.rstrip("\n") + f"\n\n---\n\n{TASLAK_ISARETI}\n\n" + taslak


def taslak_yaz(seans: Path) -> Path:
    """3 - Yükle/yayın metinleri.md (elle yazılan kısım korunur, bkz. `_korunarak`): derlemenin zaman çizelgesi (giriş/bitiş dahil, son videoyla aynı) ve parça
    konuşmaları, Shorts konuşmaları, künye ve sabit metinler. Claude bundan yayin.md yazar."""
    from tools.kurgu import MARKA_VARSAYILAN
    from tools.plan import derleme_parcalari
    from tools.marka_video import BITIS_SN, GIRIS_SN
    seans = Path(seans)
    plan = json_oku(seans / "kurgu.json")
    kunye = (plan.get("muzik") or {}).get("kunye")
    s = [f"# Yayın taslağı — {plan['baslik']}", "",
         "Claude bu taslaktan `yayin.md` yazar: 3 başlık önerisi, açıklama, bölümler, etiketler, Shorts metinleri.",
         "Bölüm kuralı: ilk bölüm 00:00, en az 3 bölüm, her biri en az 10 sn (`tools.yayin.bolum_hatalari`).", ""]
    if plan.get("derleme"):
        t, satir = 0.0, []
        if plan.get("giris", MARKA_VARSAYILAN):
            satir.append(f"- {_dk(t)} giriş")
            t += GIRIS_SN
        for i, p in enumerate(derleme_parcalari(plan, seans), 1):
            satir.append(f"- {_dk(t)} parça {i} ({_sure(p):.1f} sn): {_konusma(seans, p) or '(konuşma yok)'}")
            t += _sure(p)
        if plan.get("bitis", MARKA_VARSAYILAN):
            satir.append(f"- {_dk(t)} bitiş")
            t += BITIS_SN
        s += [f"## Derleme (toplam {_dk(t)})", "", *satir, ""]
        if yb := youtube_bolumleri(plan, seans):  # konuşma bölümlerinden; açıklamaya olduğu gibi girer
            s += ["## YouTube bölümleri", "", *yb, ""]
    for sh in plan.get("shorts", []):
        s += [f"## Short: {sh['ad']}", ""] + [f"- {_konusma(seans, p) or '(konuşma yok)'}" for p in sh["parcalar"]]
        if k := (sh.get("muzik", plan.get("muzik")) or {}).get("kunye"):  # videoda yok, açıklamaya girer
            s.append(f"- Açıklamaya: {k}")
        s.append("")
    yollar = ([Y.uzun(seans) / "kapak.jpg"] if plan.get("derleme") else []) + [
        Y.short(seans, sh["ad"]) / "kapak.jpg" for sh in plan.get("shorts", [])]
    kapaklar = [y.relative_to(Y.yukle(seans)).as_posix() for y in yollar if y.exists()]  # yalnız plandakiler
    from tools.kanal import seans_oyunu
    o = seans_oyunu(seans)
    s += ["## Sabit", "", f"- Oyun: {o.ad}", f"- Müzik künyesi: {kunye or '(müzik yok)'}",
          f"- Etiket tabanı: {', '.join(o.etiketler)}", f"- Hashtag tabanı: {' '.join(o.hashtag)}",
          f"- Kapaklar: {', '.join(kapaklar) or '(henüz üretilmedi)'}", ""]
    yol = Y.yukle(seans) / Y.YAYIN
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(_korunarak(yol, "\n".join(s)), encoding="utf-8")
    return yol


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("seans", type=Path)
    a = ap.parse_args()
    for y in kapak_uret(a.seans):
        print(y)
    print(taslak_yaz(a.seans))

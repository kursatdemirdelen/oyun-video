"""YouTube kanal kapağı (2560x1440) ve profil resmi.

YouTube her cihazda yalnız ortadaki 1546x423'ü kesin gösterir (masaüstünde ortadaki 2560x423'lük bant görünür);
bütün yazı bu alanın içinde kalır. Kapak türleri:
- kapak: seçilen kanal kapağı (logo + eğik ad, duman ve lastik izi);
- ekran: oyun ekran görüntüsüyle kapak (düzen sag: araba sağda, yazı solda; tam: foto kaplar, yazı ortada);
- foto: kayıttan bir kare, karartma, kanal adı;
- sade: fotoğrafsız koyu zemin, kanalın şerit renklerinde ince öğeler (stiller: orta, serit, cizgi, marka).

    python -m tools.kapak kapak <hedef.png> [--kontrol]
    python -m tools.kapak ekran <goruntu.jpg> <hedef.png> --araba X0 Y0 X1 Y1 [--duzen sag|tam] [--kontrol]
    python -m tools.kapak foto <video> <saniye> <hedef.png> [--kutu X0 Y0 GENISLIK] [--hiza sol|orta|sag]
    python -m tools.kapak sade <stil> <hedef.png> [--kontrol]
    python -m tools.kapak profil <hedef.png> [--boy 800]
    python -m tools.kapak filigran <hedef.png> [--boy 150]
"""
from __future__ import annotations

import argparse
import io
import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from tools.ortak import FF, FONT

BOYUT = (2560, 1440)
_GW, _GH = 1546, 423
GUVENLI = ((BOYUT[0] - _GW) // 2, (BOYUT[1] - _GH) // 2, (BOYUT[0] + _GW) // 2, (BOYUT[1] + _GH) // 2)
MASAUSTU = (0, GUVENLI[1], BOYUT[0], GUVENLI[3])
AD_PUNTO, ETIKET_PUNTO, SLOGAN_PUNTO = 210, 60, 58
ETIKET_ARALIK = 18      # slogan harf aralığı (px)
IC_PAY = 24             # yazı ile güvenli alan kenarı arasındaki en az boşluk
KARARTMA = 0.72        # arka plan parlaklık çarpanı


def kare_al(video: Path, saniye: float) -> Image.Image:
    cikti = subprocess.run([FF, "-v", "error", "-ss", f"{saniye:.3f}", "-i", str(video), "-frames:v", "1",
                            "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, check=True).stdout
    return Image.open(io.BytesIO(cikti)).convert("RGB")


def arka_plan(kare: Image.Image, kirp: int = 0,
              kutu: tuple[int, int, int] | None = None) -> Image.Image:
    """Üst/alt `kirp` px'lik şeridi (performans göstergesi) atıp kareyi kapak boyutunu kaplayacak şekilde ölçekler.
    `kutu` = (x0, y0, genişlik) kaynak karede 16:9 bir bölge seçer (yakınlaştırma); kareden taşarsa içeri kaydırılır."""
    W, H = kare.size
    kare = kare.crop((0, kirp, W, H - kirp))
    if kutu:
        x0, y0, w = kutu
        w = min(w, kare.width, round(kare.height * 16 / 9))
        h = round(w * 9 / 16)
        x0 = min(max(0, x0), kare.width - w)
        y0 = min(max(0, y0 - kirp), kare.height - h)
        kare = kare.crop((x0, y0, x0 + w, y0 + h))
    olcek = max(BOYUT[0] / kare.width, BOYUT[1] / kare.height)
    kare = kare.resize((round(kare.width * olcek), round(kare.height * olcek)), Image.LANCZOS)
    x, y = (kare.width - BOYUT[0]) // 2, (kare.height - BOYUT[1]) // 2
    return kare.crop((x, y, x + BOYUT[0], y + BOYUT[1]))


def _metin_boyu(font: ImageFont.FreeTypeFont, metin: str, aralik: int = 0) -> tuple[int, int, int]:
    x0, y0, x1, y1 = font.getbbox(metin)
    return x1 - x0 + aralik * max(0, len(metin) - 1), y1 - y0, y0


def _sigdir(metin: str, punto: int, genislik: int, aralik: int = 0) -> ImageFont.FreeTypeFont:
    while True:
        font = ImageFont.truetype(FONT, punto)
        if _metin_boyu(font, metin, aralik)[0] <= genislik or punto <= 12:
            return font
        punto -= 2


def _yaz(ciz: ImageDraw.ImageDraw, x: int, y: int, metin: str, font, renk, aralik: int = 0) -> None:
    if not aralik:
        ciz.text((x, y), metin, font=font, fill=renk)
        return
    for harf in metin:
        ciz.text((x, y), harf, font=font, fill=renk)
        x += font.getbbox(harf)[2] - font.getbbox(harf)[0] + aralik if harf != " " else font.getlength(" ") + aralik


def _x(w: int, hiza: str) -> int:
    if hiza == "sol":
        return GUVENLI[0] + IC_PAY
    if hiza == "sag":
        return GUVENLI[2] - IC_PAY - w
    return (BOYUT[0] - w) // 2


def kapak_ciz(arka: Image.Image, ad: str, etiket: str, slogan: str,
              hiza: str = "orta") -> tuple[Image.Image, tuple[int, int, int, int]]:
    """Kapağı çizer; (görsel, yazının kapladığı kutu) döner. `hiza`: yazı bloğu güvenli alanın solu/ortası/sağı."""
    if hiza not in ("sol", "orta", "sag"):
        raise ValueError(f"Bilinmeyen hiza: {hiza!r}")
    taban = ImageEnhance.Contrast(ImageEnhance.Color(arka.convert("RGB")).enhance(1.2)).enhance(1.1)
    taban = Image.eval(taban, lambda v: round(v * KARARTMA))

    genislik = _GW - 2 * IC_PAY
    f_ad = _sigdir(ad, AD_PUNTO, genislik)
    f_et = _sigdir(etiket, ETIKET_PUNTO, genislik, ETIKET_ARALIK)
    f_sl = _sigdir(slogan, SLOGAN_PUNTO, genislik)
    satirlar = [(m, f, r, a, b) for m, f, r, a, b in
                [(ad, f_ad, (255, 255, 255), 0, 34), (etiket, f_et, vurgu_rengi(), ETIKET_ARALIK, 30),
                 (slogan, f_sl, (235, 235, 235), 0, 0)] if m.strip()]  # boş satır (ör. slogan yok) çizilmez
    bosluk = [b for *_, b in satirlar[:-1]]
    satirlar = [s[:4] for s in satirlar]
    boylar = [_metin_boyu(f, m, a) for m, f, _, a in satirlar]
    toplam = sum(h for _, h, _ in boylar) + sum(bosluk)
    y = (BOYUT[1] - toplam) // 2

    blok = max(w for w, _, _ in boylar)
    bx = _x(blok, hiza)
    yazi = Image.new("RGBA", BOYUT, (0, 0, 0, 0))
    ciz = ImageDraw.Draw(yazi)
    for i, ((metin, font, renk, aralik), (w, h, ust)) in enumerate(zip(satirlar, boylar)):
        x = bx + {"sol": 0, "orta": (blok - w) // 2, "sag": blok - w}[hiza]
        _yaz(ciz, x - font.getbbox(metin)[0], y - ust, metin, font, renk, aralik)
        y += h + (bosluk[i] if i < len(bosluk) else 0)
    kutu = yazi.getchannel("A").getbbox()

    # Yazının arkasında yumuşak koyu leke: açık gökyüzünde de okunur.
    leke = Image.new("L", BOYUT, 0)
    kx0, ky0, kx1, ky1 = kutu
    ImageDraw.Draw(leke).ellipse((kx0 - 160, ky0 - 80, kx1 + 160, ky1 + 80), fill=130)
    leke = leke.filter(ImageFilter.GaussianBlur(120))
    taban = Image.composite(Image.new("RGB", BOYUT, (0, 0, 0)), taban, leke)

    golge = Image.new("RGBA", BOYUT, (0, 0, 0, 0))
    golge.putalpha(yazi.getchannel("A").point(lambda a: round(a * 0.8)).filter(ImageFilter.GaussianBlur(10)))
    sonuc = taban.convert("RGBA")
    sonuc.alpha_composite(golge, (0, 6))
    sonuc.alpha_composite(yazi)
    return sonuc.convert("RGB"), kutu


def kontrol_ciz(im: Image.Image) -> Image.Image:
    """Yüklenmeyecek kontrol kopyası: masaüstü bandı (mavi) ve her cihazda görünen güvenli alan (kırmızı)."""
    im = im.copy()
    ciz = ImageDraw.Draw(im)
    ciz.rectangle(MASAUSTU, outline=(0, 160, 255), width=6)
    ciz.rectangle(GUVENLI, outline=(255, 40, 40), width=6)
    return im


# --- Sade (fotoğrafsız) kapaklar -------------------------------------------------------------------------------



def serit_renkleri() -> list[tuple[int, int, int]]:
    """Kanalın üç şerit rengi (kanal.json `renkler.serit`), çağrı anında okunur."""
    from tools.kanal import kanal
    return list(kanal().serit)


def vurgu_rengi() -> tuple[int, int, int]:
    """Kanalın vurgu rengi (etiket, sayaç, kapak yazısı), çağrı anında okunur."""
    from tools.kanal import kanal
    return kanal().vurgu


def _ad(ad: str | None) -> str:
    from tools.kanal import kanal
    return ad or kanal().ad


def _slogan(etiket: str | None) -> str:
    from tools.kanal import kanal
    return kanal().slogan if etiket is None else etiket
BAHN = "C:/Windows/Fonts/bahnschrift.ttf"
_SS = 2                  # iki kat çizip küçült: kenarlar pürüzsüz
AMBLEM_PAY = 0.06        # amblem çerçevesinin kare kenarına uzaklığı (oran)
BEYAZ, GRI, CIZGI = (245, 245, 247), (150, 154, 162), (70, 74, 82)
PROFIL_ZEMIN = (14, 15, 18)
SADE_STILLER = ("orta", "serit", "cizgi", "marka")


def _bfont(boy: float, stil: str) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(BAHN, round(boy * _SS))
    f.set_variation_by_name(stil)
    return f


def grafik_zemin(boyut: tuple[int, int] = BOYUT) -> Image.Image:
    """Dikey degrade + ortada hafif ışık; renk basamağı (banding) görünmesin diye ince gren."""
    W, H = boyut
    y = np.linspace(0, 1, H)[:, None]
    x = np.linspace(-1, 1, W)[None, :]
    yy = np.linspace(-1, 1, H)[:, None]
    isik = np.clip(1 - np.sqrt((x * 0.8) ** 2 + (yy * 1.6) ** 2), 0, 1) ** 2 * 14
    ust, alt = (22, 24, 29), (8, 9, 11)
    renk = np.stack([ust[i] * (1 - y) + alt[i] * y + isik for i in range(3)], -1)
    renk += np.random.default_rng(7).normal(0, 1.4, renk.shape)
    return Image.fromarray(np.clip(renk, 0, 255).astype(np.uint8))


def _gen(metin: str, f: ImageFont.FreeTypeFont, aralik: float) -> float:
    """Harf aralıklı metnin son boyuttaki genişliği."""
    return (sum(f.getlength(h) for h in metin) + aralik * _SS * (len(metin) - 1)) / _SS


def _yuk(metin: str, f: ImageFont.FreeTypeFont) -> float:
    b = f.getbbox(metin)
    return (b[3] - b[1]) / _SS


def _satir(d: ImageDraw.ImageDraw, x: float, y: float, metin: str, f, renk, aralik: float = 0) -> None:
    """Metnin görünen kutusunun sol üstü (x, y) olacak şekilde (son boyut px) harf aralıklı yazar."""
    b = f.getbbox(metin)
    cx, cy = x * _SS - b[0], y * _SS - b[1]
    for h in metin:
        d.text((cx, cy), h, font=f, fill=renk)
        cx += f.getlength(h) + aralik * _SS


LOGO_N = 1200           # logo bu boyda çizilip küçültülür
EGIM = 0.12             # logo ve kapak yazılarının sağa eğimi (yatay kayma / yükseklik)


def _bahn(boy: float, stil: str) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(BAHN, round(boy))
    f.set_variation_by_name(stil)
    return f


def _metin_maske(metin: str, f: ImageFont.FreeTypeFont, aralik: float, eg: float = 0.0) -> Image.Image:
    """Harf aralıklı, isteğe bağlı sağa eğik metnin kırpılmış L maskesi."""
    b = f.getbbox(metin)
    gen = sum(f.getlength(h) for h in metin) + aralik * (len(metin) - 1)
    m = Image.new("L", (round(gen + b[3] + 40), b[3] + 40), 0)
    d = ImageDraw.Draw(m)
    x = 20 + b[3] * eg / 2
    for h in metin:
        d.text((x, 20), h, font=f, fill=255)
        x += f.getlength(h) + aralik
    if eg:
        m = m.transform(m.size, Image.AFFINE, (1, eg, -eg * m.height / 2, 0, 1, 0), Image.BICUBIC)
    return m.crop(m.getbbox())


def _yapistir(im: Image.Image, maske: Image.Image, x: float, y: float, renk) -> None:
    k = Image.new("RGBA", maske.size, renk + (0,))
    k.putalpha(maske)
    im.alpha_composite(k, (round(x), round(y)))


def _golgeli(k: Image.Image, r: float, guc: float, kay: tuple[int, int]) -> Image.Image:
    """k'nin altına yumuşak koyu gölge (alfa bulanık, kay kadar kaymış)."""
    g = Image.new("RGBA", k.size, (0, 0, 0, 0))
    g.putalpha(k.getchannel("A").point(lambda v: round(v * guc)).filter(ImageFilter.GaussianBlur(r)))
    o = Image.new("RGBA", k.size, (0, 0, 0, 0))
    o.alpha_composite(g, kay)
    o.alpha_composite(k)
    return o


def _m_yatay(d: ImageDraw.ImageDraw, x0: float, x1: float, y0: float, y1: float, renkler=None) -> None:
    u = (x1 - x0) / 3
    for i, r in enumerate(renkler or serit_renkleri()):
        d.rectangle((x0 + i * u, y0, x0 + (i + 1) * u, y1), fill=r)


@lru_cache(maxsize=4)
def _logo_ss(n: int, logo: str, alt: str, renkler: tuple) -> Image.Image:
    """Logo, n x n: köşeleri yuvarlak beyaz kare plaka; üstte eğik Bahnschrift SemiBold `logo` (kısa, ör. "DD"),
    altında ince şerit çubuğu, en altta aralıklı `alt` (kanal adının ilk sözcüğü). İçerik bloğu plakada ortalı."""
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle((0, 0, n - 1, n - 1), round(n * 0.10), fill=BEYAZ + (255,))
    dd = _metin_maske(logo or alt[:2], _bahn(n * 0.36, "SemiBold"), 0, EGIM)
    dd_g = n * 0.50
    dd = dd.resize((round(dd_g), round(dd.height * dd_g / dd.width)), Image.LANCZOS)
    ku = _metin_maske(alt, _bahn(n * 0.07, "Regular"), n * 0.042, EGIM)
    a1, mk, a2 = n * 0.075, n * 0.018, n * 0.055
    y = (n - (dd.height + a1 + mk + a2 + ku.height)) / 2
    kay = dd.height * EGIM  # eğik DD'nin tabanı sola kayık: alttakiler de o kadar sola
    _yapistir(im, dd, (n - dd.width) / 2, y, PROFIL_ZEMIN)
    ym = y + dd.height + a1
    gx0 = (n - dd_g) / 2 - kay * 0.5
    _m_yatay(ImageDraw.Draw(im), gx0, gx0 + dd_g, ym, ym + mk, renkler)
    _yapistir(im, ku, (n - ku.width) / 2 - kay * 0.6, ym + mk + a2, PROFIL_ZEMIN)
    return im


def amblem(boy: int) -> Image.Image:
    """Kanal logosu, boy x boy şeffaf köşeli PNG."""
    from tools.kanal import kanal
    k = kanal()
    alt = k.ad.split()[0] if k.ad.split() else k.ad
    return _logo_ss(LOGO_N, k.logo, alt, tuple(k.serit)).resize((boy, boy), Image.LANCZOS)


def _ortada_golgeli(boy: int, oran: float, r: float, guc: float, kay: tuple[int, int]) -> Image.Image:
    g = round(boy * oran)
    k = Image.new("RGBA", (boy, boy), (0, 0, 0, 0))
    k.alpha_composite(amblem(g), ((boy - g) // 2, (boy - g) // 2))
    return _golgeli(k, r, guc, kay)


def filigran(boy: int = 150) -> Image.Image:
    """YouTube marka filigranı (önerilen 150x150, şeffaf PNG): logo kareyi neredeyse doldurur; açık sahnelerde
    de seçilsin diye hafif gölgeli."""
    return _ortada_golgeli(boy, 0.94, 2, 0.45, (1, 1))


def profil_resmi(boy: int = 800) -> Image.Image:
    """Profil resmi: koyu grafit zeminde gölgeli logo; YouTube'un daire kırpmasında köşeler kesilmesin diye
    %62 boyda."""
    z = grafik_zemin((boy, boy)).convert("RGBA")
    z.alpha_composite(_ortada_golgeli(boy, 0.62, boy * 0.015, 0.7, (0, round(boy * 0.01))))
    return z.convert("RGB")


def _stil_orta(ic_im, sus_im, ad, etiket):
    ic, sus = ImageDraw.Draw(ic_im), ImageDraw.Draw(sus_im)
    f_ad, f_et = _bfont(170, "SemiBold"), _bfont(40, "Regular")
    ad_h, et_h = _yuk(ad, f_ad), _yuk(etiket, f_et)
    y = (BOYUT[1] - (ad_h + 46 + 8 + 40 + et_h)) / 2
    _satir(ic, (BOYUT[0] - _gen(ad, f_ad, 22)) / 2, y, ad, f_ad, BEYAZ, 22)
    y += ad_h + 46
    for i, r in enumerate(serit_renkleri()):  # kısa M çubuğu
        x = BOYUT[0] / 2 - 90 + i * 60
        ic.rectangle((x * _SS, y * _SS, (x + 60) * _SS - 1, (y + 8) * _SS - 1), fill=r)
    _satir(ic, (BOYUT[0] - _gen(etiket, f_et, 16)) / 2, y + 8 + 40, etiket, f_et, GRI, 16)


def _stil_serit(ic_im, sus_im, ad, etiket):
    ic, sus = ImageDraw.Draw(ic_im), ImageDraw.Draw(sus_im)
    W, H = BOYUT
    for i, r in enumerate(serit_renkleri()):  # kapağı boydan kesen ince eğik şeritler
        x = 1960 + i * 30
        sus.polygon([(x * _SS, 0), ((x + 16) * _SS, 0), ((x + 16 - 380) * _SS, H * _SS), ((x - 380) * _SS, H * _SS)],
                    fill=r)
    f_ad, f_et = _bfont(190, "Bold"), _bfont(42, "Regular")
    ad_h, et_h = _yuk(ad, f_ad), _yuk(etiket, f_et)
    x = GUVENLI[0] + 40
    y = (H - (ad_h + 36 + et_h)) / 2
    _satir(ic, x, y, ad, f_ad, BEYAZ, 10)
    _satir(ic, x + 2, y + ad_h + 36, etiket, f_et, serit_renkleri()[0], 18)


def _stil_cizgi(ic_im, sus_im, ad, etiket):
    ic, sus = ImageDraw.Draw(ic_im), ImageDraw.Draw(sus_im)
    W, H = BOYUT
    f_ad, f_et = _bfont(160, "SemiBold Condensed"), _bfont(38, "Regular")
    ad_h, et_h = _yuk(ad, f_ad), _yuk(etiket, f_et)
    y = (H - (ad_h + 34 + et_h)) / 2
    w = _gen(ad, f_ad, 30)
    _satir(ic, (W - w) / 2, y, ad, f_ad, BEYAZ, 30)
    orta_y = y + ad_h / 2
    for yon in (-1, 1):  # yazının iki yanında bandı geçen ince çizgi; yazıya yakın uçta M renkleri
        ic_x, dis_x = W / 2 + yon * (w / 2 + 70), W / 2 + yon * 1150
        a, b = sorted((ic_x, dis_x))
        sus.rectangle((a * _SS, (orta_y - 1) * _SS, b * _SS, (orta_y + 1) * _SS), fill=CIZGI)
        for i, r in enumerate(serit_renkleri()):
            x0 = ic_x + yon * i * 34
            a, b = sorted((x0, x0 + yon * 30))
            sus.rectangle((a * _SS, (orta_y - 3) * _SS, b * _SS, (orta_y + 3) * _SS), fill=r)
    _satir(ic, (W - _gen(etiket, f_et, 20)) / 2, y + ad_h + 34, etiket, f_et, GRI, 20)


def _stil_marka(ic_im, sus_im, ad, etiket):
    ic, sus = ImageDraw.Draw(ic_im), ImageDraw.Draw(sus_im)
    W, H = BOYUT
    a_boy, bos, ayrac = 240, 60, 3  # amblem karesi; çerçeve %6 içeride
    f_ad, f_et = _bfont(150, "SemiBold"), _bfont(38, "Regular")
    toplam = a_boy + 2 * bos + ayrac + max(_gen(ad, f_ad, 16), _gen(etiket, f_et, 16))
    x = (W - toplam) / 2
    ay = (H - a_boy) / 2
    ic_im.alpha_composite(amblem(a_boy * _SS), (round(x * _SS), round(ay * _SS)))
    x += a_boy + bos
    ic.rectangle((x * _SS, (ay + a_boy * AMBLEM_PAY) * _SS, (x + ayrac) * _SS, (ay + a_boy * (1 - AMBLEM_PAY)) * _SS),
                 fill=CIZGI)
    x += ayrac + bos
    ad_h, et_h = _yuk(ad, f_ad), _yuk(etiket, f_et)
    y = (H - (ad_h + 34 + et_h)) / 2
    _satir(ic, x, y, ad, f_ad, BEYAZ, 16)
    _satir(ic, x + 2, y + ad_h + 34, etiket, f_et, serit_renkleri()[0], 16)


_STIL = {"orta": _stil_orta, "serit": _stil_serit, "cizgi": _stil_cizgi, "marka": _stil_marka}


def sade_kapak(stil: str, ad: str | None = None,
               etiket: str | None = None) -> tuple[Image.Image, tuple[int, int, int, int]]:
    """Fotoğrafsız kapak; (görsel, içeriğin — yazı/amblem — kutusu) döner. Süs öğeleri (boydan şerit, yan
    çizgiler) bilerek güvenli alanın dışına taşar ve kutuya girmez."""
    if stil not in _STIL:
        raise ValueError(f"Bilinmeyen stil: {stil!r} (geçerli: {', '.join(SADE_STILLER)})")
    ic = Image.new("RGBA", (BOYUT[0] * _SS, BOYUT[1] * _SS), (0, 0, 0, 0))
    sus = Image.new("RGBA", ic.size, (0, 0, 0, 0))
    _STIL[stil](ic, sus, _ad(ad), _slogan(etiket))
    ic, sus = ic.resize(BOYUT, Image.LANCZOS), sus.resize(BOYUT, Image.LANCZOS)
    taban = grafik_zemin().convert("RGBA")
    taban.alpha_composite(sus)
    taban.alpha_composite(ic)
    return taban.convert("RGB"), ic.getchannel("A").getbbox()


# --- Kanal kapağı (seçilen tasarım) ----------------------------------------------------------------------------

def _gurultu(rng: np.random.Generator, h: int, w: int, olcek: int) -> np.ndarray:
    """0-1 aralığında yumuşak gürültü: kaba rastgele ızgara, bicubic büyütülür."""
    n = rng.normal(0, 1, (max(2, h // olcek), max(2, w // olcek)))
    n = Image.fromarray(((n - n.min()) / np.ptp(n) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    return np.asarray(n).astype(float) / 255


def duman(boyut: tuple[int, int] = BOYUT, isik: tuple[float, float] = (0.5, 0.5), guc: float = 0.45) -> Image.Image:
    """Arkadan ışık alan silik lastik dumanı (RGB): ışığa yakın yerde açılır, kenarlarda kararır."""
    w, h = boyut
    rng = np.random.default_rng(12)
    d = sum(_gurultu(rng, h, w, o) * k for o, k in ((340, 0.5), (150, 0.3), (60, 0.14), (20, 0.06)))
    d = np.clip((d - 0.36) * 1.9, 0, 1)
    xx = np.linspace(0, 1, w)[None, :]
    yy = np.linspace(0, 1, h)[:, None]
    hale = np.exp(-(((xx - isik[0]) / 0.42) ** 2 + ((yy - isik[1]) / 0.32) ** 2) * 1.6)
    a = d * (10 + 70 * hale) * guc + hale * 16 * guc + 3
    a *= 0.55 + 0.45 * np.clip(1 - (((xx - 0.5) / 0.8) ** 2 + ((yy - 0.5) / 0.9) ** 2), 0, 1)  # vinyet
    a += rng.normal(0, 1.4, (h, w))
    return Image.fromarray(np.dstack([a, a, a * 1.03]).clip(0, 255).astype(np.uint8))


def lastik_izi(z: Image.Image) -> Image.Image:
    """Tek, uzun, asimetrik drift kavisi: alttan sağa açılan paralel iki koyu iz, uca doğru kalınlaşır."""
    w, h = z.size
    m = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(m)
    cx, cy, r = 0.78 * w, 2.05 * h, 1.62 * h
    for ek in (0, 0.05 * h):
        rr = r + ek
        for a0 in np.arange(232, 284, 1.0):
            t = (a0 - 232) / 52
            d.arc((cx - rr, cy - rr, cx + rr, cy + rr), a0, a0 + 1.2, fill=round(70 * (0.35 + 0.65 * t)),
                  width=max(2, round(h * 0.026 * (0.45 + 0.55 * t))))
    m = m.filter(ImageFilter.GaussianBlur(6))
    rng = np.random.default_rng(31)
    doku = np.asarray(Image.fromarray((rng.random((h, w)) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)))
    m = Image.fromarray((np.asarray(m) * (0.6 + 0.4 * doku / 255)).astype(np.uint8))
    z = z.convert("RGBA")
    z.paste(Image.new("RGBA", (w, h), (6, 6, 7, 255)), (0, 0), m)
    return z


def _marka_blok(k: Image.Image, x0: float, cy: float, ps: int, punto: float, ara: float, ad: str, etiket: str,
                cizgi_renk=(120, 124, 132, 170), et_renk=(170, 174, 182)) -> float:
    """k üstüne logo | eğik ince ayraç | eğik ad ve altında etiket çizer; x0 sol kenar, cy dikey orta.
    `x0` None ise blok yatayda ortalanır. Bloğun genişliğini döner."""
    ad_m = _metin_maske(ad, _bahn(punto, "SemiBold"), punto * 0.06, EGIM)
    et_m = _metin_maske(etiket, _bahn(punto * 0.253, "Regular"), punto * 0.127, EGIM)
    cizgi = 2
    gen = ps + 2 * ara + cizgi + ad_m.width
    if x0 is None:
        x0 = (k.width - gen) / 2
    y0 = cy - ps / 2
    k.alpha_composite(amblem(ps), (round(x0), round(y0)))
    xs = x0 + ps + ara + EGIM * ps / 2
    ImageDraw.Draw(k).line((xs, y0 + ps / 6, xs - EGIM * ps * 2 / 3, y0 + ps * 5 / 6), fill=cizgi_renk, width=cizgi)
    tx = x0 + ps + 2 * ara + cizgi
    bosluk = round(punto * 0.227)
    ty = cy - (ad_m.height + bosluk + et_m.height) / 2
    _yapistir(k, ad_m, tx, ty, (246, 246, 248))
    _yapistir(k, et_m, tx + 4, ty + ad_m.height + bosluk, et_renk)
    return gen


def kanal_kapagi(ad: str | None = None,
                 etiket: str | None = None) -> tuple[Image.Image, tuple[int, int, int, int]]:
    """Seçilen kanal kapağı; (görsel, içerik kutusu) döner. Koyu grafit zemin, silik duman ve lastik izi;
    solda logo, eğik ince ayraç, sağda eğik ad ve altında etiket. İçerik güvenli alanda, dikeyde ortalı."""
    z = lastik_izi(ImageChops.lighter(grafik_zemin(), duman()))
    k = Image.new("RGBA", BOYUT, (0, 0, 0, 0))
    _marka_blok(k, None, BOYUT[1] / 2, 240, 150, 90, _ad(ad), _slogan(etiket))
    kutu = k.getchannel("A").getbbox()
    z.alpha_composite(_golgeli(k, 18, 0.8, (0, 10)))
    return z.convert("RGB"), kutu


FOTO_DUZENLER = ("sag", "tam")


def _yumusak(t: np.ndarray) -> np.ndarray:
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def _foto_sag(foto: Image.Image, araba, k: Image.Image, ad: str, etiket: str) -> Image.Image:
    """Araba sağda, çevresinde oval yumuşak geçiş, sola doğru koyu grafit; orta ton. Yazı solda."""
    W, H = BOYUT
    fw, fh = foto.size
    cw, ch = (araba[2] - araba[0]) * fw, (araba[3] - araba[1]) * fh
    s = min(600 / ch, 900 / cw)  # araba en çok 600 px yüksek, 900 px geniş
    f = foto.resize((round(fw * s), round(fh * s)), Image.LANCZOS)
    f = ImageEnhance.Brightness(ImageEnhance.Contrast(f).enhance(1.06)).enhance(0.74)
    cx, cy = 1880, 730
    ox = round(cx - (araba[0] + araba[2]) / 2 * f.width)
    oy = round(cy - (araba[1] + araba[3]) / 2 * f.height)
    katman = Image.new("RGB", BOYUT)
    katman.paste(f, (ox, oy))
    xx = np.arange(W, dtype=float)[None, :]
    yy = np.arange(H, dtype=float)[:, None]
    ken = 120  # fotoğrafın kendi kenarında geçiş
    m = (_yumusak((xx - ox) / ken) * _yumusak((ox + f.width - xx) / ken)
         * _yumusak((yy - oy) / ken) * _yumusak((oy + f.height - yy) / ken))
    r = np.sqrt(((xx - cx) / (cw * s * 0.95)) ** 2 + ((yy - cy) / (ch * s * 1.05)) ** 2)
    m = m * _yumusak((1.25 - r) / 0.75) * _yumusak((xx - 1300) / 450)  # oval ışık, sola karartma
    z = Image.composite(katman, grafik_zemin(), Image.fromarray((m * 255).astype(np.uint8)))
    _marka_blok(k, GUVENLI[0] + 23, H / 2, 180, 106, 50, ad, etiket, (150, 154, 162, 190), (190, 194, 202))
    return z


def _foto_tam(foto: Image.Image, araba, k: Image.Image, ad: str, etiket: str) -> Image.Image:
    """Fotoğraf kapağı kaplar, araba ortada; güçlü karartma, solgun renk, yazının arkası ve köşeler daha koyu."""
    W, H = BOYUT
    fw, fh = foto.size
    ch = (araba[3] - araba[1]) * fh
    s = max(W / fw, min(660 / ch, 1.24 * W / fw))  # kaplar; araba yaklaşık 660 px, en çok %24 yakınlaşma
    f = foto.resize((round(fw * s), round(fh * s)), Image.LANCZOS)
    f = ImageEnhance.Color(f).enhance(0.35)
    f = ImageEnhance.Brightness(ImageEnhance.Contrast(f).enhance(1.1)).enhance(0.5)
    cx, cy = (araba[0] + araba[2]) / 2 * f.width, (araba[1] + araba[3]) / 2 * f.height
    x = int(np.clip(cx - W / 2, 0, f.width - W))
    y = int(np.clip(cy - H / 2, 0, f.height - H))
    z = f.crop((x, y, x + W, y + H))
    xx = np.linspace(-1, 1, W)[None, :]
    yy = np.linspace(-1, 1, H)[:, None]
    leke = np.exp(-((xx / 0.55) ** 2 + (yy / 0.28) ** 2)) * 0.45
    vin = 1 - 0.6 * np.clip(np.abs(yy) * 1.3 - 0.4, 0, 1) - 0.35 * np.clip(np.abs(xx) - 0.55, 0, 1)
    vin = vin * (1 - 0.7 * np.clip((np.abs(xx) - 0.8) * 5, 0, 1) * np.clip((np.abs(yy) - 0.75) * 4, 0, 1))
    z = Image.fromarray((np.asarray(z).astype(float) * (vin * (1 - leke))[..., None]).clip(0, 255).astype(np.uint8))
    _marka_blok(k, None, H / 2, 240, 150, 90, ad, etiket, (150, 154, 162, 190), (190, 194, 202))
    return z


def foto_kapak(foto: Image.Image, araba: tuple[float, float, float, float], duzen: str, ad: str | None = None,
               etiket: str | None = None) -> tuple[Image.Image, tuple[int, int, int, int]]:
    """Oyun ekran görüntüsüyle kanal kapağı; (görsel, içerik kutusu) döner. `araba`: arabanın karedeki kutusu
    (x0, y0, x1, y1; 0-1 oran). `duzen`: "sag" (araba sağda, yazı solda) ya da "tam" (foto kaplar, yazı ortada)."""
    if duzen not in FOTO_DUZENLER:
        raise ValueError(f"Bilinmeyen duzen: {duzen!r} (geçerli: {', '.join(FOTO_DUZENLER)})")
    k = Image.new("RGBA", BOYUT, (0, 0, 0, 0))
    z = (_foto_sag if duzen == "sag" else _foto_tam)(foto.convert("RGB"), araba, k, _ad(ad), _slogan(etiket)).convert("RGBA")
    kutu = k.getchannel("A").getbbox()
    z.alpha_composite(_golgeli(k, 16 if duzen == "sag" else 18, 0.85, (0, 8 if duzen == "sag" else 10)))
    return z.convert("RGB"), kutu


def _kaydet(im: Image.Image, hedef: Path, kontrol: bool) -> None:
    hedef.parent.mkdir(parents=True, exist_ok=True)
    im.save(hedef)
    if kontrol:
        kontrol_ciz(im).save(hedef.with_name(hedef.stem + "_kontrol.png"))
    print(hedef)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = p.add_subparsers(dest="tur", required=True)
    k = alt.add_parser("kapak", help="seçilen kanal kapağı")
    k.add_argument("hedef", type=Path)
    k.add_argument("--ad", help="varsayılan: kanal.json ad")
    k.add_argument("--etiket", help="varsayılan: kanal.json slogan")
    k.add_argument("--kontrol", action="store_true", help="yanına _kontrol.png de yaz")
    e = alt.add_parser("ekran", help="oyun ekran görüntüsüyle kapak")
    e.add_argument("goruntu", type=Path)
    e.add_argument("hedef", type=Path)
    e.add_argument("--araba", type=float, nargs=4, required=True, metavar=("X0", "Y0", "X1", "Y1"),
                   help="arabanın karedeki kutusu, 0-1 oran")
    e.add_argument("--duzen", choices=FOTO_DUZENLER, default="sag")
    e.add_argument("--kontrol", action="store_true", help="yanına _kontrol.png de yaz")
    f = alt.add_parser("foto", help="kayıttan kareli kapak")
    f.add_argument("video", type=Path)
    f.add_argument("saniye", type=float)
    f.add_argument("hedef", type=Path)
    f.add_argument("--ad", help="varsayılan: kanal.json ad")
    f.add_argument("--etiket", help="varsayılan: kanal.json slogan")
    f.add_argument("--slogan", default="", help="üçüncü satır; boşsa çizilmez")
    f.add_argument("--kutu", type=int, nargs=3, metavar=("X0", "Y0", "GENISLIK"),
                   help="kaynak karede 16:9 bölge (yakınlaştırma), kayıt pikseliyle")
    f.add_argument("--hiza", choices=("sol", "orta", "sag"), default="orta")
    f.add_argument("--kontrol", action="store_true", help="yanına _kontrol.png de yaz")
    s = alt.add_parser("sade", help="fotoğrafsız kapak")
    s.add_argument("stil", choices=SADE_STILLER)
    s.add_argument("hedef", type=Path)
    s.add_argument("--ad", help="varsayılan: kanal.json ad")
    s.add_argument("--etiket", help="varsayılan: kanal.json slogan")
    s.add_argument("--kontrol", action="store_true", help="yanına _kontrol.png de yaz")
    r = alt.add_parser("profil", help="amblemli profil resmi")
    r.add_argument("hedef", type=Path)
    r.add_argument("--boy", type=int, default=800)
    g = alt.add_parser("filigran", help="şeffaf marka filigranı (YouTube: 150x150)")
    g.add_argument("hedef", type=Path)
    g.add_argument("--boy", type=int, default=150)
    a = p.parse_args()
    if a.tur == "filigran":
        _kaydet(filigran(a.boy), a.hedef, False)
        return
    if a.tur == "kapak":
        _kaydet(kanal_kapagi(a.ad, a.etiket)[0], a.hedef, a.kontrol)
    elif a.tur == "ekran":
        _kaydet(foto_kapak(Image.open(a.goruntu), tuple(a.araba), a.duzen)[0], a.hedef, a.kontrol)
    elif a.tur == "foto":
        from tools.kanal import oyun
        arka = arka_plan(kare_al(a.video, a.saniye), oyun().ust_kirp, kutu=tuple(a.kutu) if a.kutu else None)
        _kaydet(kapak_ciz(arka, _ad(a.ad), _slogan(a.etiket), a.slogan, a.hiza)[0], a.hedef, a.kontrol)
    elif a.tur == "sade":
        _kaydet(sade_kapak(a.stil, a.ad, a.etiket)[0], a.hedef, a.kontrol)
    else:
        _kaydet(profil_resmi(a.boy), a.hedef, False)


if __name__ == "__main__":
    main()

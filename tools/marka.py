"""Kanalın görsel kimliği: renkler, logo, ad bloğu, zemin dokuları, eğik yazı. Kapaklar ve kanal girişi/bitişi kullanır."""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from tools.kanal import kanal

BOYUT = (2560, 1440)
def _ortada_golgeli(boy: int, oran: float, r: float, guc: float, kay: tuple[int, int]) -> Image.Image:
    g = round(boy * oran)
    k = Image.new("RGBA", (boy, boy), (0, 0, 0, 0))
    k.alpha_composite(amblem(g), ((boy - g) // 2, (boy - g) // 2))
    return golgeli(k, r, guc, kay)


def serit_renkleri() -> list[tuple[int, int, int]]:
    """Kanalın üç şerit rengi (kanal.json `renkler.serit`), çağrı anında okunur."""
    return list(kanal().serit)


def vurgu_rengi() -> tuple[int, int, int]:
    """Kanalın vurgu rengi (etiket, sayaç, kapak yazısı), çağrı anında okunur."""
    return kanal().vurgu


def _ad(ad: str | None) -> str:
    return ad or kanal().ad


def _slogan(etiket: str | None) -> str:
    return kanal().slogan if etiket is None else etiket
BAHN = "C:/Windows/Fonts/bahnschrift.ttf"
_SS = 2                  # iki kat çizip küçült: kenarlar pürüzsüz
AMBLEM_PAY = 0.06        # amblem çerçevesinin kare kenarına uzaklığı (oran)
BEYAZ, GRI, CIZGI = (245, 245, 247), (150, 154, 162), (70, 74, 82)
PROFIL_ZEMIN = (14, 15, 18)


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


LOGO_N = 1200           # logo bu boyda çizilip küçültülür
EGIM = 0.12             # logo ve kapak yazılarının sağa eğimi (yatay kayma / yükseklik)


def bahn(boy: float, stil: str) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(BAHN, round(boy))
    f.set_variation_by_name(stil)
    return f


def metin_maske(metin: str, f: ImageFont.FreeTypeFont, aralik: float, eg: float = 0.0) -> Image.Image:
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


def yapistir(im: Image.Image, maske: Image.Image, x: float, y: float, renk) -> None:
    k = Image.new("RGBA", maske.size, renk + (0,))
    k.putalpha(maske)
    im.alpha_composite(k, (round(x), round(y)))


def golgeli(k: Image.Image, r: float, guc: float, kay: tuple[int, int]) -> Image.Image:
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
    dd = metin_maske(logo or alt[:2], bahn(n * 0.36, "SemiBold"), 0, EGIM)
    dd_g = n * 0.50
    dd = dd.resize((round(dd_g), round(dd.height * dd_g / dd.width)), Image.LANCZOS)
    ku = metin_maske(alt, bahn(n * 0.07, "Regular"), n * 0.042, EGIM)
    a1, mk, a2 = n * 0.075, n * 0.018, n * 0.055
    y = (n - (dd.height + a1 + mk + a2 + ku.height)) / 2
    kay = dd.height * EGIM  # eğik DD'nin tabanı sola kayık: alttakiler de o kadar sola
    yapistir(im, dd, (n - dd.width) / 2, y, PROFIL_ZEMIN)
    ym = y + dd.height + a1
    gx0 = (n - dd_g) / 2 - kay * 0.5
    _m_yatay(ImageDraw.Draw(im), gx0, gx0 + dd_g, ym, ym + mk, renkler)
    yapistir(im, ku, (n - ku.width) / 2 - kay * 0.6, ym + mk + a2, PROFIL_ZEMIN)
    return im


def amblem(boy: int) -> Image.Image:
    """Kanal logosu, boy x boy şeffaf köşeli PNG."""
    k = kanal()
    alt = k.ad.split()[0] if k.ad.split() else k.ad
    return _logo_ss(LOGO_N, k.logo, alt, tuple(k.serit)).resize((boy, boy), Image.LANCZOS)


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


def marka_blok(k: Image.Image, x0: float, cy: float, ps: int, punto: float, ara: float, ad: str, etiket: str,
                cizgi_renk=(120, 124, 132, 170), et_renk=(170, 174, 182)) -> float:
    """k üstüne logo | eğik ince ayraç | eğik ad ve altında etiket çizer; x0 sol kenar, cy dikey orta.
    `x0` None ise blok yatayda ortalanır. Bloğun genişliğini döner."""
    ad_m = metin_maske(ad, bahn(punto, "SemiBold"), punto * 0.06, EGIM)
    et_m = metin_maske(etiket, bahn(punto * 0.253, "Regular"), punto * 0.127, EGIM)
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
    yapistir(k, ad_m, tx, ty, (246, 246, 248))
    yapistir(k, et_m, tx + 4, ty + ad_m.height + bosluk, et_renk)
    return gen

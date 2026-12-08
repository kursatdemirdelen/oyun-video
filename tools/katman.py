"""Kayıt çözünürlüğünde tam kare şeffaf katman PNG'leri: mim görseli, sayaç kartı, müzik künyesi.

Resolve küçük PNG'leri kareyi dolduracak şekilde büyüttüğü için konum PNG'nin içine yerleştirilir; önizleme ve
Shorts hattı aynı PNG'leri ffmpeg overlay ile (0,0) noktasına yakar.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from tools.kanal import kanal
from tools.ortak import FONT

KONUMLAR = ("sag_alt", "sag_ust", "sol_alt", "alt_orta", "ust_orta")
KENAR_YATAY = (80, 120)       # köşe konumlarında yatay/dikey kenar boşluğu (px)
# Dikeyde üst boşluk ve alt pay (yüksekliğe oran); alt pay Shorts arayüzü + iki satır altyazıyı (alttan 560 px,
# 84 pt; tools.altyazi) aşar.
DIKEY_UST, DIKEY_ALT = 0.12, 0.41
KUNYE_DIKEY_UST = 0.07  # dikeyde müzik künyesi sayaç/görsel bandının (%12'den başlar) üstünde
GORSEL_KENAR_YATAY = (80, 380)  # yatayda alt köşedeki görsel iki satır altyazının (alttan 110 px, 96 pt) üstünde
VARSAYILAN = {  # (tür, dikey) → (konum, genişlik oranı)
    ("sayac", False): ("sag_ust", 0.18), ("sayac", True): ("ust_orta", 0.40),
    # Dikeyde takip edilen araç kadrajın ortasında: görsel sayaçla aynı üst bantta (aynı anda nadiren çıkarlar).
    ("gorsel", False): ("sag_alt", 0.34), ("gorsel", True): ("ust_orta", 0.70),
}
# Mim görselinin en fazla yüksekliği (kareye oran), yatay/dikey: 4:3 sayaç kartının altıyla altyazı bandı arasına sığar.
YUKSEKLIK_SINIRI = {False: 0.31, True: 0.23}


def _yer(boyut: tuple[int, int], kutu: tuple[int, int], konum: str,
         kenar: tuple[int, int] | None = None, ust_oran: float = DIKEY_UST) -> tuple[int, int]:
    W, H = boyut
    w, h = kutu
    if konum in ("sag_alt", "sag_ust", "sol_alt"):
        kx, ky = kenar or KENAR_YATAY  # 2560x1440 için px; başka çözünürlükte orantılı
        kx, ky = round(kx * W / 2560), round(ky * H / 1440)
        return (W - w - kx if konum.startswith("sag") else kx,
                ky if konum.endswith("ust") else H - h - ky)
    if konum in ("alt_orta", "ust_orta"):
        return (W - w) // 2, (round(H * ust_oran) if konum == "ust_orta" else H - h - round(H * DIKEY_ALT))
    raise ValueError(f"Bilinmeyen konum: {konum!r} (geçerli: {', '.join(KONUMLAR)})")


def _yerlestir(parca: Image.Image, hedef: Path, boyut: tuple[int, int], konum: str,
               kenar: tuple[int, int] | None = None, ust_oran: float = DIKEY_UST) -> Path:
    x, y = _yer(boyut, parca.size, konum, kenar, ust_oran)
    tam = Image.new("RGBA", boyut, (0, 0, 0, 0))
    tam.alpha_composite(parca, (x, y))
    hedef = Path(hedef)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    tam.save(hedef)
    return hedef


def _olcekle(im: Image.Image, genislik: int) -> Image.Image:
    return im.resize((genislik, max(1, round(im.height * genislik / im.width))), Image.LANCZOS)


def tam_kare_png(gorsel: Path, hedef: Path, boyut: tuple[int, int], konum: str, oran: float,
                 yukseklik_oran: float | None = None, kenar: tuple[int, int] | None = None) -> Path:
    """Görseli kare genişliğinin `oran` kadarına ölçekleyip (en-boy korunur) şeffaf tam kareye yerleştirir;
    `yukseklik_oran` verilirse yükseklik karenin o kadarını aşmaz (kareye yakın görseller için)."""
    _yer(boyut, (0, 0), konum)  # konumu çizmeden önce doğrula
    im = Image.open(gorsel).convert("RGBA")
    genislik = round(boyut[0] * oran)
    if yukseklik_oran is not None:
        genislik = min(genislik, round(boyut[1] * yukseklik_oran * im.width / im.height))
    return _yerlestir(_olcekle(im, genislik), hedef, boyut, konum, kenar)


def _yuvarlak(im: Image.Image, yaricap: int) -> Image.Image:
    maske = Image.new("L", im.size, 0)
    ImageDraw.Draw(maske).rounded_rectangle((0, 0, im.width - 1, im.height - 1), yaricap, fill=255)
    im = im.convert("RGBA")
    im.putalpha(maske)
    return im


def sayac_png(n: int, foto: Path, hedef: Path, boyut: tuple[int, int], konum: str, oran: float = 0.18,
              etiket: str = "") -> Path:
    """Yarı saydam koyu panelde yuvarlak köşeli fotoğraf + altında "<etiket> ×n"."""
    _yer(boyut, (0, 0), konum)
    gw = round(boyut[0] * oran)
    pad = max(4, round(gw * 0.04))
    resim = _yuvarlak(_olcekle(Image.open(foto), gw), round(gw * 0.08))
    font = ImageFont.truetype(FONT, max(12, round(gw * 0.2)))
    metin, kenar = f"{etiket} ×{n}".strip(), max(2, round(gw * 0.015))
    x0, y0, x1, y1 = ImageDraw.Draw(resim).textbbox((0, 0), metin, font=font, stroke_width=kenar)
    kart = Image.new("RGBA", (gw + 2 * pad, resim.height + (y1 - y0) + 3 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(kart).rounded_rectangle((0, 0, kart.width - 1, kart.height - 1), round(gw * 0.1),
                                           fill=(0, 0, 0, 150))
    kart.alpha_composite(resim, (pad, pad))
    ImageDraw.Draw(kart).text(((kart.width - (x1 - x0)) // 2 - x0, resim.height + 2 * pad - y0), metin,
                              font=font, fill=(255, 255, 255, 255), stroke_width=kenar,
                              stroke_fill=(0, 0, 0, 255))
    return _yerlestir(kart, hedef, boyut, konum)


def yazi_png(metin: str, hedef: Path, boyut: tuple[int, int], konum: str, punto: int,
             ust_oran: float = DIKEY_UST) -> Path:
    """Müzik künyesi stili: beyaz (%85), ince siyah kenar; köşede (56, 48) px boşluk (eski drawtext ile aynı);
    `ust_orta`da üst kenar yüksekliğin `ust_oran` kadarı."""
    _yer(boyut, (0, 0), konum)
    font = ImageFont.truetype(FONT, punto)
    kenar = 3
    x0, y0, x1, y1 = ImageDraw.Draw(Image.new("RGBA", (1, 1))).textbbox((0, 0), metin, font=font,
                                                                         stroke_width=kenar)
    im = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((-x0, -y0), metin, font=font, fill=(255, 255, 255, 217), stroke_width=kenar,
                            stroke_fill=(0, 0, 0, 180))
    return _yerlestir(im, hedef, boyut, konum, kenar=(56, 48), ust_oran=ust_oran)


def tetik_png(t: dict, n: int | None, hedef: Path, boyut: tuple[int, int], dikey: bool) -> Path:
    """tools.tetik'in çağırdığı köprü: tetik tanımından (tur, gorsel, konum?, oran?) PNG çizer."""
    konum, oran = VARSAYILAN[(t["tur"], dikey)]
    konum, oran = t.get("konum", konum), float(t.get("oran", oran))
    if t["tur"] == "sayac":
        return sayac_png(int(n), kanal().mimler / t["gorsel"], hedef, boyut, konum, oran,
                         t.get("etiket") or t["ad"].upper())
    return tam_kare_png(kanal().mimler / t["gorsel"], hedef, boyut, konum, oran,
                        float(t.get("yukseklik_oran", YUKSEKLIK_SINIRI[dikey])),
                        GORSEL_KENAR_YATAY if konum in ("sag_alt", "sol_alt") else None)

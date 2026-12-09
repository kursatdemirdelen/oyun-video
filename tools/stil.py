"""Kanal yazı stili (kanal.json "yazi"): Shorts üst yazısı ve iOS tarzı altyazı fontları.

`kanal.json`:
    "yazi": {"ust": {"font": "Anton-Regular.ttf"},
             "alt": {"font": "Inter[opsz,wght].ttf", "wght": 500, "opsz": 20}}
Fontlar kanal klasörünün `fontlar/` altındadır. Değişken fonttan rol başına sabit örnek (`wght`, `opsz`, `wdth`)
`fontlar/.onbellek/` altına bir kez çıkarılır; PIL ve libass aynı dosyayı kullanır. Ayar ya da font yoksa bugünkü
FONT (Arial Bold) ve eski görünüm kullanılır.

Üst yazı: büyük harf, dengeli satırlar, kontursuz beyaz + yumuşak gölge; kes/takip düzeninde ekranın üstü yukarıdan
aşağı hafifçe kararır (iOS kilit ekranı gibi), sigdir'de siyah bant zaten zemin olur.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from tools.ortak import FONT

EKSENLER = ("wght", "opsz", "wdth")
KARARTMA_ORAN, KARARTMA_YOGUNLUK = 0.32, 0.6  # ekran yüksekliğinin üst %32'si, en üstte %60 siyah
GOLGE_ALFA, GOLGE_BULANIK, GOLGE_KAYMA = 120, 8, 3  # 1080 genişlikte


def _ayar() -> dict | None:
    from tools.kanal import kanal
    k = kanal()
    y = getattr(k, "yazi", None)
    if not y or not all((k.klasor / "fontlar" / y[r]["font"]).exists() for r in ("ust", "alt")):
        return None
    return y


def stil_aktif() -> bool:
    return _ayar() is not None


def stil_fontu(rol: str) -> Path:
    """`rol` (ust, alt) için sabit font dosyası; kanal stili yoksa FONT."""
    from fontTools.ttLib import TTFont

    from tools.kanal import kanal
    y = _ayar()
    if y is None:
        return Path(FONT)
    r = y[rol]
    kaynak = kanal().klasor / "fontlar" / r["font"]
    eksen = {a.axisTag for a in TTFont(kaynak)["fvar"].axes} if "fvar" in TTFont(kaynak) else set()
    if not eksen:
        return kaynak
    konum = {e: r[e] for e in EKSENLER if e in r and e in eksen}
    ek = "-".join(str(konum[e]) for e in EKSENLER if e in konum)
    hedef = kaynak.parent / ".onbellek" / f"{kaynak.stem.split('[')[0]}-{ek}.ttf"
    if not hedef.exists():
        from fontTools.varLib.instancer import instantiateVariableFont
        sabit = instantiateVariableFont(TTFont(kaynak), konum)
        aile = f"{kaynak.stem.split('[')[0]} {ek}"  # libass/PIL için benzersiz, sade aile adı
        ad = sabit["name"]
        for nid in (16, 17, 21, 22, 25):
            ad.removeNames(nameID=nid)
        for nid, deger in ((1, aile), (2, "Regular"), (4, aile), (6, aile.replace(" ", "-"))):
            ad.setName(deger, nid, 3, 1, 0x409)
            ad.setName(deger, nid, 1, 0, 0)
        sabit["OS/2"].usWeightClass = 400  # "Regular" olarak eşlensin; gerçek kalınlık konturlarda
        sabit["OS/2"].fsSelection = (sabit["OS/2"].fsSelection & ~0b100001) | 0b1000000
        sabit["head"].macStyle = 0
        hedef.parent.mkdir(parents=True, exist_ok=True)
        sabit.save(hedef)
    return hedef


def font_ailesi(yol: Path) -> str:
    """libass'in eşleyeceği aile adı (name ID 1)."""
    from fontTools.ttLib import TTFont
    return TTFont(yol)["name"].getDebugName(1)


def tr_buyuk(s: str) -> str:
    return s.replace("i", "İ").upper()


def yazi_sar(metin: str, boy: int, genislik: float, font: Path | str = FONT) -> str:
    """Metni `boy` puntoda `genislik` pikseli aşmayacak satırlara böler (kelime sınırından)."""
    f = ImageFont.truetype(str(font), boy)
    satirlar: list[str] = []
    for k in metin.split():
        if satirlar and f.getlength(f"{satirlar[-1]} {k}") <= genislik:
            satirlar[-1] += f" {k}"
        else:
            satirlar.append(k)
    return "\n".join(satirlar)


def dengeli_sar(metin: str, boy: int, genislik: float, font: Path | str = FONT) -> str:
    """`yazi_sar` gibi; iki satıra sığıyorsa satır boylarını dengeler ("BİR İNSAN BU KADAR / KEM GÖZLÜ OLAMAZ")."""
    sarili = yazi_sar(metin, boy, genislik, font)
    if sarili.count("\n") != 1:
        return sarili
    f = ImageFont.truetype(str(font), boy)
    k = metin.split()
    a, b = min(((" ".join(k[:i]), " ".join(k[i:])) for i in range(1, len(k))),
               key=lambda s: max(f.getlength(s[0]), f.getlength(s[1])))
    return f"{a}\n{b}"


def ust_yazi_satir_sayisi(metin: str, punto: int, genislik: float) -> int:
    return dengeli_sar(tr_buyuk(metin), punto, genislik, stil_fontu("ust")).count("\n") + 1


def ust_yazi_png(metin: str, boyut: tuple[int, int], punto: int, genislik: float, y: int,
                 karartma: bool = True) -> Image.Image:
    """Ekranın üst yarısı boyunda şeffaf katman: (isteğe bağlı) üstten kararma + büyük harf, ortalı, gölgeli beyaz
    yazı; yazının üst kenarı `y`. Ölçüler 1080 genişliğe göre verilir, `boyut`a ölçeklenir."""
    W, H = boyut
    o = W / 1080
    font_yolu = stil_fontu("ust")
    boy = round(punto * o)
    font = ImageFont.truetype(str(font_yolu), boy)
    yazi = dengeli_sar(tr_buyuk(metin), boy, genislik * o, font_yolu)
    tuval = Image.new("RGBA", (W, H // 2), (0, 0, 0, 0))
    if karartma:
        bant = round(H * KARARTMA_ORAN)
        g = Image.linear_gradient("L").resize((W, bant)).point(lambda p: round((255 - p) * KARARTMA_YOGUNLUK))
        tuval.paste((0, 0, 0, 255), (0, 0, W, bant), g)
    ciz = dict(font=font, align="center", spacing=boy // 8, anchor="ma")
    y = round(y * o)
    golge = Image.new("RGBA", tuval.size, (0, 0, 0, 0))
    ImageDraw.Draw(golge).multiline_text((W // 2, y + round(GOLGE_KAYMA * o)), yazi, fill=(0, 0, 0, GOLGE_ALFA),
                                         stroke_width=2, stroke_fill=(0, 0, 0, GOLGE_ALFA), **ciz)
    tuval = Image.alpha_composite(tuval, golge.filter(ImageFilter.GaussianBlur(GOLGE_BULANIK * o)))
    ImageDraw.Draw(tuval).multiline_text((W // 2, y), yazi, fill="white", **ciz)
    return tuval

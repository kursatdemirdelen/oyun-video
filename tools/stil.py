"""Kanal yazı stili: iOS tarzı minimal yazı (kanal.json "yazi") ve buzlu cam kutu.

`kanal.json`:
    "yazi": {"font": "Inter[opsz,wght].ttf", "ust": [600, 32], "alt": [500, 20]}
Font kanal klasörünün `fontlar/` altındadır; değişken fonttan rol başına sabit örnek (ağırlık, optik boyut)
`fontlar/.onbellek/` altına bir kez çıkarılır, PIL ve libass aynı dosyayı kullanır. Ayar ya da font yoksa
bugünkü FONT (Arial Bold) ve eski görünüm kullanılır.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from tools.ortak import FONT

CAM_TON, CAM_OPAKLIK, CAM_BULANIK = "0x121216", 0.49, 30
CAM_DOLGU = {"ust": (52, 40), "alt": (36, 26)}
CAM_YARICAP = {"ust": 48, "alt": 40}


def _ayar() -> dict | None:
    from tools.kanal import kanal
    k = kanal()
    y = getattr(k, "yazi", None)
    if not y or not (k.klasor / "fontlar" / y["font"]).exists():
        return None
    return y


def stil_aktif() -> bool:
    return _ayar() is not None


def stil_fontu(rol: str) -> Path:
    """`rol` (ust, alt) için sabit font dosyası; kanal stili yoksa FONT."""
    from tools.kanal import kanal
    y = _ayar()
    if y is None:
        return Path(FONT)
    agirlik, opsz = y[rol]
    kaynak = kanal().klasor / "fontlar" / y["font"]
    hedef = kaynak.parent / ".onbellek" / f"{kaynak.stem.split('[')[0]}-{agirlik}-{opsz}.ttf"
    if not hedef.exists():
        from fontTools.ttLib import TTFont
        from fontTools.varLib.instancer import instantiateVariableFont
        f = TTFont(kaynak)
        eksen = {a.axisTag: a for a in f["fvar"].axes}
        konum = {"wght": agirlik} | ({"opsz": opsz} if "opsz" in eksen else {})
        sabit = instantiateVariableFont(f, konum)
        aile = f"{kaynak.stem.split('[')[0]} {agirlik}"  # libass/PIL için benzersiz, sade aile adı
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


def yazi_png(metin: str, rol: str, punto: int, genislik: int) -> tuple[Image.Image, tuple[int, int, int, int]]:
    """Şeffaf zeminde beyaz, ortalanmış, sarılmış yazı (görüntü yazının sıkı sınırında). Döner: görüntü ve cam
    kutusu (görüntüye göre, dolgulu: x0, y0, x1, y1)."""
    font = ImageFont.truetype(str(stil_fontu(rol)), punto)
    sarili = yazi_sar(metin, punto, genislik, stil_fontu(rol))
    aralik = punto // 5
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    x0, y0, x1, y1 = (int(v // 1) if i < 2 else -int(-v // 1)  # PIL ondalıklı sınır döndürebilir
                      for i, v in enumerate(d.multiline_textbbox((0, 0), sarili, font=font, align="center",
                                                                 spacing=aralik)))
    im = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
    ImageDraw.Draw(im).multiline_text((-x0, -y0), sarili, font=font, fill="white", align="center", spacing=aralik)
    px, py = CAM_DOLGU[rol]
    return im, (-px, -py, im.width + px, im.height + py)


def _cift(n: float) -> int:
    return int(round(n / 2)) * 2


def cam_maskesi(kutu: tuple[int, int, int, int], yaricap: int, yol: Path) -> Path:
    """Kutunun yuvarlak köşeli alfa maskesi (gri PNG, kenarları yumuşatılmış); `cam_filtresi(maske=...)` için."""
    x0, y0, x1, y1 = (_cift(v) for v in kutu)
    w, h, r = x1 - x0, y1 - y0, min(yaricap, (y1 - y0) // 2)
    m = Image.new("L", (w * 4, h * 4), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 4 - 1, h * 4 - 1), r * 4, fill=255)
    m.resize((w, h), Image.LANCZOS).save(yol)
    return Path(yol)


def cam_filtresi(giris: str, kutu: tuple[int, int, int, int], yaricap: int, cikis: str,
                 enable: str | None = None, ad: str = "cam", maske: str | None = None) -> str:
    """Buzlu cam kutu: kutunun altındaki görüntü her karede bulanıklaşır, koyu tonla örtülür, yuvarlak köşeli
    maskeyle aynı yere bindirilir. `giris`/`cikis` filtre etiketleri ([v] gibi). `maske`: `cam_maskesi` PNG'sinin
    girdi etiketi ([3:v] gibi); verilmezse maske her karede geq ile hesaplanır (yavaş)."""
    x0, y0, x1, y1 = (_cift(v) for v in kutu)
    w, h, r = x1 - x0, y1 - y0, min(yaricap, (y1 - y0) // 2)
    if maske:
        return (f"{giris}split[{ad}a][{ad}b];"
                f"[{ad}b]crop={w}:{h}:{x0}:{y0},gblur=sigma={CAM_BULANIK},"
                f"drawbox=x=0:y=0:w=iw:h=ih:color={CAM_TON}@{CAM_OPAKLIK}:t=fill,format=yuva444p[{ad}r];"
                f"{maske}format=gray,scale={w}:{h}[{ad}m];[{ad}r][{ad}m]alphamerge[{ad}c];"
                f"[{ad}a][{ad}c]overlay={x0}:{y0}" + (f":enable='{enable}'" if enable else "") + cikis)
    dis = f"pow(max(0\\,max({r}-X\\,X-({w - 1 - r})))\\,2)+pow(max(0\\,max({r}-Y\\,Y-({h - 1 - r})))\\,2)"
    alfa = f"255*lte({dis}\\,{r * r})"
    en = f":enable='{enable}'" if enable else ""
    return (f"{giris}split[{ad}a][{ad}b];"
            f"[{ad}b]crop={w}:{h}:{x0}:{y0},gblur=sigma={CAM_BULANIK},"
            f"drawbox=x=0:y=0:w=iw:h=ih:color={CAM_TON}@{CAM_OPAKLIK}:t=fill,format=yuva444p,"
            f"geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':a='{alfa}'[{ad}c];"
            f"[{ad}a][{ad}c]overlay={x0}:{y0}{en}{cikis}")

"""Müzik künyesi: tam kare şeffaf PNG (sol alt köşe).

Resolve küçük PNG'leri kareyi dolduracak şekilde büyüttüğü için yazı tam karenin içine yerleştirilir; önizleme ve
derleme aynı PNG'yi ffmpeg overlay ile (0,0) noktasına yakar.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from tools.ortak import FONT

KENAR = (56, 48)  # sol ve alt boşluk (2560x1440'ta px)


def yazi_png(metin: str, hedef: Path, boyut: tuple[int, int], punto: int) -> Path:
    """Beyaz (%85), ince siyah kenarlı yazı."""
    W, H = boyut
    font, kenar = ImageFont.truetype(FONT, punto), 3
    x0, y0, x1, y1 = ImageDraw.Draw(Image.new("RGBA", (1, 1))).textbbox((0, 0), metin, font=font, stroke_width=kenar)
    tam = Image.new("RGBA", boyut, (0, 0, 0, 0))
    kx, ky = round(KENAR[0] * W / 2560), round(KENAR[1] * H / 1440)
    ImageDraw.Draw(tam).text((kx - x0, H - ky - (y1 - y0) - y0), metin, font=font, fill=(255, 255, 255, 217),
                             stroke_width=kenar, stroke_fill=(0, 0, 0, 180))
    hedef = Path(hedef)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    tam.save(hedef)
    return hedef

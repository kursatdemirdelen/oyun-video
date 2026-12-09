"""Kanal yazı stili: Inter sabit örneği, buzlu cam kutu, iOS tarzı altyazı vurgusu."""
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from tools.ortak import FF, FONT, Kelime

INTER = next((Path.home() / "Videos").glob("*/fontlar/Inter[[]opsz,wght[]].ttf"), Path("yok.ttf"))  # makinedeki kanal fontu
YAZI = {"font": "Inter[opsz,wght].ttf", "ust": [600, 32], "alt": [500, 20]}


@pytest.fixture
def inter_kanal(kanal_klasoru, kanal_degistir):
    if not INTER.exists():
        pytest.skip("Inter fontu bu makinede yok")
    (kanal_klasoru / "fontlar").mkdir(exist_ok=True)
    shutil.copy(INTER, kanal_klasoru / "fontlar" / INTER.name)
    kanal_degistir(yazi=YAZI)
    return kanal_klasoru


def test_stil_fontu_sabit_ornek(inter_kanal):
    from tools.stil import font_ailesi, stil_fontu
    y = stil_fontu("ust")
    assert y == inter_kanal / "fontlar" / ".onbellek" / "Inter-600-32.ttf" and y.exists()
    zaman = y.stat().st_mtime_ns
    assert stil_fontu("ust") == y and y.stat().st_mtime_ns == zaman  # bir kez üretilir
    assert font_ailesi(stil_fontu("alt")).startswith("Inter")


def test_stil_yoksa_varsayilan():
    from tools.stil import stil_aktif, stil_fontu
    assert not stil_aktif() and stil_fontu("ust") == Path(FONT)


def test_turkce_harfler_cizilir(inter_kanal):
    from PIL import ImageFont

    from tools.stil import stil_fontu
    f = ImageFont.truetype(str(stil_fontu("ust")), 80)
    yok = f.getmask("\uffff").getbbox()  # .notdef
    for h in "ğĞşŞıİçÇöÖüÜ":
        assert f.getmask(h).getbbox() and f.getmask(h).size != (0, 0)
        assert f.getmask(h).getbbox() != yok or h == "ı"


def test_cam_beyaz_zeminde_kontrast(tmp_path):
    from tools.stil import cam_filtresi
    filtre = cam_filtresi("[0:v]", (140, 200, 940, 400), 48, "[s]")
    r = subprocess.run([FF, "-v", "error", "-f", "lavfi", "-i", "color=white:s=1080x1920:d=0.1", "-filter_complex",
                        filtre, "-map", "[s]", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True, check=True)
    k = np.frombuffer(r.stdout, np.uint8).reshape(1920, 1080, 3).astype(int)
    ic = k[260:340, 300:780].mean()
    assert ic <= 150  # beyaz yazı / kutu kontrastı ≥ 3:1
    assert k[205, 145].mean() > 240  # köşe yuvarlak: köşe pikseli kutunun dışında kalır
    assert k[150:190].mean() > 250  # kutu dışı değişmez


def test_altyazi_ios_vurgusu(inter_kanal, tmp_path):
    from tools.altyazi import ass_yaz
    k = [Kelime("selam", 0.1, 0.5, 0), Kelime("dünya", 0.6, 0.9, 0)]
    metin = ass_yaz(k, 0, 2, tmp_path / "a.ass", True, None).read_text(encoding="utf-8")
    assert "&H00FFFF&" not in metin and r"{\1a&H66&}" in metin
    stil = next(s for s in metin.splitlines() if s.startswith("Style:"))
    assert stil.split(",")[1].startswith("Inter")


def test_alt_kutulari(inter_kanal):
    from tools.altyazi import alt_kutulari
    k = [Kelime("selam", 0.1, 0.5, 0), Kelime("dünya", 0.6, 0.9, 0), Kelime("yeni", 3.0, 3.3, 0)]
    kutular = alt_kutulari(k, 0, 5, None, 560)
    assert [round(a, 1) for a, _, _ in kutular] == [0.1, 3.0]  # iki ifade
    t0, t1, (x0, y0, x1, y1) = kutular[0]
    assert t1 <= 3.0 and x0 > 0 and x1 < 1080 and abs((x0 + x1) / 2 - 540) <= 2 and y1 > 1920 - 560

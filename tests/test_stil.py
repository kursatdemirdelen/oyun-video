"""Kanal yazı stili: Anton üst yazı, Inter altyazı (sabit örnek), kararma + gölge, altyazı hale ve konumu."""
import shutil
from pathlib import Path

import numpy as np
import pytest

from tools.ortak import FONT, Kelime

FONTLAR = next((Path.home() / "Videos").glob("*/malzeme/font/Anton-Regular.ttf"), Path("yok/x")).parent
YAZI = {"ust": {"font": "Anton-Regular.ttf"}, "alt": {"font": "Inter[opsz,wght].ttf", "wght": 500, "opsz": 20}}


@pytest.fixture
def stilli_kanal(kanal_klasoru, kanal_degistir):
    if not (FONTLAR / "Inter[opsz,wght].ttf").exists():
        pytest.skip("kanal fontları bu makinede yok")
    (kanal_klasoru / "malzeme" / "font").mkdir(exist_ok=True)
    for f in ("Anton-Regular.ttf", "Inter[opsz,wght].ttf"):
        shutil.copy(FONTLAR / f, kanal_klasoru / "malzeme" / "font" / f)
    kanal_degistir(yazi=YAZI)
    return kanal_klasoru


def test_stil_fontu_sabit_ornek(stilli_kanal):
    from tools.stil import font_ailesi, stil_fontu
    y = stil_fontu("alt")
    assert y == stilli_kanal / "malzeme" / "font" / ".onbellek" / "Inter-500-20.ttf" and y.exists()
    zaman = y.stat().st_mtime_ns
    assert stil_fontu("alt") == y and y.stat().st_mtime_ns == zaman  # bir kez üretilir
    assert font_ailesi(y).startswith("Inter")
    assert stil_fontu("ust") == stilli_kanal / "malzeme" / "font" / "Anton-Regular.ttf"  # sabit font olduğu gibi


def test_stil_yoksa_varsayilan():
    from tools.stil import stil_aktif, stil_fontu
    assert not stil_aktif() and stil_fontu("ust") == Path(FONT)


def test_yanlis_yazi_ayari(kanal_degistir):
    from tools.kanal import KanalHatasi, kanal
    kanal_degistir(yazi={"font": "x.ttf", "ust": [600, 32], "alt": [500, 20]})
    with pytest.raises(KanalHatasi, match="yazi"):
        kanal()


def test_turkce_harfler_cizilir(stilli_kanal):
    from PIL import ImageFont

    from tools.stil import stil_fontu
    for rol in ("ust", "alt"):
        f = ImageFont.truetype(str(stil_fontu(rol)), 80)
        yok = f.getmask("\uffff").getbbox()  # .notdef
        for h in "ğĞşŞİçÇöÖüÜ" + ("ı" if rol == "alt" else ""):
            assert f.getmask(h).getbbox() and f.getmask(h).getbbox() != yok, (rol, h)


def test_dengeli_satirlar(stilli_kanal):
    from tools.stil import dengeli_sar, stil_fontu, tr_buyuk
    assert tr_buyuk("bir insan") == "BİR İNSAN"
    s = dengeli_sar("BİR İNSAN BU KADAR KEM GÖZLÜ OLAMAZ", 104, 930, stil_fontu("ust"))
    assert s == "BİR İNSAN BU KADAR\nKEM GÖZLÜ OLAMAZ"


def test_ust_yazi_karartma_ve_yazi(stilli_kanal):
    from tools.stil import ust_yazi_png
    im = np.asarray(ust_yazi_png("kem göz", (1080, 1920), 104, 930, 180))
    assert im.shape == (960, 1080, 4)
    assert im[5, 5, 3] > 140 and im[700, 5, 3] == 0  # üst kararır, bandın altı şeffaf
    yazi = im[180:320]
    assert ((yazi[..., :3].min(axis=2) > 235) & (yazi[..., 3] > 235)).sum() > 3000  # beyaz yazı
    sigdir = np.asarray(ust_yazi_png("kem göz", (1080, 1920), 104, 930, 180, karartma=False))
    assert sigdir[5, 5, 3] == 0


def test_altyazi_ios_vurgusu_ve_konumu(stilli_kanal, tmp_path):
    from tools.altyazi import ass_yaz
    k = [Kelime("selam", 0.1, 0.5, 0), Kelime("dünya", 0.6, 0.9, 0)]
    metin = ass_yaz(k, 0, 2, tmp_path / "a.ass", True, None).read_text(encoding="utf-8")
    assert "&H00FFFF&" not in metin and r"{\1a&H33&}" in metin and r"{\blur10}" in metin
    stil = next(s for s in metin.splitlines() if s.startswith("Style:")).split(",")
    assert stil[1].startswith("Inter") and stil[18] == "8"  # kes/takip: üstte
    metin = ass_yaz(k, 0, 2, tmp_path / "b.ass", True, None, alt_bosluk=300).read_text(encoding="utf-8")
    stil = next(s for s in metin.splitlines() if s.startswith("Style:")).split(",")
    assert stil[18] == "8" and stil[21] == str(1920 - 300 + 80)  # sigdir: görüntünün altındaki siyah bantta


def test_ust_pencereleri():
    from tools.parca import ust_pencereleri
    assert ust_pencereleri(10, True, True) == [(0.0, 3.0), (8.0, 10)]
    assert ust_pencereleri(10, True, False) == [(0.0, 3.0)]
    assert ust_pencereleri(10, False, True) == [(8.0, 10)]
    assert ust_pencereleri(4, True, True) == [(0.0, 4)]
    assert ust_pencereleri(10, False, False) == []

from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from tools import katman
from tools.katman import sayac_png, tam_kare_png, tetik_png, yazi_png
from tools import yollar as Y

YATAY, DIKEY = (2560, 1440), (1080, 1920)


def _gorsel(yol: Path, boyut=(200, 100), renk=(255, 0, 0, 255)) -> Path:
    yol.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGBA", boyut, renk)
    (im.convert("RGB") if yol.suffix.lower() == ".jpg" else im).save(yol)
    return yol


def _kutu(yol: Path):
    im = Image.open(yol)
    return im.size, im.getchannel("A").getbbox()


def test_tam_kare_boyut_ve_konum(tmp_path):
    g = _gorsel(tmp_path / "a.png")
    boyut, (x0, y0, x1, y1) = _kutu(tam_kare_png(g, tmp_path / "o.png", YATAY, "sag_alt", 0.34))
    assert boyut == YATAY
    assert abs((x1 - x0) - round(2560 * 0.34)) <= 1
    assert (x1, y1) == (2560 - 80, 1440 - 120)
    assert abs((y1 - y0) - round((x1 - x0) / 2)) <= 1  # en-boy korunur


def test_sag_ust_ve_sol_alt(tmp_path):
    g = _gorsel(tmp_path / "a.png")
    _, (x0, y0, x1, _) = _kutu(tam_kare_png(g, tmp_path / "u.png", YATAY, "sag_ust", 0.2))
    assert (x1, y0) == (2480, 120)
    _, (x0, _, _, y1) = _kutu(tam_kare_png(g, tmp_path / "s.png", YATAY, "sol_alt", 0.2))
    assert (x0, y1) == (80, 1320)


def test_kenar_cozunurlukle_olceklenir(tmp_path):
    g = _gorsel(tmp_path / "a.png")
    _, (_, _, x1, y1) = _kutu(tam_kare_png(g, tmp_path / "o.png", (1280, 720), "sag_alt", 0.34))
    assert (x1, y1) == (1280 - 40, 720 - 60)
    _, (x0, _, _, y1) = _kutu(yazi_png("Müzik: Tangled", tmp_path / "k.png", (1280, 720), "sol_alt", 17))
    assert x0 >= 26 and y1 <= 720 - 22


def test_dikey_alt_orta(tmp_path):
    g = _gorsel(tmp_path / "a.png")
    boyut, (x0, _, x1, y1) = _kutu(tam_kare_png(g, tmp_path / "o.png", DIKEY, "alt_orta", 0.7))
    assert boyut == DIKEY
    assert abs(x0 - (1080 - x1)) <= 1          # yatayda ortalı
    assert y1 <= 1920 * 0.8                    # Shorts alt arayüzünün üstünde


def test_kare_gorsel_yukseklik_siniri(tmp_path):
    g = _gorsel(tmp_path / "kare.png", (344, 348))
    _, (x0, y0, x1, y1) = _kutu(tam_kare_png(g, tmp_path / "o.png", YATAY, "sag_alt", 0.34, 0.4))
    assert y1 - y0 == round(1440 * 0.4) and x1 - x0 < round(2560 * 0.34)


def test_tetik_png_kare_gorsel_sayaca_binmez(kanal_yolu, tmp_path, monkeypatch):
    kanal_yolu(mimler=tmp_path)
    _gorsel(tmp_path / "e46.jpg", (300, 200))
    _gorsel(tmp_path / "uzgun.png", (344, 348))
    _, s = _kutu(tetik_png({"ad": "e46", "tur": "sayac", "gorsel": "e46.jpg"}, 1, tmp_path / "s.png", YATAY, False))
    _, g = _kutu(tetik_png({"tur": "gorsel", "gorsel": "uzgun.png"}, None, tmp_path / "g.png", YATAY, False))
    assert g[1] > s[3]  # görselin üstü sayaç kartının altından aşağıda


@pytest.mark.parametrize("oran", [(344, 348), (1076, 430)])
def test_gorsel_altyazi_bandinin_ustunde_ve_sayaca_binmez(kanal_yolu, tmp_path, monkeypatch, oran):
    """Yatay: altyazı iki satıra kadar, alttan 110 px/96 pt (tools.altyazi)."""
    kanal_yolu(mimler=tmp_path)
    _gorsel(tmp_path / "e46.jpg", (500, 375))
    _gorsel(tmp_path / "g.png", oran)
    _, s = _kutu(tetik_png({"ad": "e46", "tur": "sayac", "gorsel": "e46.jpg"}, 7, tmp_path / "s.png", YATAY, False))
    _, g = _kutu(tetik_png({"tur": "gorsel", "gorsel": "g.png"}, None, tmp_path / "o.png", YATAY, False))
    assert g[3] <= 1090
    assert g[1] > s[3]


@pytest.mark.parametrize("oran", [(344, 348), (1076, 430)])
def test_dikey_gorsel_ustte_takip_edilen_araci_ortmez(kanal_yolu, tmp_path, monkeypatch, oran):
    """Shorts'ta takip edilen araç kadrajın ortasında/altında (~%45'ten aşağısı); görsel üst bantta kalır."""
    kanal_yolu(mimler=tmp_path)
    _gorsel(tmp_path / "g.png", oran)
    _, (x0, y0, x1, y1) = _kutu(tetik_png({"tur": "gorsel", "gorsel": "g.png"}, None, tmp_path / "o.png", DIKEY, True))
    assert y0 >= round(1920 * 0.12) and y1 <= 1920 * 0.36
    assert abs(x0 - (1080 - x1)) <= 1


def test_dikey_kunye_ust_kenar(tmp_path):
    _, (_, y0, _, y1) = _kutu(yazi_png("Müzik: Tangled", tmp_path / "k.png", DIKEY, "ust_orta", 40,
                                       ust_oran=0.07))
    assert y0 == round(1920 * 0.07) and y1 < round(1920 * 0.12)  # sayaç kartının üst kenarından yukarıda


def test_bilinmeyen_konum_hata(tmp_path):
    with pytest.raises(ValueError, match="konum"):
        tam_kare_png(_gorsel(tmp_path / "a.png"), tmp_path / "o.png", YATAY, "orta_orta", 0.3)


def test_sayac_numarasi_degisir(tmp_path):
    foto = _gorsel(tmp_path / "e46.jpg", (300, 200), (120, 120, 130, 255))
    a = sayac_png(1, foto, tmp_path / "1.png", YATAY, "sag_ust")
    b = sayac_png(12, foto, tmp_path / "12.png", YATAY, "sag_ust")
    assert Image.open(a).size == YATAY == Image.open(b).size
    assert not np.array_equal(np.array(Image.open(a)), np.array(Image.open(b)))
    _, (x0, y0, x1, _) = _kutu(a)
    assert x1 <= 2480 and y0 >= 120 and x0 > 2560 / 2


def test_yazi_png_turkce(tmp_path):
    _, kutu = _kutu(yazi_png("Müzik: Tangled", tmp_path / "k.png", YATAY, "sol_alt", 34))
    assert kutu is not None
    x0, _, _, y1 = kutu
    assert x0 >= 50 and y1 > 1440 * 0.9


def test_tetik_png_varsayilanlar(kanal_yolu, tmp_path, monkeypatch):
    kanal_yolu(mimler=tmp_path)
    _gorsel(tmp_path / "e46.jpg", (300, 200), (90, 90, 90, 255))
    _gorsel(tmp_path / "corolla.png")
    sayac = {"ad": "e46", "tur": "sayac", "gorsel": "e46.jpg"}
    gorsel = {"ad": "gli", "tur": "gorsel", "gorsel": "corolla.png"}
    _, (_, y0, x1, _) = _kutu(tetik_png(sayac, 3, tmp_path / "s.png", YATAY, False))
    assert x1 > 2560 * 0.9 and y0 < 1440 * 0.3          # yatayda sağ üst
    _, (x0, _, x1, y1) = _kutu(tetik_png(gorsel, None, tmp_path / "g.png", DIKEY, True))
    assert abs(x0 - (1080 - x1)) <= 1 and y1 < 1920 / 2  # dikeyde üst orta
    _, (x0, _, _, _) = _kutu(tetik_png({**gorsel, "konum": "sol_alt", "oran": 0.2}, None, tmp_path / "h.png",
                                       YATAY, False))
    assert x0 == 80


def test_tetik_katmanlari_gercek_cizimle(kanal_yolu, tmp_path, monkeypatch):
    from tools.ortak import Kelime, json_yaz
    from tools.tetik import katmanlar_kur
    kanal_yolu(mimler=tmp_path)
    _gorsel(tmp_path / "e46.jpg", (300, 200))
    s = tmp_path / "seans"
    (s / Y.ARAC).mkdir(parents=True)
    json_yaz(s / Y.ARAC / "k.iz0.kelimeler.json", [Kelime("E46", 1.0, 1.3, 0), Kelime("E46", 4.0, 4.3, 0)])
    k = katmanlar_kur([{"video": "k.mp4", "bas": 0, "sure": 10}], s,
                      [{"ad": "e46", "tur": "sayac", "kaliplar": ["e46"], "izler": [0], "gorsel": "e46.jpg",
                        "iz": 2}], YATAY, s / "gorsel")
    assert [g["dosya"].name for g in k] == ["e46_01.png", "e46_02.png"]
    assert all(Image.open(g["dosya"]).size == YATAY for g in k)


def test_sayac_etiketi(tmp_path, monkeypatch):
    yazilan = []
    monkeypatch.setattr(katman, "sayac_png", lambda n, foto, hedef, boyut, konum, oran, etiket: yazilan.append(f"{etiket} ×{n}"))
    t = {"ad": "gli", "tur": "sayac", "gorsel": "g.jpg"}
    tetik_png({**t, "etiket": "GLi"}, 2, tmp_path / "a.png", YATAY, False)
    tetik_png(t, 2, tmp_path / "b.png", YATAY, False)
    assert yazilan == ["GLi ×2", "GLI ×2"]

import numpy as np
import pytest

from tools.ortak import incele

B = (640, 360)


def test_giris_siyahtan_acilir_logo_ortada_belirir_karartmayla_biter():
    from tools.marka_video import GIRIS_SN, giris_kare
    assert np.asarray(giris_kare(0.0, B)).max() < 5
    orta = np.asarray(giris_kare(1.2, B))[B[1] // 2 - 30:B[1] // 2 + 30]
    assert orta.max() > 220                     # beyaz logo ve yazı görünür
    assert np.asarray(giris_kare(GIRIS_SN - 1 / 60, B)).max() < 30


def test_giris_seridi_sonda_ekrandan_cikar():
    from tools.marka_video import giris_kare
    k = np.asarray(giris_kare(1.5, B)).astype(int)
    kirmizi = (k[..., 0] > 180) & (k[..., 1] < 40) & (k[..., 2] < 60)
    assert kirmizi.sum() == 0


def test_bitis_ogeleri_kadrajda_ve_cakismaz():
    from tools.marka_video import bitis_yerlesim
    for boyut in ((2560, 1440), (1280, 720)):
        y = bitis_yerlesim(boyut)
        for x0, y0, x1, y1 in y.values():
            assert 0 <= x0 < x1 <= boyut[0] and 0 <= y0 < y1 <= boyut[1]
        assert y["video1"][2] < y["video2"][0] and y["abone"][1] > y["video1"][3]


@pytest.mark.gpu
def test_giris_bitis_klipleri(tmp_path):
    from tools.kurgu import _video_kodla
    from tools.marka_video import bitis_uret, giris_uret
    g = incele(giris_uret(tmp_path / "giris.mov", B, _video_kodla(False)))
    b = incele(bitis_uret(tmp_path / "bitis.mov", B, _video_kodla(False)))
    assert g.sure == pytest.approx(2.0, abs=0.05) and b.sure == pytest.approx(12.0, abs=0.05)
    assert g.ses_iz == 1 and b.ses_iz == 1


def test_marka_kanaldan(kanal_degistir):
    from tools.marka_video import bitis_kare, giris_kare
    renkler = [(255, 0, 0), (0, 255, 0), (0, 0, 255)]
    kanal_degistir(ad="ORNEK TV", slogan="OYUN & SOHBET",
                   renkler={"serit": ["#ff0000", "#00ff00", "#0000ff"]})
    for im in (bitis_kare(B), giris_kare(0.35, B)):
        a = np.asarray(im).astype(int)
        for r in renkler:
            assert (np.abs(a - r).max(-1) < 30).any(), r

import numpy as np
import pytest

from tools.tespit import dolgu_araliklari, merkez_yolu, oyuncu_izi_sec
from tools import yollar as Y

W, H = 960, 507


def _iz(cx, cy, w, h, t0=0.0, t1=1.0, adim=0.1):
    return [(round(t, 3), cx, cy, w, h) for t in np.arange(t0, t1 + 1e-9, adim)]


def test_oyuncu_alt_orta_secilir():
    izler = {
        1: _iz(0.5 * W, 0.68 * H, 400, 250),
        2: _iz(0.9 * W, 0.4 * H, 300, 200),
        3: _iz(0.5 * W, 0.68 * H, 400, 250, t0=0.0, t1=0.2),  # kısa süreli
    }
    assert oyuncu_izi_sec(izler, W, H) == 1


def test_merkez_uzunluk_ve_bos():
    m = merkez_yolu([], sure=2, fps=60)
    assert len(m) == 120 and all(v == 0.5 for v in m)


def test_merkez_hiz_siniri():
    m = np.array(merkez_yolu([(0, 0.2), (1, 0.2), (1.01, 0.8), (3, 0.8)], sure=3, fps=60))
    assert len(m) == 180
    assert np.abs(np.diff(m)).max() <= 0.35 / 60 + 1e-9
    assert m[-1] > m[0]


def test_merkez_bosluk_doldurma():
    m = merkez_yolu([(0, 0.3), (2, 0.7)], sure=2, fps=60)
    assert abs(m[60] - 0.5) < 0.02


def _oyuncu(t0, t1, w, adim=0.1):
    return [(round(t, 3), 0.5, 0.6, w, 0.3) for t in np.arange(t0, t1 + 1e-9, adim)]


def test_dolgu_genis_kutu():
    iz = _oyuncu(0, 1.9, 0.2) + _oyuncu(2.0, 3.0, 0.5) + _oyuncu(3.1, 5.0, 0.2)
    d = dolgu_araliklari(iz, sure=5.0)
    assert len(d) == 1
    assert d[0][0] == pytest.approx(2.0, abs=1 / 60) and d[0][1] == pytest.approx(3.0, abs=1 / 60)


def test_dolgu_kayip_iz():
    uzun = _oyuncu(0, 1.0, 0.2) + _oyuncu(2.5, 4.0, 0.2)
    assert dolgu_araliklari(uzun, sure=4.0) == [(1.0, 2.5)]
    kisa = _oyuncu(0, 1.0, 0.2) + _oyuncu(1.5, 4.0, 0.2)
    assert dolgu_araliklari(kisa, sure=4.0) == []


def test_dolgu_hic_iz_yok():
    assert dolgu_araliklari([], sure=3.0) == [(0.0, 3.0)]


@pytest.mark.gpu
def test_takip_cokmez(ornek_video):
    from tools.tespit import model_yukle, takip_et
    v = ornek_video(sure=2, iz=1, ad="t.mp4")
    sonuc = takip_et(v, 0.5, 1.0, model_yukle())
    assert len(sonuc["merkez"]) == 60
    assert sonuc["dolgu"] == [(0.0, 1.0)]  # testsrc2'de araç yok


@pytest.mark.gpu
def test_arac_varligi_aracsiz(ornek_video):
    from tools.tespit import arac_varligi, model_yukle
    g = arac_varligi(ornek_video(sure=3, iz=1, ad="a.mp4"), model_yukle(), adim=1.0)
    assert len(g) == 3 and max(g) < 0.3


def _norm_iz(sure, w, adim=1 / 30):
    """Oyuncu aracı her an görünür: (t, cx, cy, w, h) normalize."""
    return [(i * adim, 0.5, 0.65, w, 0.2) for i in range(int(sure / adim))]


def test_kadraj_dar_arac_kesim_oraninda():
    from tools.tespit import KESIM_ORAN, kadraj_yolu
    cw = kadraj_yolu(_norm_iz(4, 0.15), 4)
    assert len(cw) == 240 and max(cw) == pytest.approx(KESIM_ORAN, abs=1e-3)


def test_kadraj_genis_arac_uzaklasir():
    from tools.tespit import KESIM_ORAN, ZOOM_MARJ, kadraj_yolu
    cw = kadraj_yolu(_norm_iz(6, 0.30), 6)
    assert cw[-1] == pytest.approx(0.30 * ZOOM_MARJ, abs=0.01) and cw[-1] > KESIM_ORAN


def test_kadraj_yumusak_gecis():
    from tools.tespit import ZOOM_MARJ, kadraj_yolu
    iz = _norm_iz(2, 0.15) + [(2 + t, cx, cy, 0.35, h) for t, cx, cy, _, h in _norm_iz(2, 0.15)]
    cw = kadraj_yolu(iz, 4)
    assert max(abs(b - a) for a, b in zip(cw, cw[1:])) <= ZOOM_MARJ * 0.25 / 60 + 1e-4
    assert cw[-1] > cw[0] + 0.05


def test_kadraj_iz_kaybinda_tam_kareye_acilir():
    from tools.tespit import kadraj_yolu
    iz = _norm_iz(1, 0.15)  # yalnız ilk saniye görünür, sonra 5 sn kayıp
    cw = kadraj_yolu(iz, 6)
    assert cw[-1] == pytest.approx(1.0, abs=1e-3)


def test_kadraj_hic_iz_yok_tam_kare():
    from tools.tespit import kadraj_yolu
    assert kadraj_yolu([], 2) == [1.0] * 120


def test_ikili_kutu_yakin_ikinci_arac_birlesir():
    from tools.tespit import ikili_kutu
    oyuncu = [(0.0, 0.5, 0.65, 0.30, 0.2)]
    sonuc = ikili_kutu(oyuncu, {0.0: [(0.2, 0.6, 0.15, 0.1)]})
    t, cx, cy, w, h = sonuc[0]
    assert w == pytest.approx(0.525) and cx == pytest.approx(0.3875) and cy == 0.65


def test_ikili_kutu_uzak_kucuk_arac_yok_sayilir():
    from tools.tespit import ikili_kutu
    oyuncu = [(0.0, 0.5, 0.65, 0.30, 0.2)]
    assert ikili_kutu(oyuncu, {0.0: [(0.3, 0.6, 0.05, 0.03)]}) == oyuncu


def test_ikili_kutu_cok_genis_birlesim_yok_sayilir():
    from tools.tespit import ikili_kutu
    oyuncu = [(0.0, 0.5, 0.65, 0.30, 0.2)]
    assert ikili_kutu(oyuncu, {0.0: [(0.05, 0.6, 0.2, 0.12)]}) == oyuncu


def test_ikili_kutu_diger_arac_yoksa_ayni():
    from tools.tespit import ikili_kutu
    oyuncu = [(0.0, 0.5, 0.65, 0.30, 0.2), (0.1, 0.5, 0.65, 0.31, 0.2)]
    assert ikili_kutu(oyuncu, {}) == oyuncu


def test_hareket_takibi_model_yuklemez(tmp_path, ornek_video, kanal_degistir, monkeypatch):
    import tools.tespit as tespit
    kanal_degistir(oyun={"takip": "hareket"})
    monkeypatch.setattr(tespit, "model_yukle", lambda: (_ for _ in ()).throw(AssertionError("model yüklendi")))
    s = tmp_path / "s"
    (s / Y.ARAC).mkdir(parents=True)
    ornek_video(sure=1, ad="a.mp4", klasor=s / Y.KAYIT)
    tespit.tespit_et(s)
    assert not list((s / Y.ARAC).glob("*.arac.json"))


def test_hareket_dikey_merkez_kadraj(tmp_path):
    from tools.tespit import kesim_orani, takip_et
    sonuc = takip_et(tmp_path / "yok.mp4", 0.0, 2.0, None, None, 0)
    assert set(sonuc["merkez"]) == {0.5} and len(sonuc["merkez"]) == 120 and sonuc["dolgu"] == []
    assert set(sonuc["genislik"]) == {round(kesim_orani(0), 5)}


def test_kisi_sinifi(tmp_path, ornek_video):
    from types import SimpleNamespace

    from tools.tespit import arac_varligi, takip_et
    v = ornek_video(sure=1, ad="a.mp4", klasor=tmp_path)
    gelen = []
    bos = SimpleNamespace(boxes=None)

    class Sahte:
        def track(self, kare, **kw):
            gelen.append(kw["classes"]); return [bos]

        def predict(self, kare, **kw):
            gelen.append(kw["classes"]); return [SimpleNamespace(boxes=SimpleNamespace(conf=[], __len__=lambda: 0))]
    takip_et(v, 0.0, 0.5, Sahte(), [0], 0)
    assert gelen and all(c == [0] for c in gelen)


def test_kesim_orani():
    from tools.tespit import kesim_orani
    assert kesim_orani(44) == pytest.approx((1440 - 88) * 9 / 16 / 2560)
    assert kesim_orani(0) == pytest.approx(1440 * 9 / 16 / 2560)

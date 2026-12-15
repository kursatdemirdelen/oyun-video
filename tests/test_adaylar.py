import pytest

from tools.adaylar import (adaylari_bul, drift_adaylari, konusma_adaylari, menu_filtresi,
                           onizleme_uret, temas_adaylari)
from tools.ortak import Aday, Kelime, json_oku, json_yaz
from tools import yollar as Y


def _oz(n=60, mik=True, video="v.mp4"):
    return {"video": video, "adim": 0.5, "loud": [-30.0] * n, "hi": [0.1] * n,
            "motion": [1.0] * n, "mik_loud": ([-40.0] * n if mik else None)}


def test_temas_sicramada():
    oz = _oz()
    oz["loud"] = [-30.0] * 20 + [-18.0] * 40
    a = temas_adaylari(oz)
    assert len(a) == 1
    assert a[0].tur == "temas" and a[0].bas == pytest.approx(8.0) and a[0].sure == 4


def test_drift_en_yuksek_pencere():
    oz = _oz(n=80)
    for i in range(40, 56):
        oz["hi"][i], oz["loud"][i], oz["motion"][i] = 0.6, -15.0, 8.0
    a = drift_adaylari(oz, sure_sn=8, k=2)
    assert a[0].tur == "aksiyon" and a[0].bas == pytest.approx(20.0)


def test_menu_elenir():
    adaylar = [Aday("a", "v.mp4", 0.0, 4, "aksiyon", 1.0), Aday("b", "v.mp4", 10.0, 4, "aksiyon", 0.9)]
    guven = [0.0] * 5 + [0.0] * 5 + [0.8] * 5
    assert [x.id for x in menu_filtresi(adaylar, guven)] == ["b"]


def _kelimeler(t0, t1, iz, adim=0.3):
    out, t = [], t0
    while t < t1:
        out.append(Kelime("söz", round(t, 2), round(t + 0.25, 2), iz))
        t += adim
    return out


def test_konusma_yogunluk():
    kel = _kelimeler(2, 4, 0, adim=1.0) + _kelimeler(20, 27, 0) + _kelimeler(21, 26, 1)
    a = konusma_adaylari(kel, _oz(), pencere=8, k=2)
    assert a[0].tur == "konusma"
    assert 19 <= a[0].bas <= 21
    assert "söz" in a[0].metin


def test_mikrofonsuz_konusma():
    kel = _kelimeler(5, 10, 0)
    a = konusma_adaylari(kel, _oz(mik=False), pencere=8, k=1)
    assert len(a) == 1


def test_adaylar_md_bicimi(tmp_path, ornek_video):
    seans = tmp_path / "seans"
    v = ornek_video(sure=12, iz=2, ad="CarX ş.mp4", klasor=seans / Y.KAYIT)
    json_yaz(seans / Y.ARAC / f"{v.stem}.ozellik.json", _oz(n=24, video=v.name))
    json_yaz(seans / Y.ARAC / f"{v.stem}.arac.json", {"adim": 1.0, "guven": [0.9] * 12})
    json_yaz(seans / Y.ARAC / f"{v.stem}.iz0.kelimeler.json", _kelimeler(1, 8, 0))
    json_yaz(seans / Y.ARAC / f"{v.stem}.iz1.kelimeler.json", _kelimeler(2, 7, 1))
    adaylar = adaylari_bul(seans)
    assert any(a.tur == "konusma" for a in adaylar)
    assert json_oku(seans / Y.SECIM / "adaylar.json")
    konusma = [a for a in adaylar if a.tur == "konusma"][:1]
    md = onizleme_uret(seans, konusma)
    metin = md.read_text(encoding="utf-8")
    assert "| 1 | konuşma |" in metin and "söz" in metin
    assert (seans / Y.SECIM / "01_konusma.mp4").exists()
    assert (seans / Y.SECIM / "01_konusma.jpg").exists()


def test_aday_adlari(kanal_degistir):
    from tools.adaylar import tur_adi
    assert tur_adi("aksiyon") == "drift"  # profildeki eski `drift` anahtarı aksiyona sayılır
    assert tur_adi("drift") == "drift"    # eski seansın türü
    kanal_degistir(oyun={"aday_adlari": {}})
    assert tur_adi("aksiyon") == "aksiyon" and tur_adi("drift") == "aksiyon" and tur_adi("konusma") == "konuşma"
    kanal_degistir(oyun={"aday_adlari": {"temas": "çarpışma"}})
    assert tur_adi("temas") == "çarpışma"

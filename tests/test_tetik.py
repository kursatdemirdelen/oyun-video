from pathlib import Path

import pytest

from tools import tetik
from tools.ortak import Kelime, json_yaz
from tools.tetik import eslesen, katmanlar_kur
from tools import yollar as Y

VIDEO = "kayit.mp4"
SAYAC = {"ad": "e46", "tur": "sayac", "kaliplar": ["e46", "e 46"], "izler": [0], "gorsel": "e46.jpg",
         "sure": 2.5, "iz": 2}
GORSEL = {"ad": "kartoncu", "tur": "gorsel", "kaliplar": ["kartoncu", "çöp kamyonum"], "izler": [0, 1],
          "gorsel": "uzgun_araba.png", "sure": 2.0, "iz": 3}


def _k(metin, bas, iz=0):
    return Kelime(metin, bas, bas + 0.3, iz)


def _seans(tmp_path, iz0=(), iz1=()):
    s = tmp_path / "seans"
    (s / Y.ARAC).mkdir(parents=True)
    for iz, kel in ((0, iz0), (1, iz1)):
        json_yaz(s / Y.ARAC / f"kayit.iz{iz}.kelimeler.json", list(kel))
    return s


def _p(bas, sure, **ek):
    return {"video": VIDEO, "bas": bas, "sure": sure, **ek}


@pytest.fixture
def cizimler(monkeypatch):
    """PNG çizimini kaydeden sahte yazıcı (gerçek çizim tools/katman.py'de)."""
    kayit = []

    def sahte(t, n, hedef, boyut, dikey):
        kayit.append((t["ad"], n, Path(hedef).name, boyut, dikey))
        return Path(hedef)
    monkeypatch.setattr(tetik, "_ciz", sahte)
    return kayit


def _kur(s, parcalar, tetikler, **ek):
    return katmanlar_kur(parcalar, s, tetikler, (2560, 1440), s / "gorsel", **ek)


def test_eslesme_noktalama_ve_tam_kelime():
    kel = [_k("E46.", 1), _k("E46...", 2), _k("E46'yı", 3), _k("ek46", 4), _k("a46", 5), _k("E462", 6),
           _k("GLi'lerle", 7)]
    assert [k.bas for k in eslesen(kel, ["e46"])] == [1, 2, 3]
    assert [k.bas for k in eslesen(kel, ["gli"])] == [7]


def test_cok_kelimeli_kalip():
    kel = [_k("benim", 1), _k("çöp", 2), _k("kamyonum", 2.4), _k("çöp", 5), _k("var", 5.4)]
    assert [k.bas for k in eslesen(kel, ["çöp kamyonum"])] == [2]


def test_buyuk_harf_turkce():
    assert [k.bas for k in eslesen([_k("KARTONCU", 1), _k("Kartoncu,", 2)], ["kartoncu"])] == [1, 2]


def test_iz_suzgeci(tmp_path, cizimler):
    s = _seans(tmp_path, iz0=[_k("E46", 1.0)], iz1=[_k("E46", 2.0, iz=1)])
    k = _kur(s, [_p(0, 10)], [SAYAC])
    assert [g["zaman"] for g in k] == [1.0]


def test_parca_disi_atlanir_ve_numara_atlamaz(tmp_path, cizimler):
    s = _seans(tmp_path, iz0=[_k("E46", 1.0), _k("E46", 50.0), _k("E46", 101.0)])
    k = _kur(s, [_p(0, 5), _p(100, 5)], [SAYAC])
    assert [(g["zaman"], g["iz"]) for g in k] == [(1.0, 2), (6.0, 2)]
    assert [c[1] for c in cizimler] == [1, 2]
    assert [g["dosya"].name for g in k] == ["e46_01.png", "e46_02.png"]


def test_cizelge_zamani_iki_parca(tmp_path, cizimler):
    s = _seans(tmp_path, iz0=[_k("kartoncu", 302.5)])
    k = _kur(s, [_p(60, 6), _p(300, 6)], [GORSEL])
    assert len(k) == 1 and k[0]["zaman"] == pytest.approx(8.5) and k[0]["sure"] == 2.0 and k[0]["iz"] == 3


def test_agir_cekim_parca_cift_sayilir(tmp_path, cizimler):
    s = _seans(tmp_path, iz0=[_k("kartoncu", 101.0)])
    k = _kur(s, [_p(0, 3, yavas=True), _p(100, 5)], [GORSEL])
    assert k[0]["zaman"] == pytest.approx(7.0)


def test_sayac_yakin_tetik_kesilir(tmp_path, cizimler):
    s = _seans(tmp_path, iz0=[_k("E46", 1.0), _k("E46", 2.0), _k("E46", 8.0)])
    k = _kur(s, [_p(0, 10)], [SAYAC])
    assert [(g["zaman"], g["sure"]) for g in k] == [(1.0, 1.0), (2.0, 2.5), (8.0, 2.0)]


def test_gorsel_6sn_birlesir(tmp_path, cizimler):
    s = _seans(tmp_path, iz0=[_k("kartoncu", 1.0), _k("kartoncu", 5.0), _k("kartoncu", 20.0)])
    k = _kur(s, [_p(0, 30)], [GORSEL])
    assert [(g["zaman"], g["sure"]) for g in k] == [(1.0, 6.0), (20.0, 2.0)]
    assert len({c[2] for c in cizimler}) == 1  # aynı görsel tek PNG


def test_elle_ve_haric(tmp_path, cizimler):
    gli = {"ad": "gli", "tur": "gorsel", "kaliplar": ["gli", "gl"], "gorsel": "corolla.png", "sure": 2.5, "iz": 3}
    s = _seans(tmp_path, iz1=[_k("GL'lerle", 10.0, iz=1), _k("gl", 40.0, iz=1)])
    k = _kur(s, [_p(0, 60)], [gli], elle=[{"ad": "gli", "video": VIDEO, "zaman": 25.0}],
             haric=[{"ad": "gli", "video": VIDEO, "zaman": 40.2}])
    assert [g["zaman"] for g in k] == [10.0, 25.0]


def test_dikey_cizim_bayragi(tmp_path, cizimler):
    s = _seans(tmp_path, iz0=[_k("E46", 1.0)])
    katmanlar_kur([_p(0, 5)], s, [SAYAC], (1080, 1920), s / "gorsel", dikey=True)
    assert cizimler[0][3:] == ((1080, 1920), True)


def test_bilinmeyen_tur_hata(tmp_path, cizimler):
    s = _seans(tmp_path, iz0=[_k("E46", 1.0)])
    with pytest.raises(ValueError, match="tur"):
        _kur(s, [_p(0, 5)], [{**SAYAC, "tur": "ses"}])

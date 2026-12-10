import re

from tools.altyazi import ass_yaz
from tools.ortak import Kelime

SARI = r"{\c&H00FFFF&}"


def _diyaloglar(yol):
    return [s for s in yol.read_text(encoding="utf-8").splitlines() if s.startswith("Dialogue:")]


def _metin(d):
    return d.split(",", 9)[9]


def _k(m, b, s, iz=0):
    return Kelime(m, b, s, iz)


def test_zaman_sifirlama(tmp_path):
    y = ass_yaz([_k("selam", 101.2, 101.6)], 100.0, 5.0, tmp_path / "a.ass", dikey=False, sansur=None)
    d = _diyaloglar(y)
    assert len(d) == 1 and d[0].split(",")[1] == "0:00:01.20"


def test_vurgu_kelime_basi(tmp_path):
    kel = [_k("bu", 0.0, 0.3), _k("ne", 0.4, 0.6), _k("ya", 0.7, 1.0)]
    d = _diyaloglar(ass_yaz(kel, 0.0, 5.0, tmp_path / "b.ass", dikey=True, sansur=None))
    assert len(d) == 3
    for i, satir in enumerate(d):
        assert _metin(satir).count(SARI) == 1
        assert SARI + ["bu", "ne", "ya"][i] in _metin(satir)


def test_satir_siniri_dikey(tmp_path):
    kel = [_k(f"kelime{i}", i * 0.3, i * 0.3 + 0.25) for i in range(12)]
    for d in _diyaloglar(ass_yaz(kel, 0.0, 10.0, tmp_path / "c.ass", dikey=True, sansur=None)):
        satirlar = re.sub(r"{[^}]*}", "", _metin(d)).split(r"\N")
        assert len(satirlar) <= 2
        assert all(len(s) <= 28 for s in satirlar)


def test_sansurlu_yazilir(tmp_path):
    kel = [_k("hadi", 0.0, 0.3), _k("siktir", 0.4, 0.8)]
    metin = (tmp_path / "d.ass")
    ass_yaz(kel, 0.0, 5.0, metin, dikey=False, sansur=["siktir"])
    icerik = metin.read_text(encoding="utf-8")
    assert "s***" in icerik and "siktir" not in icerik


def test_parca_disi_atlanir(tmp_path):
    kel = [_k("once", 1.0, 1.3), _k("icinde", 10.5, 10.9), _k("sonra", 20.0, 20.4)]
    d = _diyaloglar(ass_yaz(kel, 10.0, 5.0, tmp_path / "e.ass", dikey=False, sansur=None))
    assert len(d) == 1 and "icinde" in _metin(d[0])


def test_dikey_cozunurluk_basligi(tmp_path):
    icerik = ass_yaz([_k("a", 0, 0.2)], 0, 1, tmp_path / "f.ass", dikey=True, sansur=None).read_text(encoding="utf-8")
    assert "PlayResX: 1080" in icerik and "PlayResY: 1920" in icerik


def _temiz(d):
    return re.sub(r"\{[^}]*\}", "", _metin(d))


def test_ortusen_konusmacilar_karismaz(tmp_path):
    """Kredi çek örneği: mikrofon (iz1) ve arkadaş (iz0) aynı anda konuşunca kelimeler tek satıra karışmaz."""
    kel = [_k("Bir", 0.0, 0.3, 1), _k("tık", 0.35, 0.5, 0), _k("lira", 0.4, 0.7, 1), _k("pahalı", 0.6, 1.0, 0)]
    d = _diyaloglar(ass_yaz(kel, 0.0, 5.0, tmp_path / "o.ass", dikey=False, sansur=None))
    metinler = {_temiz(x) for x in d}
    assert metinler == {"Bir lira", "tık pahalı"}


def test_ortusen_ifade_suresi_pozitif(tmp_path):
    kel = [_k("uzun", 0.0, 0.4, 1), _k("cümle", 0.5, 2.0, 1), _k("araya", 0.6, 0.9, 0)]
    for satir in _diyaloglar(ass_yaz(kel, 0.0, 5.0, tmp_path / "p.ass", dikey=False, sansur=None)):
        bas, son = satir.split(",")[1:3]
        assert son > bas
    son_kelime = [s for s in _diyaloglar(tmp_path / "p.ass") if SARI + "cümle" in _metin(s)][0]
    assert son_kelime.split(",")[2] >= "0:00:02.00"  # arkadaşın araya girmesi mikrofon cümlesini kesmez

import json

import pytest

from tools import ilerleme as il
from tools import yollar as Y


def _oku(s):
    return json.loads((Y.arac(s) / "ilerleme.json").read_text(encoding="utf-8"))


def _veri(**k):
    return {"baslik": "E36", "durum": "calisiyor", "bas": 0, "adim": 0, "adim_bas": 0, "oran": 0.0, "hedef": 1.0,
            "not": "", "nabiz": 0, "adimlar": [{"ad": "transkript", "beklenen": 100}, {"ad": "analiz", "beklenen": 300}],
            **k}


def test_is_yokken_etkisiz():
    il.adim("transkript")
    il.pencereler([("a", 1)])(0)
    assert list(il.sirala([1, 2])) == [1, 2]


def test_sirala_agirlikla_ilerler_ve_biter(tmp_path):
    with il.calis(tmp_path, "E36", ["transkript"], 100):
        il.adim("transkript")
        gor = [(_oku(tmp_path)["oran"], _oku(tmp_path)["hedef"], _oku(tmp_path)["not"])
               for _ in il.sirala([1, 3], lambda x: x, "kayıt")]
        assert gor == [(0.0, 0.25, "1/2 kayıt"), (0.25, 1.0, "2/2 kayıt")]
    assert _oku(tmp_path)["durum"] == "bitti"


def test_pencere_icinde_sirala_dilime_sigar(tmp_path):
    with il.calis(tmp_path, "E36", ["kurgu"], 100):
        il.adim("kurgu")
        il.pencereler([("Uzun video", 60), ("Short: a", 40)])(1)
        for _ in il.sirala([1, 2], ad="parça", pay=0.5):
            pass
        v = _oku(tmp_path)
        assert v["oran"] == pytest.approx(0.8) and v["hedef"] == pytest.approx(1.0) and v["not"] == "Short: a"


def test_hata_yazilir_ve_yukselir(tmp_path):
    with pytest.raises(RuntimeError):
        with il.calis(tmp_path, "E36", ["transkript"]):
            raise RuntimeError
    assert _oku(tmp_path)["durum"] == "hata"
    assert list(il.sirala([1])) == [1]  # iş kapandı


def test_hiz_gecmisten_ogrenilir(tmp_path):
    y = Y.arac(tmp_path / "eski") / "sureler.json"
    y.parent.mkdir(parents=True)
    y.write_text(json.dumps([{"adim": "analiz", "sn": 50, "birim": 100, "zaman": "1"},
                             {"adim": "analiz", "sn": 999, "zaman": "2"}]), encoding="utf-8")
    assert il.hizlar(tmp_path) == {"analiz": 0.5}


def test_hesapla_bildirimler_arasi_ilerler_ama_hedefi_gecmez():
    toplam, kalan, oran = il.hesapla(_veri(hedef=0.5), 20)
    assert oran == pytest.approx(0.2) and toplam == pytest.approx(0.05) and kalan == pytest.approx(380)
    assert il.hesapla(_veri(hedef=0.5), 1000)[2] < 0.5


def test_ciz_durumlari():
    metin = "\n".join(il.ciz(_veri(adim=1, adim_bas=0), 150))
    assert "✓ Transkript" in metin and "▶ Ses ve hareket analizi" in metin.replace("✗", "▶")
    assert "yarıda kesildi" in "\n".join(il.ciz(_veri(), 150))
    assert "%100" in il.ciz(_veri(durum="bitti", bit=400), 400)[1]

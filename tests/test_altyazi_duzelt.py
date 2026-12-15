from tools.altyazi_duzelt import disa, ice
from tools.kelimeler import kelimeleri_oku
from tools.ortak import json_oku, json_yaz
from tools import yollar as Y


def _seans(tmp_path):
    s = tmp_path / "s"
    json_yaz(s / "kurgu.json", {"baslik": "x", "derleme": [], "shorts": [
        {"ad": "kaza", "parcalar": [{"video": "v.mp4", "bas": 10.0, "sure": 10.0}]},
        {"ad": "diger", "parcalar": [{"video": "v.mp4", "bas": 40.0, "sure": 5.0}]}]})
    json_yaz(s / Y.ARAC / "v.iz1.kelimeler.json", [
        {"metin": "merhaba", "bas": 11.0, "son": 11.5, "iz": 1}, {"metin": "dunya", "bas": 11.6, "son": 12.5, "iz": 1},
        {"metin": "yanlis", "bas": 15.0, "son": 15.4, "iz": 1}, {"metin": "baska", "bas": 41.0, "son": 41.5, "iz": 1}])
    json_yaz(s / Y.ARAC / "v.iz0.kelimeler.json", [{"metin": "oha", "bas": 13.0, "son": 13.4, "iz": 0}])
    return s


def test_disa_ifadeleri_zamanli_yazar(tmp_path):
    s = _seans(tmp_path)
    yol = disa(s, ["kaza"])
    metin = yol.read_text(encoding="utf-8")
    assert "## kaza" in metin and "## diger" not in metin
    assert "[iz1 00:11.00-00:12.50] merhaba dunya" in metin
    assert "[iz0 00:13.00-00:13.40] oha" in metin
    assert "[iz1 00:15.00-00:15.40] yanlis" in metin


def test_disa_ad_verilmezse_tum_shorts(tmp_path):
    metin = disa(_seans(tmp_path)).read_text(encoding="utf-8")
    assert "## kaza" in metin and "## diger" in metin


def test_ice_yalniz_degisen_satirlari_isler_ve_bosu_siler(tmp_path):
    s = _seans(tmp_path)
    yol = disa(s)
    t = yol.read_text(encoding="utf-8")
    t = t.replace("] merhaba dunya", "] Merhaba dünya!").replace("] yanlis", "]")
    yol.write_text(t, encoding="utf-8")
    assert ice(s) == 2
    duz = json_oku(Y.arac(s) / "duzeltme.json")
    assert {(d["iz"], d["metin"], d["video"]) for d in duz} == {(1, "Merhaba dünya!", "v"), (1, "", "v")}
    assert [k.metin for k in kelimeleri_oku(s, "v", 1)] == ["Merhaba", "dünya!", "baska"]


def test_ice_iki_kez_calisinca_cift_kayit_olmaz(tmp_path):
    s = _seans(tmp_path)
    yol = disa(s)
    yol.write_text(yol.read_text(encoding="utf-8").replace("] oha", "] Oha!"), encoding="utf-8")
    ice(s)
    ice(s)
    assert len(json_oku(Y.arac(s) / "duzeltme.json")) == 1


def test_ice_var_olan_duzeltmeleri_korur(tmp_path):
    s = _seans(tmp_path)
    json_yaz(Y.arac(s) / "duzeltme.json", [{"iz": 1, "bas": 41.0, "son": 41.5, "metin": "eski", "video": "v"}])
    yol = disa(s, ["kaza"])
    yol.write_text(yol.read_text(encoding="utf-8").replace("] oha", "] Oha!"), encoding="utf-8")
    ice(s)
    assert {d["metin"] for d in json_oku(Y.arac(s) / "duzeltme.json")} == {"eski", "Oha!"}

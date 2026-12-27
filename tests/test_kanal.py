import json

import pytest

from tools.kanal import KanalHatasi, kanal, kanal_oku, seans_oyunu
from tools import yollar as Y


def _yaz(klasor, veri):
    klasor.mkdir(parents=True, exist_ok=True)
    (klasor / "kanal.json").write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")
    return klasor


def _asgari(**ek):
    return {"surum": 1, "ad": "X", "varsayilan_oyun": "g", "oyunlar": {"g": {"ad": "G"}}, **ek}


def test_eksik_alanlar_varsayilan(tmp_path):
    k = kanal_oku(_yaz(tmp_path / "k", _asgari()))
    assert k.dil == "tr" and k.mikrofon_izi is None and k.program == "nvidia"
    assert k.zaman_deseni == "%Y.%m.%d - %H.%M.%S" and k.giris and k.bitis
    o = k.oyunlar["g"]
    assert o.takip == "hareket" and o.ust_kirp == 0 and o.steam is None and o.klasor is None
    assert o.aday_adlari == {} and o.etiketler == [] and o.hashtag == []


def test_turkce_bosluklu_yol(tmp_path):
    klasor = _yaz(tmp_path / "Kanal Ş", _asgari())
    k = kanal_oku(klasor)
    assert k.mimler == klasor / "malzeme" / "mim" and k.muzik == klasor / "malzeme" / "muzik"
    assert k.seanslar == klasor / "calisma" and k.sozluk == klasor / "malzeme" / "sansur.txt"
    assert k.sesler == klasor / "malzeme" / "ses" and k.fontlar == klasor / "malzeme" / "font"


def test_renkler_tuplea_cevrilir(tmp_path):
    k = kanal_oku(_yaz(tmp_path / "k", _asgari(renkler={"serit": ["#009de0", "#1e3480", "#e2001a"],
                                                         "vurgu": "#ffc400"})))
    assert k.serit == [(0, 157, 224), (30, 52, 128), (226, 0, 26)] and k.vurgu == (255, 196, 0)


def test_ortam_degiskeni_yerel_jsonu_ezer(tmp_path, monkeypatch):
    import tools.kanal as m
    yerel = tmp_path / "yerel.json"
    yerel.write_text(json.dumps({"kanal": str(_yaz(tmp_path / "a", _asgari(ad="A")))}), encoding="utf-8")
    monkeypatch.setattr(m, "YEREL", yerel)
    monkeypatch.delenv("OYUN_VIDEO_KANAL")
    kanal.cache_clear()
    assert kanal().ad == "A"
    monkeypatch.setenv("OYUN_VIDEO_KANAL", str(_yaz(tmp_path / "b", _asgari(ad="B"))))
    kanal.cache_clear()
    assert kanal().ad == "B"


def test_kanal_yoksa_kanal_kur_der(tmp_path, monkeypatch):
    import tools.kanal as m
    monkeypatch.setattr(m, "YEREL", tmp_path / "yok.json")
    monkeypatch.delenv("OYUN_VIDEO_KANAL")
    kanal.cache_clear()
    with pytest.raises(KanalHatasi, match="kanal-kur"):
        kanal()


@pytest.mark.parametrize("veri, alan", [
    (_asgari(kayit={"mikrofon_izi": 2}), "mikrofon_izi"),
    (_asgari(oyunlar={"g": {"ad": "G", "takip": "uçak"}}), "takip"),
    (_asgari(kayit={"program": "shadowplay"}), "program"),
    (_asgari(varsayilan_oyun="yok"), "varsayilan_oyun"),
    (_asgari(surum=2), "surum"),
    (_asgari(renkler={"serit": ["#fff"]}), "serit"),
])
def test_hatali_degerler(tmp_path, veri, alan):
    with pytest.raises(KanalHatasi, match=alan):
        kanal_oku(_yaz(tmp_path / "k", veri))


def test_bozuk_json(tmp_path):
    (tmp_path / "kanal.json").write_text("{bozuk", encoding="utf-8")
    with pytest.raises(KanalHatasi, match="kanal.json"):
        kanal_oku(tmp_path)


def test_kanal_json_yok(tmp_path):
    with pytest.raises(KanalHatasi, match="kanal.json"):
        kanal_oku(tmp_path)


def test_obs_deseni(tmp_path):
    k = kanal_oku(_yaz(tmp_path / "a", _asgari(kayit={"program": "obs"})))
    assert k.zaman_deseni == "%Y-%m-%d %H-%M-%S"
    k = kanal_oku(_yaz(tmp_path / "b", _asgari(kayit={"program": "obs", "zaman_deseni": "%Y%m%d_%H%M%S"})))
    assert k.zaman_deseni == "%Y%m%d_%H%M%S"


def test_seans_oyunu_dosya_yoksa_varsayilan(tmp_path, kanal_klasoru):
    assert seans_oyunu(tmp_path).ad == kanal().oyunlar[kanal().varsayilan_oyun].ad


def test_seans_oyunu_dosyadan(tmp_path, monkeypatch):
    klasor = _yaz(tmp_path / "k", _asgari(oyunlar={"g": {"ad": "G"}, "h": {"ad": "H"}}))
    monkeypatch.setenv("OYUN_VIDEO_KANAL", str(klasor))
    kanal.cache_clear()
    s = tmp_path / "s"
    Y.arac(s).mkdir(parents=True)
    (Y.arac(s) / "seans.json").write_text('{"oyun": "h"}', encoding="utf-8")
    assert seans_oyunu(s).ad == "H"


def test_test_kanali_bugunku_davranis(kanal_klasoru):
    k = kanal()
    assert k.klasor == kanal_klasoru and k.mikrofon_izi == 1
    o = k.oyunlar[k.varsayilan_oyun]
    assert o.takip == "arac" and o.ust_kirp == 44


def test_transkript_modeli(tmp_path):
    assert kanal_oku(_yaz(tmp_path / "a", _asgari())).transkript_modeli == "medium"
    assert kanal_oku(_yaz(tmp_path / "b", _asgari(transkript_modeli="small"))).transkript_modeli == "small"
    with pytest.raises(KanalHatasi, match="transkript_modeli"):
        kanal_oku(_yaz(tmp_path / "c", _asgari(transkript_modeli="")))


def test_oyun_terimleri(tmp_path):
    k = kanal_oku(_yaz(tmp_path / "k", _asgari()))
    assert k.oyunlar["g"].terimler == []
    k = kanal_oku(_yaz(tmp_path / "k2", _asgari(oyunlar={"g": {"ad": "G", "terimler": ["E92", "N54"]}})))
    assert k.oyunlar["g"].terimler == ["E92", "N54"]
    with pytest.raises(KanalHatasi, match="terimler"):
        kanal_oku(_yaz(tmp_path / "k3", _asgari(oyunlar={"g": {"ad": "G", "terimler": "E92"}})))


def test_eski_duzen_taninir(tmp_path):
    klasor = _yaz(tmp_path / "k", _asgari())
    for alt in ("seanslar", "muzik", "efektler", "fontlar", "sozluk"):
        (klasor / alt).mkdir()
    (klasor / "sozluk" / "sansur.txt").write_text("x", encoding="utf-8")
    k = kanal_oku(klasor)
    assert k.seanslar == klasor / "seanslar" and k.muzik == klasor / "muzik" and k.sesler == klasor / "efektler"
    assert k.fontlar == klasor / "fontlar" and k.sozluk == klasor / "sozluk" / "sansur.txt"


def test_eski_mimler_klasoru_taninir(tmp_path):
    klasor = _yaz(tmp_path / "k", _asgari())
    (klasor / "mimler").mkdir()
    assert kanal_oku(klasor).mimler == klasor / "mimler"  # taşınmamış kanal bozulmaz
    (klasor / "gorseller" / "mim").mkdir(parents=True)
    assert kanal_oku(klasor).mimler == klasor / "gorseller" / "mim"


def test_dongu_varsayilan_kapali(tmp_path):
    assert kanal_oku(_yaz(tmp_path / "a", _asgari())).dongu is False
    assert kanal_oku(_yaz(tmp_path / "b", _asgari(dongu=True))).dongu is True

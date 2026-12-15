from pathlib import Path

import pytest

from tools import yollar as Y
from tools.altyazi_srt import ceviri_disa, ceviri_ice, short_ifadeleri, srt_metni
from tools.ortak import json_yaz


def _seans(tmp_path: Path) -> Path:
    s = tmp_path / "seans"
    (s / Y.KAYIT).mkdir(parents=True)
    (s / Y.ARAC).mkdir(parents=True)
    return s


def _kelime(metin, bas, son, iz=1):
    return {"metin": metin, "bas": bas, "son": son, "iz": iz}


@pytest.fixture
def seans(tmp_path):
    s = _seans(tmp_path)
    json_yaz(s / Y.ARAC / "a.iz1.kelimeler.json",
             [_kelime("Kitap", 10.0, 10.4), _kelime("gibi", 10.4, 10.7), _kelime("döndük", 10.7, 11.2),
              _kelime("Süper", 20.0, 20.5)])
    json_yaz(s / Y.ARAC / "a.iz0.kelimeler.json", [_kelime("Aynen", 12.0, 12.5, iz=0)])
    json_yaz(s / "kurgu.json", {"baslik": "X", "derleme": [], "shorts": [
        {"ad": "Kitap gibi", "parcalar": [{"video": "a.mp4", "bas": 9.0, "sure": 4.0},
                                          {"video": "a.mp4", "bas": 19.5, "sure": 2.0}]}]})
    return s


def test_ifadeler_short_zaman_cizgisinde(seans):
    ifadeler = short_ifadeleri(seans, {"ad": "Kitap gibi", "parcalar": [
        {"video": "a.mp4", "bas": 9.0, "sure": 4.0}, {"video": "a.mp4", "bas": 19.5, "sure": 2.0}]})
    assert [(round(b, 2), round(e, 2), m) for b, e, m in ifadeler] == [
        (1.0, 2.2, "Kitap gibi döndük"), (3.0, 3.5, "Aynen"), (4.5, 5.0, "Süper")]


def test_yavas_parca_zamani_iki_kat(seans):
    ifadeler = short_ifadeleri(seans, {"ad": "y", "parcalar": [{"video": "a.mp4", "bas": 9.0, "sure": 4.0,
                                                                "yavas": True}]})
    assert ifadeler[0][:2] == (pytest.approx(2.0), pytest.approx(4.4))


def test_altyazisiz_parca_atlanir_ama_sure_sayilir(seans):
    ifadeler = short_ifadeleri(seans, {"ad": "z", "parcalar": [
        {"video": "a.mp4", "bas": 9.0, "sure": 4.0, "altyazi": False}, {"video": "a.mp4", "bas": 19.5, "sure": 2.0}]})
    assert [m for _, _, m in ifadeler] == ["Süper"]
    assert ifadeler[0][0] == pytest.approx(4.5)


def test_srt_bicimi():
    assert srt_metni([(1.0, 2.25, "Merhaba"), (61.5, 62.0, "Selam")]) == (
        "1\n00:00:01,000 --> 00:00:02,250\nMerhaba\n\n2\n00:01:01,500 --> 00:01:02,000\nSelam\n")


def test_disa_tr_srt_ve_ceviri_sablonu(seans):
    sablon = ceviri_disa(seans)
    tr = Y.short(seans, "Kitap gibi") / "Kitap gibi.tr.srt"
    assert "Kitap gibi döndük" in tr.read_text(encoding="utf-8")
    metin = sablon.read_text(encoding="utf-8")
    assert "## Kitap gibi" in metin and "TR: Kitap gibi döndük" in metin and "EN: " in metin


def test_ice_en_srt_yazar_bos_ceviri_tr_kalir(seans):
    sablon = ceviri_disa(seans)
    metin = sablon.read_text(encoding="utf-8")
    metin = metin.replace("TR: Kitap gibi döndük\nEN: ", "TR: Kitap gibi döndük\nEN: We spun like a textbook")
    metin = metin.replace("TR: Aynen\nEN: ", "TR: Aynen\nEN: Exactly")
    sablon.write_text(metin, encoding="utf-8")
    yazilan = ceviri_ice(seans)
    en = (Y.short(seans, "Kitap gibi") / "Kitap gibi.en.srt").read_text(encoding="utf-8")
    assert yazilan == 1
    assert "We spun like a textbook" in en and "Exactly" in en
    assert "Süper" in en  # çevrilmeyen satır boş kalmaz, Türkçesi kalır


def test_disa_var_olan_ceviriyi_korur(seans):
    sablon = ceviri_disa(seans)
    sablon.write_text(sablon.read_text(encoding="utf-8").replace("TR: Aynen\nEN: ", "TR: Aynen\nEN: Exactly"),
                      encoding="utf-8")
    ceviri_disa(seans)
    assert "EN: Exactly" in sablon.read_text(encoding="utf-8")


def test_uzun_video_srt_giris_kaydirmali_ve_cevrilir(seans):
    plan = {"baslik": "Gece", "shorts": [], "olu_kirp": False,
            "derleme": [{"video": "a.mp4", "bas": 9.0, "sure": 4.0}]}  # uzun videoda altyazı yakılmaz, .srt yine çıkar
    json_yaz(seans / "kurgu.json", plan)
    sablon = ceviri_disa(seans)
    tr = (Y.uzun(seans) / "Gece.tr.srt").read_text(encoding="utf-8")
    assert "00:00:03,000 --> 00:00:04,200" in tr and "Kitap gibi döndük" in tr  # 2 sn kanal girişi
    metin = sablon.read_text(encoding="utf-8")
    assert "## Uzun video" in metin
    sablon.write_text(metin.replace("TR: Aynen\nEN: ", "TR: Aynen\nEN: Exactly"), encoding="utf-8")
    assert ceviri_ice(seans) == 1
    assert "Exactly" in (Y.uzun(seans) / "Gece.en.srt").read_text(encoding="utf-8")

import pytest

from tools import mim
from tools.kanal import kanal
from tools.ortak import Kelime, json_oku, json_yaz


def _k(metin, bas):
    return Kelime(metin=metin, bas=bas, son=bas + 0.4, iz=0)


@pytest.fixture
def ortam(kanal_yolu, tmp_path, monkeypatch):
    mimler = tmp_path / "mimler"
    mimler.mkdir()
    for ad in ("corolla.png", "nardo.jpg"):
        (mimler / ad).write_bytes(b"x")
    json_yaz(mimler / "katalog.json", {"mimler": [
        {"dosya": "corolla.png", "tur": "gorsel", "olay": ["araba"], "kelime": ["corolla", "gli"]},
        {"dosya": "nardo.jpg", "tur": "gorsel", "olay": ["araba"], "kelime": ["nardo gri"]},
        {"dosya": "silinmis.png", "tur": "gorsel", "olay": [], "kelime": ["kırmızı"]},
        {"dosya": "kelimesiz.png", "tur": "gorsel", "olay": []},
    ]})
    kanal_yolu(mimler=mimler)
    monkeypatch.setattr(mim, "_ses_katalogu", lambda: {
        "neden_kirmizi": {"olay": ["araba"], "kelime": ["kırmızı"]},
        "kelimesiz": {"olay": []}})
    kel = [_k("GLi'ler", 10.0), _k("geldi", 10.5), _k("kırmızı", 12.0), _k("nardo", 20.0), _k("gri", 20.4),
           _k("corolla", 50.0)]
    monkeypatch.setattr(mim, "kelimeleri_oku", lambda seans, stem, iz: kel if iz == 0 else [])
    s = tmp_path / "seans"
    s.mkdir()
    json_yaz(s / "kurgu.json", {"baslik": "x", "derleme": [], "shorts": [
        {"ad": "Bir", "parcalar": [{"video": "a.mp4", "bas": 8.0, "sure": 5.0},
                                   {"video": "a.mp4", "bas": 19.0, "sure": 3.0}]},
        {"ad": "İki", "parcalar": [{"video": "a.mp4", "bas": 49.0, "sure": 2.0}]}],
        "giris": True, "olu_kirp": False})
    return s


def test_kelime_eslesen_mim_ve_sesler(ortam):
    o = mim.oneriler(ortam, "Bir")
    assert [(x["kaynak"], x["kelime"], x["cizelge"]) for x in o] == [
        ("corolla.png", "GLi'ler", 2.0), ("neden_kirmizi", "kırmızı", 4.0), ("nardo.jpg", "nardo", 6.0)]
    assert o[1]["tur"] == "ses" and o[0]["tur"] == "gorsel"


def test_short_disindaki_ve_dosyasi_olmayan_elenir(ortam):
    assert [x["kaynak"] for x in mim.oneriler(ortam, "İki")] == ["corolla.png"]
    hepsi = mim.oneriler(ortam)
    assert "silinmis.png" not in {x["kaynak"] for x in hepsi}
    assert {x["short"] for x in hepsi} == {"Bir", "İki"}  # derleme boş: uzun video yok


def test_bilinmeyen_short(ortam):
    with pytest.raises(ValueError, match="Short yok"):
        mim.oneriler(ortam, "Yok")


def test_kullanma_isaretli_onerilmez(ortam, monkeypatch):
    yol = kanal().mimler / "katalog.json"
    k = json_oku(yol)
    k["mimler"][0]["kullanma"] = True
    json_yaz(yol, k)
    monkeypatch.setattr(mim, "_ses_katalogu", lambda: {"neden_kirmizi": {"kelime": ["kırmızı"], "kullanma": True}})
    assert [x["kaynak"] for x in mim.oneriler(ortam)] == ["nardo.jpg"]


def test_uzun_videoda_giris_dahil_zaman(ortam):
    """Uzun video parçalarında da arar; zaman kanal girişi (2 sn) dahil videodaki saniye, ağır çekim iki kat."""
    plan = json_oku(ortam / "kurgu.json")
    plan["derleme"] = [{"video": "a.mp4", "bas": 19.0, "sure": 2.0, "yavas": True},
                       {"video": "a.mp4", "bas": 48.0, "sure": 4.0}]
    json_yaz(ortam / "kurgu.json", plan)
    o = mim.oneriler(ortam, uzun=True)
    assert [(x["short"], x["kaynak"], x["cizelge"]) for x in o] == [
        (mim.UZUN, "nardo.jpg", 4.0), (mim.UZUN, "corolla.png", 8.0)]  # 2 + (20-19)*2 · 2 + 4 + 2
    hepsi = mim.oneriler(ortam)
    assert hepsi[0]["short"] == mim.UZUN and {x["short"] for x in hepsi} == {mim.UZUN, "Bir", "İki"}


def test_art_arda_ayni_mim_tek_oneri(ortam, monkeypatch):
    kel = [_k("nardo", 9.0), _k("gri", 9.4), _k("nardo", 11.0), _k("gri", 11.4)]
    monkeypatch.setattr(mim, "kelimeleri_oku", lambda seans, stem, iz: kel if iz == 0 else [])
    assert [x["cizelge"] for x in mim.oneriler(ortam, "Bir")] == [1.0]

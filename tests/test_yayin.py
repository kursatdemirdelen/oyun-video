import pytest
from PIL import Image

from tools.ortak import Kelime, json_yaz


def _seans(tmp_path, ornek_video, plan):
    s = tmp_path / "s"
    for alt in ("kayitlar", "analiz", "cikti"):
        (s / alt).mkdir(parents=True)
    ornek_video(sure=6, ad="a.mp4", klasor=s / "kayitlar")
    json_yaz(s / "analiz" / "a.iz0.kelimeler.json", [Kelime("merhaba", 1.0, 1.4, 0), Kelime("son", 4.0, 4.3, 0)])
    json_yaz(s / "kurgu.json", {"baslik": "Deneme Gecesi", "shorts": [], **plan})
    return s


def _p(bas, sure, **ek):
    return {"video": "a.mp4", "bas": bas, "sure": sure, "altyazi": True, **ek}


def test_taslak_zaman_cizelgesi_ve_konusmalar(tmp_path, ornek_video):
    from tools.yayin import taslak_yaz
    s = _seans(tmp_path, ornek_video, {"giris": True, "bitis": True, "derleme": [_p(0, 3), _p(3, 3)],
                                       "shorts": [{"ad": "kısa", "parcalar": [_p(3, 2)]}],
                                       "muzik": None})
    metin = taslak_yaz(s).read_text("utf-8")
    assert "Deneme Gecesi" in metin
    assert "00:00 giriş" in metin and "00:02 parça 1" in metin and "00:05 parça 2" in metin
    assert "00:08 bitiş" in metin and "toplam 00:20" in metin
    assert "merhaba" in metin and "son" in metin and "## Short: kısa" in metin


def test_bolum_kurallari():
    from tools.yayin import bolum_hatalari
    assert bolum_hatalari([(0, "Giriş"), (12, "A"), (30, "B")], 50) == []
    assert bolum_hatalari([(2, "A"), (12, "B"), (30, "C")], 50)        # 00:00'dan başlamıyor
    assert bolum_hatalari([(0, "A"), (30, "B")], 50)                   # 3'ten az
    assert bolum_hatalari([(0, "A"), (5, "B"), (30, "C")], 50)         # 10 sn'den kısa bölüm
    assert bolum_hatalari([(0, "A"), (12, "B"), (45, "C")], 50)        # son bölüm 5 sn


def test_ekran_goruntusu_oncelikli():
    from tools.yayin import Aday, en_iyi
    im = Image.new("RGB", (2560, 1440))
    kare = Aday(im, (0, 0, 800, 500), 100.0, "a.mp4@3.0")
    ekran = Aday(im, (0, 0, 700, 450), 90.0, "20261207220930_1.jpg")
    assert en_iyi([kare, ekran]) is ekran


def test_kapak_dosyalari(tmp_path, ornek_video, monkeypatch):
    import tools.yayin as yayin
    monkeypatch.setattr(yayin, "_arac_kutusu", lambda im, model, *a: (900, 600, 1700, 1100))
    s = _seans(tmp_path, ornek_video, {"kapak": ["E46", "SAYACI"], "derleme": [_p(0, 3)],
                                       "shorts": [{"ad": "çöp", "kapak": ["ÇÖP"], "parcalar": [_p(3, 2)]}]})
    yollar = yayin.kapak_uret(s, model=object())
    assert [y.name for y in yollar] == ["kapak.jpg", "kapak_short_çöp.jpg"]
    assert Image.open(yollar[0]).size == (1280, 720) and yollar[0].stat().st_size < 2 * 1024 * 1024
    assert Image.open(yollar[1]).size == (1080, 1920)


def test_kapak_yazisi_yoksa_basliktan():
    from tools.yayin import kapak_satirlari
    assert kapak_satirlari({"baslik": "E46 Sayacı"}) == ["E46", "SAYACI"]
    assert kapak_satirlari({"baslik": "x", "kapak": ["Bir"]}) == ["BİR"]


def test_short_kapak_yazisi_short_basligindan_ya_da_adindan(tmp_path, ornek_video, monkeypatch):
    import tools.yayin as yayin
    yazilar = []
    monkeypatch.setattr(yayin, "_arac_kutusu", lambda im, model, *a: (900, 600, 1700, 1100))
    monkeypatch.setattr(yayin, "kapak_ciz_dikey", lambda a, satirlar, vurgu=0: yazilar.append(satirlar) or Image.new("RGB", (10, 10)))
    s = _seans(tmp_path, ornek_video, {"derleme": [], "shorts": [{"ad": "cop_kamyonu", "parcalar": [_p(3, 2)]},
                                                                 {"ad": "x", "baslik": "Takla", "parcalar": [_p(3, 2)]}]})
    yayin.kapak_uret(s, model=object())
    assert yazilar == [["COP", "KAMYONU"], ["TAKLA"]]


def test_taslak_oyun_profili(tmp_path, ornek_video, kanal_degistir):
    from tools.yayin import taslak_yaz
    kanal_degistir(oyun={"ad": "Test Oyunu", "etiketler": ["a"], "hashtag": ["#b"]})
    metin = taslak_yaz(_seans(tmp_path, ornek_video, {"derleme": [_p(0, 3)], "muzik": None})).read_text("utf-8")
    assert "- Oyun: Test Oyunu" in metin and "- Etiket tabanı: a" in metin and "- Hashtag tabanı: #b" in metin

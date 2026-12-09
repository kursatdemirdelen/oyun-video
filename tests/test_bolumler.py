import pytest

from tools.bolumler import (PARAGRAF_ZORLA, BolumHatasi, bolum_onizleme_uret, bolumleri_oku, hazirla_bolumler, konusma_yogunlugu, nefes_adaylari,
                            paragraflar_cikar)
from tools.ortak import Kelime, json_oku, json_yaz


def _k(metin, bas, son, iz=1):
    return Kelime(metin, bas, son, iz)


def _akis(bas, son, adim=0.2, iz=1):
    """bas–son arası boşluksuz (aralar 0.05 sn) kelimeler."""
    out, t = [], bas
    while t + adim <= son + 1e-9:
        out.append(_k("k", round(t, 3), round(t + adim - 0.05, 3), iz))
        t += adim
    return out


def _oz(n=120, video="a.mp4"):
    return {"video": video, "adim": 0.5, "loud": [-30.0] * n, "hi": [0.1] * n, "motion": [1.0] * n,
            "mik_loud": None}


def test_paragraf_duraklamada_bolunur():
    kel = _akis(0, 25) + _akis(26, 50)
    p = paragraflar_cikar(kel, "a.mp4", 1, 1)
    assert [x.no for x in p] == [1, 2] and p[0].son <= 25.0 and p[1].bas >= 26.0


def test_paragraf_min_20_sn():
    kel = _akis(0, 10) + _akis(11, 30)  # 10. sn'de 1 sn duraklama ama 20 sn dolmadı
    assert len(paragraflar_cikar(kel, "a.mp4", 1, 1)) == 1


def test_paragraf_zorla_bolunur():
    p = paragraflar_cikar(_akis(0, 130), "a.mp4", 1, 1)
    assert all(x.son - x.bas <= PARAGRAF_ZORLA + 1e-6 for x in p) and len(p) >= 3


def test_paragraf_uzun_sessizlikte_bolunur():
    kel = _akis(0, 5) + _akis(20, 30)  # 15 sn sessizlik nefes adayı; paragraf onu kapsamaz
    assert len(paragraflar_cikar(kel, "a.mp4", 1, 1)) == 2


def test_paragraf_etiketleri():
    p = paragraflar_cikar([_k("selam", 0, 1, 1), _k("naber", 1.1, 2, 0), _k("iyi", 2.1, 2.5, 0)], "a.mp4", 7, 1)
    assert p[0].no == 7 and p[0].satirlar == [("Mikrofon", "selam"), ("Sistem", "naber iyi")]


def test_paragraf_mikrofonsuz_hepsi_sistem():
    p = paragraflar_cikar([_k("selam", 0, 1, 1)], "a.mp4", 1, None)
    assert p[0].satirlar == [("Sistem", "selam")]


def test_paragraf_bos():
    assert paragraflar_cikar([], "a.mp4", 1, 1) == []


def test_nefes_adayi_6_sn():
    kel = _akis(0, 10) + _akis(14, 30) + _akis(40, 60)  # 10–14 (4 sn) aday değil, 30–40 aday
    oz = _oz()
    oz["motion"][70:76] = [9.0] * 6  # 35–38 sn en hareketli
    n = nefes_adaylari(kel, oz, arac=[], video="a.mp4", sure=60)
    assert [(x["bas"], x["son"]) for x in n] == [(pytest.approx(29.95), 40.0)]
    assert n[0]["nefes_bas"] == pytest.approx(35.0)


def test_nefes_basta_ve_sonda():
    n = nefes_adaylari(_akis(10, 20), _oz(), arac=[], video="a.mp4", sure=40)
    assert [(x["bas"], round(x["son"], 2)) for x in n] == [(0.0, 10.0), (pytest.approx(19.95), 40.0)]


def test_nefes_menu_disarida():
    kel = _akis(0, 30) + _akis(40, 60)
    assert nefes_adaylari(kel, _oz(), arac=[0.0] * 60, video="a.mp4", sure=60) == []


def test_yogunluk():
    assert konusma_yogunlugu([_k("a", 0, 1)] * 50, 600) == pytest.approx(5.0)
    assert konusma_yogunlugu([], 0) == 0.0


def _seans(tmp_path, ornek_video, kayitlar, gercek=False):
    """kayitlar: {ad: (süre sn, iz1 kelimeleri)}; gercek=False ise kayıt boş dosya (paragraf adımı videoyu açmaz)."""
    s = tmp_path / "s"
    (s / "kayitlar").mkdir(parents=True)
    for ad, (sure, kel) in kayitlar.items():
        v = ornek_video(sure=sure, ad=ad, klasor=s / "kayitlar") if gercek else s / "kayitlar" / ad
        v.touch()
        n = int(sure / 0.5)
        json_yaz(s / "analiz" / f"{v.stem}.ozellik.json", _oz(n, ad))
        json_yaz(s / "analiz" / f"{v.stem}.iz0.kelimeler.json", [])
        json_yaz(s / "analiz" / f"{v.stem}.iz1.kelimeler.json", kel)
    return s


def test_hazirla_paragraf_ve_nefes_yazar(tmp_path, ornek_video):
    s = _seans(tmp_path, ornek_video, {"x.01.mp4": (60, _akis(0, 25) + _akis(26, 45)),
                                       "x.02.mp4": (30, _akis(0, 22))})
    sonuc = hazirla_bolumler(s)
    p = json_oku(s / "onizleme" / "paragraflar.json")
    assert sonuc == {"paragraf": 3, "yedek": []}
    assert [(x["no"], x["video"]) for x in p] == [(1, "x.01.mp4"), (2, "x.01.mp4"), (3, "x.02.mp4")]
    assert json_oku(s / "onizleme" / "nefes.json")[0]["video"] == "x.01.mp4"
    md = (s / "onizleme" / "konusma.md").read_text(encoding="utf-8")
    assert "[1] 01 · 00:00–00:25" in md and "[3] 02 ·" in md and "Mikrofon: k k" in md


def test_yogunluk_dusukse_yedek(tmp_path, ornek_video):
    s = _seans(tmp_path, ornek_video, {"az.mp4": (8, [_k("tek", 1, 1.5)])}, gercek=True)  # 7.5 kelime/dk
    sonuc = hazirla_bolumler(s)
    assert sonuc["yedek"] == ["az.mp4"] and sonuc["paragraf"] == 0
    assert (s / "onizleme" / "adaylar.md").exists()


def _bolumlu_seans(tmp_path, bolumler, gercek=False, ornek_video=None):
    """Paragraflar: 1–3 a.mp4 (0–20, 21–40, 41–60), 4–5 b.mp4 (0–20, 21–40)."""
    s = tmp_path / "s"
    o = s / "onizleme"
    p = [{"no": 1, "video": "a.mp4", "bas": 1.0, "son": 20.0, "satirlar": []},
         {"no": 2, "video": "a.mp4", "bas": 21.0, "son": 40.0, "satirlar": []},
         {"no": 3, "video": "a.mp4", "bas": 41.0, "son": 59.9, "satirlar": []},
         {"no": 4, "video": "b.mp4", "bas": 0.0, "son": 20.0, "satirlar": []},
         {"no": 5, "video": "b.mp4", "bas": 21.0, "son": 40.0, "satirlar": []}]
    json_yaz(o / "paragraflar.json", p)
    for ad, n in (("a.mp4", 120), ("b.mp4", 80)):
        json_yaz(s / "analiz" / f"{ad[0]}.ozellik.json", _oz(n, ad))
    json_yaz(o / "bolumler.json", bolumler)
    return s


def _b(no, a, b, baslik="Başlık"):
    return {"no": no, "baslik": baslik, "ozet": "özet", "paragraflar": [a, b]}


def test_bolum_zamanlari(tmp_path):
    s = _bolumlu_seans(tmp_path, [_b(1, 1, 2), _b(2, 3, 3), _b(3, 4, 5)])
    b = bolumleri_oku(s)
    assert [(x.no, x.video) for x in b] == [(1, "a.mp4"), (2, "a.mp4"), (3, "b.mp4")]
    assert b[0].bas == pytest.approx(0.7) and b[0].son == pytest.approx(40.3)
    assert b[1].son == pytest.approx(60.0)  # kayıt süresine kırpılır
    assert b[2].bas == 0.0 and b[0].paragraflar == (1, 2) and b[0].baslik == "Başlık"


@pytest.mark.parametrize("kotu, parca", [
    ([_b(1, 1, 99)], "99"),
    ([_b(1, 3, 1)], "ters"),
    ([_b(1, 1, 2), _b(2, 2, 3)], "çakış"),
    ([_b(1, 1, 1), _b(1, 2, 2)], "no"),
    ([_b(1, 3, 4)], "kayıt"),
    ([_b(1, 1, 1, baslik="")], "başlık"),
])
def test_bolum_dogrulama_hatalari(tmp_path, kotu, parca):
    s = _bolumlu_seans(tmp_path, kotu)
    with pytest.raises(BolumHatasi, match=parca):
        bolumleri_oku(s)


def test_bolum_dosyasi_yok(tmp_path):
    s = _bolumlu_seans(tmp_path, [])
    (s / "onizleme" / "bolumler.json").unlink()
    with pytest.raises(BolumHatasi, match="bolumler.json"):
        bolumleri_oku(s)


def test_bolum_onizleme_dosyalari(tmp_path, ornek_video):
    s = tmp_path / "s"
    ornek_video(sure=6, ad="a.mp4", klasor=s / "kayitlar")
    json_yaz(s / "analiz" / "a.ozellik.json", _oz(12, "a.mp4"))
    json_yaz(s / "onizleme" / "paragraflar.json", [
        {"no": 1, "video": "a.mp4", "bas": 0.5, "son": 2.5, "satirlar": []},
        {"no": 2, "video": "a.mp4", "bas": 3.0, "son": 5.5, "satirlar": []}])
    json_yaz(s / "onizleme" / "bolumler.json", [_b(1, 1, 1, "İlk konu"), _b(2, 2, 2, "İkinci | konu")])
    md = bolum_onizleme_uret(s).read_text(encoding="utf-8")
    for no in ("01", "02"):
        assert (s / "onizleme" / f"bolum_{no}.jpg").exists() and (s / "onizleme" / f"bolum_{no}.mp4").exists()
    assert "| 1 | a | 00:00–00:03 | 0:03 | İlk konu | özet |" in md
    assert "İkinci / konu" in md and "Toplam: 0:06" in md

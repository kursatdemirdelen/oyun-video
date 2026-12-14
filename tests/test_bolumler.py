import pytest

from tools.bolumler import (NEFES_SN, PARAGRAF_ZORLA, BolumHatasi, derleme_kur, derleme_yaz, bolum_onizleme_uret, bolumleri_oku, hazirla_bolumler, konusma_yogunlugu, nefes_adaylari,
                            paragraflar_cikar)
from tools.ortak import Kelime, json_oku, json_yaz
from tools import yollar as Y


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
    (s / Y.KAYIT).mkdir(parents=True)
    for ad, (sure, kel) in kayitlar.items():
        v = ornek_video(sure=sure, ad=ad, klasor=s / Y.KAYIT) if gercek else s / Y.KAYIT / ad
        v.touch()
        n = int(sure / 0.5)
        json_yaz(s / Y.ARAC / f"{v.stem}.ozellik.json", _oz(n, ad))
        json_yaz(s / Y.ARAC / f"{v.stem}.iz0.kelimeler.json", [])
        json_yaz(s / Y.ARAC / f"{v.stem}.iz1.kelimeler.json", kel)
    return s


def test_hazirla_paragraf_ve_nefes_yazar(tmp_path, ornek_video):
    s = _seans(tmp_path, ornek_video, {"x.01.mp4": (60, _akis(0, 25) + _akis(26, 45)),
                                       "x.02.mp4": (30, _akis(0, 22))})
    sonuc = hazirla_bolumler(s)
    p = json_oku(s / Y.SECIM / "paragraflar.json")
    assert sonuc == {"paragraf": 3, "yedek": []}
    assert [(x["no"], x["video"]) for x in p] == [(1, "x.01.mp4"), (2, "x.01.mp4"), (3, "x.02.mp4")]
    assert json_oku(s / Y.SECIM / "nefes.json")[0]["video"] == "x.01.mp4"
    md = (s / Y.SECIM / "konusma.md").read_text(encoding="utf-8")
    assert "[1] 01 · 00:00–00:25" in md and "[3] 02 ·" in md and "Mikrofon: k k" in md


def test_yogunluk_dusukse_yedek(tmp_path, ornek_video):
    s = _seans(tmp_path, ornek_video, {"az.mp4": (8, [_k("tek", 1, 1.5)])}, gercek=True)  # 7.5 kelime/dk
    sonuc = hazirla_bolumler(s)
    assert sonuc["yedek"] == ["az.mp4"] and sonuc["paragraf"] == 0
    assert (s / Y.SECIM / "adaylar.md").exists()


def test_gece_cevabi_yogunluk_tahminini_ezer(tmp_path, monkeypatch):
    from tools import adaylar, tercih
    monkeypatch.setattr(adaylar, "adaylari_bul", lambda s, sadece=None: [])
    monkeypatch.setattr(adaylar, "onizleme_uret", lambda s, a: None)
    az = {"az.mp4": (60, [_k("tek", 1, 1.5)])}
    cok = {"cok.mp4": (60, [_k(f"k{i}", i, i + 0.5) for i in range(1, 50)])}
    s = _seans(tmp_path / "1", None, az)
    tercih.yaz(s, gece="sohbet")
    assert hazirla_bolumler(s)["yedek"] == []
    s = _seans(tmp_path / "2", None, cok)
    tercih.yaz(s, gece="surus")
    assert hazirla_bolumler(s)["yedek"] == ["cok.mp4"]


def _bolumlu_seans(tmp_path, bolumler, gercek=False, ornek_video=None):
    """Paragraflar: 1–3 a.mp4 (0–20, 21–40, 41–60), 4–5 b.mp4 (0–20, 21–40)."""
    s = tmp_path / "s"
    o = s / Y.SECIM
    p = [{"no": 1, "video": "a.mp4", "bas": 1.0, "son": 20.0, "satirlar": []},
         {"no": 2, "video": "a.mp4", "bas": 21.0, "son": 40.0, "satirlar": []},
         {"no": 3, "video": "a.mp4", "bas": 41.0, "son": 59.9, "satirlar": []},
         {"no": 4, "video": "b.mp4", "bas": 0.0, "son": 20.0, "satirlar": []},
         {"no": 5, "video": "b.mp4", "bas": 21.0, "son": 40.0, "satirlar": []}]
    json_yaz(o / "paragraflar.json", p)
    for ad, n in (("a.mp4", 120), ("b.mp4", 80)):
        json_yaz(s / Y.ARAC / f"{ad[0]}.ozellik.json", _oz(n, ad))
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
    (s / Y.SECIM / "bolumler.json").unlink()
    with pytest.raises(BolumHatasi, match="bolumler.json"):
        bolumleri_oku(s)


def test_bolum_onizleme_dosyalari(tmp_path, ornek_video):
    s = tmp_path / "s"
    ornek_video(sure=6, ad="a.mp4", klasor=s / Y.KAYIT)
    json_yaz(s / Y.ARAC / "a.ozellik.json", _oz(12, "a.mp4"))
    json_yaz(s / Y.SECIM / "paragraflar.json", [
        {"no": 1, "video": "a.mp4", "bas": 0.5, "son": 2.5, "satirlar": []},
        {"no": 2, "video": "a.mp4", "bas": 3.0, "son": 5.5, "satirlar": []}])
    json_yaz(s / Y.SECIM / "bolumler.json", [_b(1, 1, 1, "İlk konu"), _b(2, 2, 2, "İkinci | konu")])
    md = bolum_onizleme_uret(s).read_text(encoding="utf-8")
    for no in ("01", "02"):
        assert (s / Y.SECIM / f"bolum_{no}.jpg").exists() and (s / Y.SECIM / f"bolum_{no}.mp4").exists()
    assert "| 1 | a | 00:00–00:03 | 0:03 | İlk konu | özet |" in md
    assert "İkinci / konu" in md and "Toplam: 0:06" in md


def _derleme_seansi(tmp_path):
    """Bölüm 1: a 10–70, 2: a 90–150 (arada nefes 72–88), 3: b 5–65; bölüm 4: a 151–170 (2'ye bitişik)."""
    s = tmp_path / "s"
    o = s / Y.SECIM
    json_yaz(o / "paragraflar.json", [
        {"no": 1, "video": "a.mp4", "bas": 10.3, "son": 69.7, "satirlar": []},
        {"no": 2, "video": "a.mp4", "bas": 90.3, "son": 149.7, "satirlar": []},
        {"no": 3, "video": "a.mp4", "bas": 150.3, "son": 169.7, "satirlar": []},
        {"no": 4, "video": "b.mp4", "bas": 5.3, "son": 64.7, "satirlar": []}])
    json_yaz(o / "bolumler.json", [_b(1, 1, 1, "A"), _b(2, 2, 2, "B"), _b(3, 4, 4, "C"), _b(4, 3, 3, "D")])
    json_yaz(o / "nefes.json", [{"video": "a.mp4", "bas": 72.0, "son": 88.0, "nefes_bas": 80.0},
                                {"video": "b.mp4", "bas": 70.0, "son": 80.0, "nefes_bas": 71.0}])
    json_yaz(s / Y.ARAC / "a.ozellik.json", _oz(400, "a.mp4"))
    json_yaz(s / Y.ARAC / "b.ozellik.json", _oz(200, "b.mp4"))
    return s


def test_derleme_nefes_kurallari(tmp_path):
    s = _derleme_seansi(tmp_path)
    p = derleme_kur(s, [1, 2, 3])
    assert [x.get("bolum") for x in p] == [1, None, 2, 3]  # 2→3 farklı kayıt: nefes yok
    assert p[1] == {"video": "a.mp4", "bas": 80.0, "sure": NEFES_SN, "altyazi": False}
    assert p[0] == {"video": "a.mp4", "bas": 10.0, "sure": 60.0, "altyazi": False, "hizala": False, "bolum": 1}
    assert [x.get("bolum") for x in derleme_kur(s, [2, 1])] == [2, 1]  # geri gidiyor: nefes yok
    assert [x.get("bolum") for x in derleme_kur(s, [2, 4])] == [2, 4]  # arada sessizlik yok
    assert all(x["altyazi"] is False for x in derleme_kur(s, [1, 2]))


def test_derleme_nefes_bolum_icine_tasmaz(tmp_path):
    s = _derleme_seansi(tmp_path)
    json_yaz(s / Y.SECIM / "nefes.json", [{"video": "a.mp4", "bas": 69.7, "son": 90.3, "nefes_bas": 69.7}])
    nefes = derleme_kur(s, [1, 2])[1]
    assert nefes["bas"] >= 70.0 and nefes["bas"] + NEFES_SN <= 90.0


def test_derleme_olmayan_bolum(tmp_path):
    with pytest.raises(BolumHatasi, match="7"):
        derleme_kur(_derleme_seansi(tmp_path), [1, 7])


def test_derleme_cli_kurgu_yazar(tmp_path):
    s = _derleme_seansi(tmp_path)
    json_yaz(s / "kurgu.json", {"baslik": "Gece", "derleme": [], "shorts": [{"ad": "x", "parcalar": []}],
                                "muzik": {"dosya": "m.mp3"}})
    derleme_yaz(s, [1, 2])
    k = json_oku(s / "kurgu.json")
    assert k["baslik"] == "Gece" and k["shorts"] == [{"ad": "x", "parcalar": []}]
    assert k["olu_kirp"] is False and k["muzik"] == {"dosya": "m.mp3"}  # susturma müziğe göre seçilir
    assert [x.get("bolum") for x in k["derleme"]] == [1, None, 2]


def test_derleme_cli_kurgu_yoksa_olusturur(tmp_path):
    s = _derleme_seansi(tmp_path)
    derleme_yaz(s, [3])
    k = json_oku(s / "kurgu.json")
    assert k["baslik"] == "" and k["shorts"] == [] and "muzik" not in k and len(k["derleme"]) == 1


def _kelimeli(tmp_path, kel):
    s = _derleme_seansi(tmp_path)
    json_yaz(s / Y.ARAC / "a.iz0.kelimeler.json", [])
    json_yaz(s / Y.ARAC / "a.iz1.kelimeler.json", kel)
    return s


def test_derleme_uzun_sessizlik_kisalir(tmp_path):
    s = _kelimeli(tmp_path, [_k("a", 10.3, 30.0), _k("b", 33.0, 69.7)])  # bölüm 1 içinde 3 sn boşluk
    p = derleme_kur(s, [1])
    assert [(x["bas"], x["sure"], x["bolum"]) for x in p] == [(10.0, 20.25, 1), (32.75, 37.25, 1)]
    assert all(x["altyazi"] is False for x in p)


def test_derleme_kisa_sessizlik_kalir(tmp_path):
    s = _kelimeli(tmp_path, [_k("a", 10.3, 30.0), _k("b", 31.5, 69.7)])  # 1.5 sn
    assert len(derleme_kur(s, [1])) == 1


def test_derleme_sessiz_kalsin(tmp_path):
    s = _kelimeli(tmp_path, [_k("a", 10.3, 30.0), _k("b", 33.0, 69.7)])
    assert len(derleme_kur(s, [1], sessiz_kisalt=False)) == 1
    derleme_yaz(s, [1], sessiz_kisalt=False)
    assert len(json_oku(s / "kurgu.json")["derleme"]) == 1


def test_derleme_kisaltma_nefesle_birlikte(tmp_path):
    s = _kelimeli(tmp_path, [_k("a", 10.3, 30.0), _k("b", 33.0, 69.7), _k("c", 90.3, 149.7)])
    assert [x.get("bolum") for x in derleme_kur(s, [1, 2])] == [1, 1, None, 2]


def _uc_parcali_plan(giris):
    return {"baslik": "Uzun Deneme", "giris": giris, "bitis": False, "olu_kirp": False, "shorts": [],
            "derleme": [{"video": "a.mp4", "bas": 0, "sure": 2, "bolum": 1}, {"video": "a.mp4", "bas": 3, "sure": 2},
                        {"video": "a.mp4", "bas": 5, "sure": 1, "bolum": 2}]}


def test_kesim_anlari(tmp_path):
    from tools.bolumler import kesim_anlari
    assert kesim_anlari(_uc_parcali_plan(False), tmp_path) == [2.0, 4.0]
    assert kesim_anlari(_uc_parcali_plan(True), tmp_path) == [4.0, 6.0]  # giriş 2 sn


def test_kesim_seridi(tmp_path, ornek_video):
    from PIL import Image
    from tools.bolumler import KESIM_KARE_GEN, kesim_seridi
    s = tmp_path / "s"
    v = ornek_video(sure=6, ad="Uzun Deneme.mp4", klasor=s / Y.YUKLE, boyut="640x360")
    json_yaz(s / "kurgu.json", _uc_parcali_plan(False))
    yol = kesim_seridi(s, v)
    assert yol == Y.secim(s) / "kesimler.jpg"
    gen, _ = Image.open(yol).size
    assert 4 * KESIM_KARE_GEN <= gen <= 4 * KESIM_KARE_GEN + 40  # 2 kesim × (önce, sonra)


def test_derleme_bolum_parcalari_vurusa_hizalanmaz(tmp_path):
    from tools.kurgu import beat_hizala
    s = _kelimeli(tmp_path, [_k("a", 10.3, 30.0), _k("b", 33.0, 69.7), _k("c", 90.3, 149.7)])
    p = derleme_kur(s, [1, 2])
    assert all(x.get("hizala") is False for x in p if x.get("bolum"))
    assert [round(x["sure"], 2) for x in beat_hizala(p, 120) if x.get("bolum")] == \
        [round(x["sure"], 2) for x in p if x.get("bolum")]

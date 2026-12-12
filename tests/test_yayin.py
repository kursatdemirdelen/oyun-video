import pytest
from PIL import Image

from tools.ortak import Kelime, json_yaz
from tools import yollar as Y


def _seans(tmp_path, ornek_video, plan):
    s = tmp_path / "s"
    for alt in (Y.KAYIT, Y.ARAC, Y.SECIM):
        (s / alt).mkdir(parents=True)
    ornek_video(sure=6, ad="a.mp4", klasor=s / Y.KAYIT)
    json_yaz(s / Y.ARAC / "a.iz0.kelimeler.json", [Kelime("merhaba", 1.0, 1.4, 0), Kelime("son", 4.0, 4.3, 0)])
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
    assert yollar == [Y.uzun(s) / "kapak.jpg", Y.short(s, "çöp") / "kapak.jpg"]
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
    monkeypatch.setattr(yayin, "kapak_ciz_dikey", lambda a, satirlar, vurgu=0, mim=None: yazilar.append(satirlar) or Image.new("RGB", (10, 10)))
    s = _seans(tmp_path, ornek_video, {"derleme": [], "shorts": [{"ad": "cop_kamyonu", "parcalar": [_p(3, 2)]},
                                                                 {"ad": "x", "baslik": "Takla", "parcalar": [_p(3, 2)]}]})
    yayin.kapak_uret(s, model=object())
    assert yazilar == [["COP", "KAMYONU"], ["TAKLA"]]


def test_taslak_oyun_profili(tmp_path, ornek_video, kanal_degistir):
    from tools.yayin import taslak_yaz
    kanal_degistir(oyun={"ad": "Test Oyunu", "etiketler": ["a"], "hashtag": ["#b"]})
    metin = taslak_yaz(_seans(tmp_path, ornek_video, {"derleme": [_p(0, 3)], "muzik": None})).read_text("utf-8")
    assert "- Oyun: Test Oyunu" in metin and "- Etiket tabanı: a" in metin and "- Hashtag tabanı: #b" in metin


def test_short_kapak_yazi_ve_logo_kanal_izgarasinda_kesilmez():
    """Kanal sayfası Short kapağını 2:3 kırpar (üst/alt 150 px görünmez); yazı ve logo görünen bantta kalmalı."""
    import numpy as np
    from tools.yayin import Aday, KISA_GORUNUR, kapak_ciz_dikey
    kare = Image.new("RGB", (2560, 1440), (110, 110, 110))
    a = np.asarray(kapak_ciz_dikey(Aday(kare, None, 1.0, "a.mp4@1.0", 44), ["ÇÖP KAMYONUM", "DAHA GÜZEL"]))
    beyaz = a.min(axis=2) > 235                       # yalnız yazı ve logo bu kadar açık
    g0, g1 = KISA_GORUNUR
    assert not beyaz[:g0].any() and not beyaz[g1:].any()
    assert beyaz[g0:g1].sum() > 5000


def test_short_kapak_dolu_kadraj_arabayi_ortalar():
    """Bulanık şerit yok: kare tüm kapağı kaplar ve araba yatayda ortadadır."""
    import numpy as np
    from tools.yayin import Aday, kapak_ciz_dikey
    kare = Image.new("RGB", (2560, 1440), (40, 90, 40))
    kare.paste((220, 20, 20), (1500, 700, 1900, 950))   # "araba"
    a = np.asarray(kapak_ciz_dikey(Aday(kare, (1500, 700, 1900, 950), 1.0, "a.mp4@1.0", 44), ["X"])).astype(int)
    kirmizi = (a[..., 0] > 150) & (a[..., 1] < 80)
    ys, xs = np.nonzero(kirmizi)
    assert abs(xs.mean() - 540) < 40
    assert 0.45 < ys.mean() / 1920 < 0.75             # yazının altında, görünen bantta
    assert a[1820, 540, 1] > 75                       # alt bölge karartılmış bulanık şerit değil, kare


def test_taslak_short_kunyesi(tmp_path, ornek_video):
    """Short videosunda künye yok; açıklama taslağında Short'un kendi müziğinin (yoksa planınkinin) künyesi."""
    from tools.yayin import taslak_yaz
    s = _seans(tmp_path, ornek_video, {"derleme": [], "muzik": {"dosya": "m.mp3", "kunye": "Müzik: Ana"},
                                       "shorts": [{"ad": "x", "parcalar": [_p(0, 2)],
                                                   "muzik": {"dosya": "o.mp3", "kunye": "Müzik: Özel"}},
                                                  {"ad": "y", "parcalar": [_p(0, 2)]},
                                                  {"ad": "z", "parcalar": [_p(0, 2)], "muzik": None}]})
    metin = taslak_yaz(s).read_text("utf-8")
    x, y, z = (metin.split(f"## Short: {a}")[1].split("##")[0] for a in "xyz")
    assert "Müzik: Özel" in x and "Müzik: Ana" in y and "Müzik:" not in z


def test_short_kapak_yazisi_kaynagi():
    from tools.yayin import short_kapak_yazisi
    assert short_kapak_yazisi({"ad": "a_b", "ust_yazi": "Dağda tandem"}) == ["DAĞDA", "TANDEM"]
    assert short_kapak_yazisi({"ad": "a_b", "ust_yazi": "x", "kapak": ["Özel"]}) == ["ÖZEL"]
    assert short_kapak_yazisi({"ad": "a_b", "baslik": "Kem göz"}) == ["KEM", "GÖZ"]
    assert short_kapak_yazisi({"ad": "a_b"}) == ["A", "B"]


def test_taslak_kapaklari_plandakiler(tmp_path, ornek_video):
    """Kapaklar satırı yalnız plandaki bölümlerin var olan kapaklarını listeler (eski Short kapakları girmez)."""
    from tools.yayin import taslak_yaz
    s = _seans(tmp_path, ornek_video, {"derleme": [], "shorts": [{"ad": "yeni", "parcalar": [_p(0, 2)]},
                                                                {"ad": "uretilmedi", "parcalar": [_p(0, 2)]}]})
    for k in (Y.uzun(s), Y.short(s, "yeni"), Y.short(s, "eski")):
        k.mkdir(parents=True)
        (k / "kapak.jpg").write_bytes(b"x")
    satir = next(x for x in taslak_yaz(s).read_text("utf-8").splitlines() if x.startswith("- Kapaklar:"))
    assert satir == "- Kapaklar: Shorts/yeni/kapak.jpg"


def _bolumlu(tmp_path, ornek_video, sureler, giris=True):
    """sureler: bölüm süreleri; ilk ikisi arasında 3 sn nefes."""
    parcalar, t, par, bol = [], 0.0, [], []
    for i, sure in enumerate(sureler, 1):
        if i == 2:
            parcalar.append(_p(t, 3, altyazi=False))
            t += 3
        parcalar.append(_p(t, sure, altyazi=False, bolum=i))
        par.append({"no": i, "video": "a.mp4", "bas": t + 0.3, "son": t + sure - 0.3, "satirlar": []})
        bol.append({"no": i, "baslik": "ABC"[i - 1], "ozet": "", "paragraflar": [i, i]})
        t += sure
    s = _seans(tmp_path, ornek_video, {"giris": giris, "bitis": True, "olu_kirp": False, "derleme": parcalar})
    json_yaz(s / Y.SECIM / "paragraflar.json", par)
    json_yaz(s / Y.SECIM / "bolumler.json", bol)
    json_yaz(s / Y.ARAC / "a.ozellik.json", {"video": "a.mp4", "adim": 0.5, "loud": [0.0] * 1000})
    return s


def test_youtube_bolumleri(tmp_path, ornek_video):
    from tools.ortak import json_oku
    from tools.yayin import taslak_yaz, youtube_bolumleri
    s = _bolumlu(tmp_path, ornek_video, [60, 30, 45])
    plan = json_oku(s / "kurgu.json")
    assert youtube_bolumleri(plan, s) == ["00:00 A", "01:05 B", "01:35 C"]  # giriş ilk bölüme katılır
    metin = taslak_yaz(s).read_text("utf-8")
    assert "## YouTube bölümleri" in metin and "01:35 C" in metin


def test_youtube_bolumleri_girissiz(tmp_path, ornek_video):
    from tools.ortak import json_oku
    from tools.yayin import youtube_bolumleri
    s = _bolumlu(tmp_path, ornek_video, [60, 30, 45], giris=False)
    assert youtube_bolumleri(json_oku(s / "kurgu.json"), s) == ["00:00 A", "01:03 B", "01:33 C"]


@pytest.mark.parametrize("sureler", [[60, 30], [60, 8, 45]])
def test_youtube_bolumleri_kurallar(tmp_path, ornek_video, sureler):
    from tools.ortak import json_oku
    from tools.yayin import taslak_yaz, youtube_bolumleri
    s = _bolumlu(tmp_path, ornek_video, sureler)
    assert youtube_bolumleri(json_oku(s / "kurgu.json"), s) == []
    assert "## YouTube bölümleri" not in taslak_yaz(s).read_text("utf-8")


def test_youtube_bolumleri_bolumsuz_plan(tmp_path, ornek_video):
    from tools.yayin import youtube_bolumleri
    s = _seans(tmp_path, ornek_video, {"derleme": [_p(0, 3)]})
    assert youtube_bolumleri({"derleme": [_p(0, 3)]}, s) == []


def test_hazir_kapak_ezilmez(tmp_path, ornek_video):
    import tools.yayin as yayin
    s = _seans(tmp_path, ornek_video, {"derleme": [_p(0, 3)], "kapak_dosya": "elle.jpg",
                                       "shorts": [{"ad": "ş", "kapak_dosya": "elle.jpg", "parcalar": [_p(3, 2)]}]})
    (s / "elle.jpg").write_bytes(b"hazir")
    yollar = yayin.kapak_uret(s, model=object())
    assert [y.read_bytes() for y in yollar] == [b"hazir", b"hazir"]
    (s / "elle.jpg").unlink()
    with pytest.raises(ValueError, match="kapak_dosya yok"):
        yayin.kapak_uret(s, model=object())


def test_kapak_karesi_elle(tmp_path, ornek_video, monkeypatch):
    import tools.yayin as yayin
    kaynaklar = []
    monkeypatch.setattr(yayin, "_arac_kutusu", lambda im, model, *a: (900, 600, 1700, 1100))
    monkeypatch.setattr(yayin, "en_iyi", lambda a: kaynaklar.extend(x.kaynak for x in a) or a[0])
    s = _seans(tmp_path, ornek_video, {"derleme": [_p(0, 3)], "shorts": [], "kapak_kare": {"video": "a.mp4", "zaman": 4.0}})
    yayin.kapak_uret(s, model=object())
    assert kaynaklar and all(4.0 <= float(k.split("@")[1]) <= 4.5 for k in kaynaklar)


def _yayin_dosyasi(s):
    return s / Y.YUKLE / Y.YAYIN


def test_taslak_elle_yazilani_korur(tmp_path, ornek_video):
    from tools.yayin import TASLAK_ISARETI, taslak_yaz
    s = _seans(tmp_path, ornek_video, {"derleme": [_p(0, 3)], "muzik": None})
    yol = _yayin_dosyasi(s)
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(f"# Elle başlık\nAçıklama.\n\n{TASLAK_ISARETI}\n\neski taslak\n", encoding="utf-8")
    metin = taslak_yaz(s).read_text("utf-8")
    assert metin.startswith("# Elle başlık\nAçıklama.\n") and "eski taslak" not in metin
    assert metin.count(TASLAK_ISARETI) == 1 and "Deneme Gecesi" in metin.split(TASLAK_ISARETI)[1]


def test_taslak_isaretsiz_elle_dosyaya_eklenir(tmp_path, ornek_video):
    from tools.yayin import TASLAK_ISARETI, taslak_yaz
    s = _seans(tmp_path, ornek_video, {"derleme": [_p(0, 3)], "muzik": None})
    yol = _yayin_dosyasi(s)
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text("# Elle başlık\nAçıklama.\n", encoding="utf-8")
    metin = taslak_yaz(s).read_text("utf-8")
    assert metin.startswith("# Elle başlık\nAçıklama.\n") and TASLAK_ISARETI in metin


def test_taslak_eski_otomatik_dosyanin_ustune_yazar(tmp_path, ornek_video):
    from tools.yayin import TASLAK_ISARETI, taslak_yaz
    s = _seans(tmp_path, ornek_video, {"derleme": [_p(0, 3)], "muzik": None})
    ilk = taslak_yaz(s).read_text("utf-8")
    assert TASLAK_ISARETI not in ilk
    assert taslak_yaz(s).read_text("utf-8") == ilk


def _kapak_mimli_seans(tmp_path, ornek_video, kanal_yolu, monkeypatch, km_uzun, km_short):
    import subprocess
    import tools.yayin as yayin
    from tools.ortak import FF
    mimler = tmp_path / "mimler"
    mimler.mkdir()
    Image.new("RGB", (400, 400), (255, 0, 0)).save(mimler / "kirmizi.png")
    subprocess.run([FF, "-v", "error", "-f", "lavfi", "-i", "color=c=lime:s=320x240:r=30:d=4", "-c:v", "libx264",
                    "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(mimler / "yesil.mp4")], check=True)
    kanal_yolu(mimler=mimler)
    monkeypatch.setattr(yayin, "_arac_kutusu", lambda im, model, *a: (900, 600, 1700, 1100))
    sh = {"ad": "k", "kapak": ["K"], "parcalar": [_p(3, 2)], **({"kapak_mim": km_short} if km_short else {})}
    return _seans(tmp_path, ornek_video, {"kapak": ["A"], "derleme": [_p(0, 3)], "shorts": [sh],
                                          **({"kapak_mim": km_uzun} if km_uzun else {})})


def _baskin(yol, xy, kanal):
    r = Image.open(yol).convert("RGB").getpixel(xy)
    return r[kanal] > 180 and all(r[i] < 90 for i in range(3) if i != kanal)


def test_kapak_mim_sag_altta(tmp_path, ornek_video, kanal_yolu, monkeypatch):
    import tools.yayin as yayin
    s = _kapak_mimli_seans(tmp_path, ornek_video, kanal_yolu, monkeypatch,
                           {"dosya": "kirmizi.png"}, {"dosya": "yesil.mp4", "zaman": 1.0})
    uzun, short = yayin.kapak_uret(s, model=object())
    assert _baskin(uzun, (1103, 558), 0)        # yatay: sağ altta kırmızı görsel mim
    assert _baskin(short, (848, 1538), 1)       # dikey: görünür bandın sağ altında yeşil video karesi
    assert not _baskin(uzun, (300, 558), 0)     # sol tarafa taşmaz


def test_kapak_mim_yoksa_kapak_degismez(tmp_path, ornek_video, kanal_yolu, monkeypatch):
    import tools.yayin as yayin
    s = _kapak_mimli_seans(tmp_path, ornek_video, kanal_yolu, monkeypatch, None, None)
    uzun, short = yayin.kapak_uret(s, model=object())
    assert not _baskin(uzun, (1103, 558), 0) and not _baskin(short, (848, 1538), 1)


def test_kapak_mim_dosyasi_yoksa_hata(tmp_path, ornek_video, kanal_yolu, monkeypatch):
    import tools.yayin as yayin
    s = _kapak_mimli_seans(tmp_path, ornek_video, kanal_yolu, monkeypatch, {"dosya": "yok.png"}, None)
    with pytest.raises(ValueError, match="kapak_mim"):
        yayin.kapak_uret(s, model=object())

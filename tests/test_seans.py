import pytest

from tools.ortak import json_oku
from tools.seans import seans_olustur
from tools import yollar as Y


def test_tasir_ve_envanter(tmp_path, ornek_video):
    kaynak = tmp_path / "NVIDIA kayıt"
    ornek_video(sure=2, iz=2, ad="CarX a.mp4", klasor=kaynak)
    ornek_video(sure=2, iz=1, ad="CarX b.mp4", klasor=kaynak)
    s = seans_olustur("e36 gecesi", kaynak, kok=tmp_path / "kok", tarih="2026-12-06")
    assert s.name == "2026-12-06_e36 gecesi"
    assert list(kaynak.glob("*.mp4")) == []
    for alt in (Y.KAYIT, Y.ARAC, Y.SECIM):
        assert (s / alt).is_dir()
    env = sorted(json_oku(Y.arac(s) / "envanter.json"), key=lambda d: d["yol"])
    assert len(env) == 2
    assert [d["ses_iz"] for d in env] == [2, 1]
    assert env[0]["yol"].endswith(f"{Y.KAYIT}/CarX a.mp4")


def test_ayni_ad_tekrar(tmp_path, ornek_video):
    kok = tmp_path / "kok"
    k1, k2 = tmp_path / "k1", tmp_path / "k2"
    ornek_video(sure=1, ad="a.mp4", klasor=k1)
    ornek_video(sure=1, ad="b.mp4", klasor=k2)
    s1 = seans_olustur("deneme", k1, kok=kok, tarih="2026-12-06")
    s2 = seans_olustur("deneme", k2, kok=kok, tarih="2026-12-06")
    assert s2.name == "2026-12-06_deneme_2"
    assert (s1 / Y.KAYIT / "a.mp4").exists()
    assert not (s1 / Y.KAYIT / "b.mp4").exists()


def test_bos_kaynak_hata(tmp_path):
    (tmp_path / "bos").mkdir()
    with pytest.raises(ValueError, match="Kaynakta kayıt"):
        seans_olustur("x", tmp_path / "bos", kok=tmp_path / "kok")


def test_ekran_goruntuleri_tasinir(tmp_path, ornek_video):
    kaynak = tmp_path / "nvidia"
    ornek_video(sure=2, ad="a.mp4", klasor=kaynak)
    (kaynak / "CarX Screenshot 2026.12.07 - 22.10.00.png").write_bytes(b"png")
    (kaynak / "foto.jpg").write_bytes(b"jpg")
    s = seans_olustur("e", kaynak, kok=tmp_path / "kok", tarih="2026-12-07")
    assert sorted(p.name for p in Y.ekran(s).iterdir()) == ["CarX Screenshot 2026.12.07 - 22.10.00.png", "foto.jpg"]
    assert not list(kaynak.glob("*.png")) and not list(kaynak.glob("*.jpg"))


def test_steam_goruntuleri_kayit_araliginda_kopyalanir(tmp_path, ornek_video):
    kaynak, steam = tmp_path / "nvidia", tmp_path / "steam"
    steam.mkdir()
    ornek_video(sure=6, ad="CarX Drift Racing Online 2026.12.07 - 22.09.17.01.mp4", klasor=kaynak)
    for ad in ("20261207220930_1.jpg",   # kayıt içinde
               "20261207220830_1.jpg",   # başlamadan 47 sn önce: pay içinde
               "20261207221200_1.jpg",   # bittikten çok sonra
               "20250101000000_1.jpg", "notlar.txt"):
        (steam / ad).write_bytes(b"x")
    s = seans_olustur("e", kaynak, kok=tmp_path / "kok", tarih="2026-12-07", steam=steam)
    assert sorted(p.name for p in Y.ekran(s).iterdir()) == ["20261207220830_1.jpg", "20261207220930_1.jpg"]
    assert (steam / "20261207220930_1.jpg").exists()  # kopya, Steam'de kalır


def test_seans_varsayilan_kok_kanal_seanslari(tmp_path, ornek_video, kanal_klasoru):
    kaynak = tmp_path / "kaynak"
    ornek_video(sure=1, ad="a.mp4", klasor=kaynak)
    s = seans_olustur("x", kaynak, tarih="2026-12-08")
    assert s == kanal_klasoru / "seanslar" / "2026-12-08_x"


def test_obs_zaman_deseni():
    import datetime as dt

    from tools.seans import kayit_araligi
    a = kayit_araligi("C:/x/2026-12-08 21-30-05.mkv", 10.0, "%Y-%m-%d %H-%M-%S")
    assert a == (dt.datetime(2026, 12, 8, 21, 30, 5), dt.datetime(2026, 12, 8, 21, 30, 15))
    assert kayit_araligi("CarX 2026.12.07 - 22.09.17.01.mp4", 1.0, "%Y.%m.%d - %H.%M.%S")[0].hour == 22


def test_desene_uymayan_kayit_atlanir(tmp_path, ornek_video):
    from tools.seans import kayit_araligi
    assert kayit_araligi("benim kaydım.mkv", 5.0, "%Y-%m-%d %H-%M-%S") is None
    kaynak, steam = tmp_path / "obs", tmp_path / "steam"
    steam.mkdir()
    (steam / "20261207220930_1.jpg").write_bytes(b"x")
    ornek_video(sure=1, ad="benim kaydım.mkv", klasor=kaynak)
    s = seans_olustur("e", kaynak, kok=tmp_path / "kok", steam=steam)
    assert (s / Y.KAYIT / "benim kaydım.mkv").exists() and list(Y.ekran(s).iterdir()) == []


def test_seans_json_oyun(tmp_path, ornek_video):
    kaynak = tmp_path / "k"
    ornek_video(sure=1, ad="a.mp4", klasor=kaynak)
    s = seans_olustur("e", kaynak, kok=tmp_path / "kok", oyun="carx")
    assert json_oku(Y.arac(s) / "seans.json") == {"oyun": "carx"}


def test_steam_klasoru():
    from tools.kanal import Oyun
    from tools.seans import steam_klasoru
    yol = steam_klasoru(Oyun(ad="G", steam={"kullanici": "1", "oyun": 2}))
    assert yol.parts[-5:] == ("1", "760", "remote", "2", "screenshots")
    assert steam_klasoru(Oyun(ad="G")) is None


def test_incele_cli(tmp_path, ornek_video, capsys):
    from tools.seans import main
    v = ornek_video(sure=2, iz=1, ad="deneme.mkv")
    main(["--incele", str(v)])
    cikti = capsys.readouterr().out
    assert "ses izi: 1" in cikti and "2560x1440" in cikti and "süre: 2.0 sn" in cikti
    assert "mikrofon_izi: null" in cikti


def test_eski_duzen_tasinir(tmp_path):
    from tools.ortak import json_yaz
    s = tmp_path / "s"
    for d in ("kayitlar", "analiz", "onizleme", "ekran", "resolve", "cikti/taslak"):
        (s / d).mkdir(parents=True)
    for f in ("kayitlar/a.mp4", "analiz/a.ozellik.json", "onizleme/adaylar.md", "ekran/1.jpg", "resolve/OKU.md",
              "cikti/taslak/short_x.mp4", "cikti/short_x.mp4", "cikti/kapak_short_x.jpg", "cikti/Gece.mp4",
              "cikti/kapak.jpg", "envanter.json", "kurgu_eski.json", "yayin_taslak.md", "yayin.md"):
        (s / f).write_bytes(b"x")
    json_yaz(s / "kurgu.json", {"baslik": "Gece"})
    Y.tasi(s)
    for f in ("1 - Kayıtlar/a.mp4", "1 - Kayıtlar/Ekran görüntüleri/1.jpg", ".arac/a.ozellik.json",
              ".arac/envanter.json", ".arac/yedek/kurgu_eski.json", ".arac/yedek/yayin_taslak.md",
              "2 - Seçim/adaylar.md", "2 - Seçim/taslak/short_x.mp4", "3 - Yükle/Shorts/x/x.mp4",
              "3 - Yükle/Shorts/x/kapak.jpg", "3 - Yükle/Uzun video/Gece.mp4", "3 - Yükle/Uzun video/kapak.jpg",
              "3 - Yükle/yayın metinleri.md", "4 - Resolve/OKU.md", "kurgu.json"):
        assert (s / f).is_file(), f
    assert sorted(p.name for p in s.iterdir()) == [".arac", "1 - Kayıtlar", "2 - Seçim", "3 - Yükle", "4 - Resolve",
                                                   "kurgu.json"]

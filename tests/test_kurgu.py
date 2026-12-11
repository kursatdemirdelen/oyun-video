import json
import re
from pathlib import Path
import subprocess

import numpy as np
import pytest

from tools.kurgu import plan_dogrula, uret
from tools.ortak import FF, Kelime, incele, json_yaz
from tools import yollar as Y


def _seans(tmp_path, ad="seans"):
    s = tmp_path / ad
    for alt in (Y.KAYIT, Y.ARAC, Y.SECIM):
        (s / alt).mkdir(parents=True)
    return s


def _p(video, bas=0.0, sure=2.0, **ek):
    return {"video": video, "bas": bas, "sure": sure, "yavas": False, "altyazi": True, "mim": None, **ek}


def _kurgu(seans, derleme=(), shorts=(), baslik="Test Bölüm #1"):
    json_yaz(seans / "kurgu.json", {"baslik": baslik, "derleme": list(derleme), "shorts": list(shorts)})


def _ses(yol, sr=16000):
    raw = subprocess.run([FF, "-v", "error", "-i", str(yol), "-map", "0:a:0", "-ac", "1", "-ar", str(sr),
                          "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32)


def _kare_sayisi(yol):
    e = subprocess.run([FF, "-hide_banner", "-i", str(yol), "-map", "0:v", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    return int(re.findall(r"frame=\s*(\d+)", e)[-1])


def test_yavas_siniri(tmp_path, ornek_video):
    s = _seans(tmp_path)
    ornek_video(sure=2, ad="a.mp4", klasor=s / Y.KAYIT)
    plan = {"baslik": "x", "derleme": [_p("a.mp4", yavas=True)] * 3, "shorts": []}
    with pytest.raises(ValueError, match="Ağır çekim sınırı"):
        plan_dogrula(plan, s)


def test_eksik_dosya(tmp_path):
    s = _seans(tmp_path)
    with pytest.raises(FileNotFoundError):
        plan_dogrula({"baslik": "x", "derleme": [_p("yok.mp4")], "shorts": []}, s)


@pytest.mark.gpu
def test_genis_cikti(tmp_path, ornek_video):
    s = _seans(tmp_path)
    ornek_video(sure=5, ad="a.mp4", klasor=s / Y.KAYIT)
    _kurgu(s, derleme=[_p("a.mp4", 0, 2), _p("a.mp4", 3, 2)])
    cikti = uret(s, sadece="derleme")
    b = incele(cikti[0])
    assert (b.genislik, b.yukseklik) == (3840, 2160)  # teslim 4K (GENIS_TESLIM)
    assert abs(b.fps - 60) < 0.01 and abs(b.sure - 4) < 0.1
    assert cikti[0].name == "Test Bölüm #1.mp4"


@pytest.mark.gpu
def test_dikey_cikti(tmp_path, ornek_video):
    s = _seans(tmp_path)
    ornek_video(sure=4, ad="a.mp4", klasor=s / Y.KAYIT)
    _kurgu(s, shorts=[{"ad": "deneme", "parcalar": [_p("a.mp4", 0.5, 2)]}])
    cikti = uret(s, sadece="shorts")
    assert cikti[0] == Y.short(s, "deneme") / "deneme.mp4"
    b = incele(cikti[0])
    assert (b.genislik, b.yukseklik) == (1440, 2560) and abs(b.sure - 2) < 0.1


@pytest.mark.gpu
def test_hafif_surum_boyut(tmp_path, ornek_video):
    s = _seans(tmp_path)
    ornek_video(sure=7, ad="a.mp4", klasor=s / Y.KAYIT)
    _kurgu(s, derleme=[_p("a.mp4", 0, 6)])
    hafif = [p for p in uret(s, sadece="derleme") if p.name.endswith("_1080p.mp4")][0]
    b = incele(hafif)
    assert (b.genislik, b.yukseklik) == (1920, 1080)
    assert hafif.stat().st_size <= 7.5 * 1024 * 1024


@pytest.mark.gpu
def test_bosluk_turkce_yol(tmp_path, ornek_video):
    s = _seans(tmp_path, "şehir gecesi")
    v = ornek_video(sure=4, ad="CarX Drift 02.15.mp4", klasor=s / Y.KAYIT)
    json_yaz(s / Y.ARAC / f"{v.stem}.iz0.kelimeler.json",
             [Kelime("dikkat", 0.5, 0.9, 0), Kelime("şuraya", 1.0, 1.4, 0)])
    _kurgu(s, derleme=[_p(v.name, 0, 3)], shorts=[{"ad": "ş", "parcalar": [_p(v.name, 0, 3)]}],
           baslik="Şehir 'gecesi'")
    cikti = uret(s)
    assert len(cikti) == 3 and all(p.exists() for p in cikti)


@pytest.mark.gpu
def test_karisik_fps(tmp_path, ornek_video):
    s = _seans(tmp_path)
    ornek_video(sure=3, fps=60, ad="a.mp4", klasor=s / Y.KAYIT)
    ornek_video(sure=3, fps=59.94, ad="b.mp4", klasor=s / Y.KAYIT)
    _kurgu(s, derleme=[_p("a.mp4", 0, 2.5), _p("b.mp4", 0, 2.5)])
    out = uret(s, sadece="derleme")[0]
    assert abs(incele(out).fps - 60) < 0.01
    video_sn = _kare_sayisi(out) / 60
    ses_sn = len(_ses(out)) / 16000
    assert abs(video_sn - ses_sn) < 0.1


@pytest.mark.gpu
def test_mikrofonsuz_kurgu(tmp_path, ornek_video):
    s = _seans(tmp_path)
    ornek_video(sure=3, iz=1, ad="a.mp4", klasor=s / Y.KAYIT)
    json_yaz(s / Y.ARAC / "a.iz0.kelimeler.json", [Kelime("selam", 0.5, 0.9, 0)])
    _kurgu(s, derleme=[_p("a.mp4", 0, 2)], shorts=[{"ad": "m", "parcalar": [_p("a.mp4", 0, 2)]}])
    assert len(uret(s)) == 3


@pytest.mark.gpu
def test_bip_uygulanir(tmp_path, ornek_video):
    s = _seans(tmp_path)
    ornek_video(sure=5, iz=1, ad="a.mp4", klasor=s / Y.KAYIT)
    json_yaz(s / Y.ARAC / "a.iz0.kelimeler.json", [Kelime("siktir", 2.0, 2.5, 0)])
    _kurgu(s, derleme=[_p("a.mp4", 0, 4, altyazi=False)])
    out = uret(s, sadece="derleme")[0]
    x = _ses(out)
    parca = x[int(2.1 * 16000):int(2.4 * 16000)]
    tepe = np.fft.rfftfreq(len(parca), 1 / 16000)[np.argmax(np.abs(np.fft.rfft(parca)))]
    assert abs(tepe - 1000) < 20
    sansursuz = uret(s, sansursuz=True, sadece="derleme")[0]
    assert sansursuz.name == "Test Bölüm #1_sansursuz.mp4"
    y = _ses(sansursuz)[int(2.1 * 16000):int(2.4 * 16000)]
    tepe2 = np.fft.rfftfreq(len(y), 1 / 16000)[np.argmax(np.abs(np.fft.rfft(y)))]
    assert abs(tepe2 - 1000) > 100


@pytest.mark.gpu
def test_yavas_suresi_iki_kat(tmp_path, ornek_video):
    s = _seans(tmp_path)
    ornek_video(sure=3, ad="a.mp4", klasor=s / Y.KAYIT)
    _kurgu(s, derleme=[_p("a.mp4", 0, 1, yavas=True)])
    assert abs(incele(uret(s, sadece="derleme")[0]).sure - 2) < 0.1


@pytest.mark.gpu
def test_mim_gorsel_eklenir(kanal_yolu, tmp_path, ornek_video, monkeypatch):
    import tools.kurgu as kurgu
    mimler = tmp_path / "mimler"
    mimler.mkdir()
    subprocess.run([FF, "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=800x600", "-frames:v", "1",
                    str(mimler / "şaşkın.png")], check=True)
    kanal_yolu(mimler=mimler)
    s = _seans(tmp_path)
    ornek_video(sure=3, ad="a.mp4", klasor=s / Y.KAYIT)
    _kurgu(s, derleme=[_p("a.mp4", 0, 2, mim="şaşkın.png")])
    assert abs(incele(uret(s, sadece="derleme")[0]).sure - 3.5) < 0.1


def _mim_video(klasor, ad="tepki.mp4", sure=6):
    subprocess.run([FF, "-v", "error", "-f", "lavfi", "-i", f"color=c=green:s=640x360:r=30:d={sure}",
                    "-f", "lavfi", "-i", f"sine=f=330:sample_rate=48000:d={sure}", "-c:v", "libx264",
                    "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(klasor / ad)], check=True)
    return klasor / ad


def test_mim_kesit_suresi(tmp_path):
    from tools.kurgu import _mim_suresi
    assert _mim_suresi(tmp_path / "yok.mp4", [1.0, 3.5]) == 2.5


@pytest.mark.parametrize("kesit, hata", [([3, 1], "bas < son"), ([0, 9], "mim süresini"), ([1], "\\[bas, son\\]")])
def test_mim_kesit_dogrulama(kanal_yolu, tmp_path, ornek_video, kesit, hata):
    mimler = tmp_path / "mimler"
    mimler.mkdir()
    _mim_video(mimler)
    kanal_yolu(mimler=mimler)
    s = _seans(tmp_path)
    ornek_video(sure=3, ad="a.mp4", klasor=s / Y.KAYIT)
    plan = {"baslik": "x", "derleme": [_p("a.mp4", mim="tepki.mp4", mim_kesit=kesit)], "shorts": []}
    with pytest.raises(ValueError, match=hata):
        plan_dogrula(plan, s)


def test_mim_kesit_gorselde_olmaz(kanal_yolu, tmp_path, ornek_video):
    mimler = tmp_path / "mimler"
    mimler.mkdir()
    subprocess.run([FF, "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=80x60", "-frames:v", "1",
                    str(mimler / "a.png")], check=True)
    kanal_yolu(mimler=mimler)
    s = _seans(tmp_path)
    ornek_video(sure=3, ad="a.mp4", klasor=s / Y.KAYIT)
    plan = {"baslik": "x", "derleme": [_p("a.mp4", mim="a.png", mim_kesit=[0, 1])], "shorts": []}
    with pytest.raises(ValueError, match="yalnız video"):
        plan_dogrula(plan, s)


@pytest.mark.gpu
def test_mim_video_kesiti_eklenir(kanal_yolu, tmp_path, ornek_video):
    mimler = tmp_path / "mimler"
    mimler.mkdir()
    _mim_video(mimler)
    kanal_yolu(mimler=mimler)
    s = _seans(tmp_path)
    ornek_video(sure=3, ad="a.mp4", klasor=s / Y.KAYIT)
    _kurgu(s, derleme=[_p("a.mp4", 0, 2, mim="tepki.mp4", mim_kesit=[2.0, 3.5])])
    assert abs(incele(uret(s, sadece="derleme")[0]).sure - 3.5) < 0.1


def _kare_rengi(yol, t):
    raw = subprocess.run([FF, "-v", "error", "-ss", str(t), "-i", str(yol), "-frames:v", "1", "-vf", "scale=1:1",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return tuple(raw[:3])


@pytest.mark.gpu
def test_takip_kesimi_kayar(tmp_path, monkeypatch):
    import tools.kurgu as kurgu
    s = _seans(tmp_path)
    v = s / Y.KAYIT / "iki renk.mp4"
    subprocess.run([FF, "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=1280x1440:r=60:d=2",
                    "-f", "lavfi", "-i", "color=c=blue:s=1280x1440:r=60:d=2",
                    "-f", "lavfi", "-i", "sine=f=440:sample_rate=48000:d=2",
                    "-filter_complex", "[0][1]hstack[v]", "-map", "[v]", "-map", "2:a",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(v)],
                   check=True)
    monkeypatch.setattr(kurgu, "model_yukle", lambda: None)
    from tools.tespit import KESIM_ORAN
    monkeypatch.setattr(kurgu, "takip_et", lambda *a: {"merkez": list(np.linspace(0, 1, 120)), "dolgu": [],
                                                       "genislik": [KESIM_ORAN] * 120})
    _kurgu(s, shorts=[{"ad": "kay", "duzen": "takip", "parcalar": [_p(v.name, 0, 2, altyazi=False)]}])
    out = uret(s, sadece="shorts")[0]
    bas, son = _kare_rengi(out, 0.05), _kare_rengi(out, 1.9)
    assert bas[0] > 150 and bas[2] < 80
    assert son[2] > 150 and son[0] < 80


@pytest.mark.gpu
def test_altyazi_iz_secimi(tmp_path, ornek_video, monkeypatch):
    import tools.kurgu as kurgu
    s = _seans(tmp_path)
    ornek_video(sure=4, iz=2, ad="a.mp4", klasor=s / Y.KAYIT)
    json_yaz(s / Y.ARAC / "a.iz0.kelimeler.json", [Kelime("dost", 0.5, 0.9, 0)])
    json_yaz(s / Y.ARAC / "a.iz1.kelimeler.json", [Kelime("ben", 0.6, 1.0, 1)])
    gorulen, orijinal = [], kurgu.ass_yaz

    def kaydet(kel, *a, **k):
        gorulen.append([x.metin for x in kel])
        return orijinal(kel, *a, **k)
    monkeypatch.setattr(kurgu, "ass_yaz", kaydet)
    _kurgu(s, derleme=[_p("a.mp4", 0, 2, altyazi=0), _p("a.mp4", 0, 2, altyazi=1),
                       _p("a.mp4", 0, 2, altyazi=True), _p("a.mp4", 0, 2, altyazi=False)])
    uret(s, sadece="derleme")
    assert gorulen == [["dost"], ["ben"], ["dost", "ben"]]


@pytest.mark.gpu
def test_goreli_seans_yolu(tmp_path, ornek_video, monkeypatch):
    s = _seans(tmp_path)
    ornek_video(sure=3, ad="a.mp4", klasor=s / Y.KAYIT)
    _kurgu(s, derleme=[_p("a.mp4", 0, 2, altyazi=False)])
    monkeypatch.chdir(tmp_path)
    cikti = uret(Path("seans"), sadece="derleme")
    assert all(p.exists() for p in cikti)


_TESLIM_OLCEK = {(3840, 2160): 1.5, (1440, 2560): 4 / 3}  # teslim boyutu → kurgu (iç) ölçüsüne oran


def _piksel(yol, t, x, y):
    """Kurgu ölçüsünde (2560x1440 / 1080x1920) verilen noktanın rengi; teslim boyutundaki çıktıda ölçeklenir."""
    b = incele(yol)
    k = _TESLIM_OLCEK.get((b.genislik, b.yukseklik), 1)
    x, y = round(x * k), round(y * k)
    raw = subprocess.run([FF, "-v", "error", "-ss", str(t), "-i", str(yol), "-frames:v", "1",
                          "-vf", f"crop=4:4:{x}:{y}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return tuple(raw[:3])


@pytest.mark.gpu
def test_dikey_uzaklasma_bulanik_dolgu(tmp_path, monkeypatch):
    import tools.kurgu as kurgu
    s = _seans(tmp_path)
    v = s / Y.KAYIT / "kirmizi.mp4"
    subprocess.run([FF, "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=2560x1440:r=60:d=2",
                    "-f", "lavfi", "-i", "sine=f=440:sample_rate=48000:d=2", "-map", "0:v", "-map", "1:a",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(v)],
                   check=True)
    monkeypatch.setattr(kurgu, "model_yukle", lambda: None)
    monkeypatch.setattr(kurgu, "takip_et", lambda *a: {"merkez": [0.5] * 120, "dolgu": [], "genislik": [1.0] * 120})
    _kurgu(s, shorts=[{"ad": "uz", "duzen": "takip", "parcalar": [_p(v.name, 0, 2, altyazi=False)]}])
    out = uret(s, sadece="shorts")[0]
    ust, orta = _piksel(out, 1.0, 100, 100), _piksel(out, 1.0, 540, 960)
    assert orta[0] > 230 and 90 < ust[0] < 200   # ön plan parlak kırmızı, üst/alt karartılmış dolgu


@pytest.mark.gpu
def test_derleme_giris_cikis_kararmasi(tmp_path, ornek_video):
    s = _seans(tmp_path)
    ornek_video(sure=6, ad="a.mp4", klasor=s / Y.KAYIT)
    _kurgu(s, derleme=[_p("a.mp4", 0, 3, altyazi=False), _p("a.mp4", 1, 3, altyazi=False)],
           shorts=[])
    out = uret(s, sadece="derleme")[0]
    parlak = lambda t: sum(_kare_rengi(out, t))
    orta, bas, son = parlak(3.0), parlak(0.02), parlak(5.95)
    assert bas < 0.35 * orta and son < 0.35 * orta
    assert parlak(2.9) > 0.8 * orta  # parçalar arası kararma yok


def test_muzik_dosyasi_yok(kanal_yolu, tmp_path, monkeypatch):
    import tools.kurgu as kurgu
    kanal_yolu(muzik=tmp_path / "muzik")
    s = _seans(tmp_path)
    (s / Y.KAYIT / "a.mp4").write_bytes(b"x")
    plan = {"baslik": "x", "derleme": [_p("a.mp4")], "shorts": [], "muzik": {"dosya": "yok.mp3"}}
    with pytest.raises(FileNotFoundError, match="Müzik"):
        plan_dogrula(plan, s)


@pytest.mark.gpu
def test_muzik_karisir_ve_konusmada_kisilir(kanal_yolu, tmp_path, ornek_video, monkeypatch):
    import tools.kurgu as kurgu
    muz = tmp_path / "muzik"
    muz.mkdir()
    subprocess.run([FF, "-v", "error", "-f", "lavfi", "-i", "sine=f=1000:sample_rate=48000:d=6",
                    "-c:a", "pcm_s16le", str(muz / "şarkı ö.wav")], check=True)  # 6 sn: döngüye girmeli
    kanal_yolu(muzik=muz)
    s = _seans(tmp_path)
    ornek_video(sure=6, ad="a.mp4", klasor=s / Y.KAYIT)
    json_yaz(s / Y.ARAC / "a.iz0.kelimeler.json", [Kelime("selam", 1.5, 2.5, 0)])
    json_yaz(s / "kurgu.json", {"baslik": "Müzikli", "shorts": [],
                                "derleme": [_p("a.mp4", 0, 5, altyazi=False), _p("a.mp4", 0, 5, altyazi=False)],
                                "muzik": {"dosya": "şarkı ö.wav", "alti_db": 0,
                                          "kunye": "Müzik: Şarkı — Üretici"}})
    out = uret(s, sadece="derleme")[0]
    x = _ses(out)

    def genlik(t0, t1):
        parca = x[int(t0 * 16000):int(t1 * 16000)]
        return abs(np.fft.rfft(parca)[int(round(1000 * (t1 - t0)))])
    disarida, icinde = genlik(4.0, 4.4), genlik(1.8, 2.2)
    assert disarida > 1e5                  # müzik karışmış
    assert icinde < 0.6 * disarida         # konuşmada kısılmış
    assert abs(incele(out).sure - 10) < 0.1


def test_beat_hizalama_kesimler_vurusa_oturur():
    from tools import kurgu
    parcalar = [{"video": "a.mp4", "bas": 10.0, "sure": 5.0}, {"video": "a.mp4", "bas": 40.0, "sure": 7.3},
                {"video": "a.mp4", "bas": 90.0, "sure": 0.1}]
    yeni = kurgu.beat_hizala(parcalar, 120.0)  # vuruş = 0.5 sn
    son, kesimler = 0.0, []
    for p in yeni:
        son += p["sure"]
        kesimler.append(son)
    assert all(abs(k / 0.5 - round(k / 0.5)) < 0.5 / 30 for k in kesimler)  # yarım kareden az sapma
    assert all(p["sure"] >= 0.5 - 1e-9 for p in yeni)  # en az bir vuruş
    assert abs(yeni[0]["sure"] - 5.0) < 0.5 and abs(yeni[1]["sure"] - 7.3) < 1.0
    assert [p["bas"] for p in yeni] == [10.0, 40.0, 90.0] and parcalar[0]["sure"] == 5.0  # girdi değişmez


def test_muzik_null_plan_calisir(tmp_path, ornek_video):
    s = _seans(tmp_path)
    ornek_video(sure=3, ad="a.mp4", klasor=s / Y.KAYIT)
    json_yaz(s / "kurgu.json", {"baslik": "Test Bölüm #1", "derleme": [_p("a.mp4", 0, 1)], "shorts": [],
                                "muzik": None})
    assert uret(s, sadece="derleme")


def test_altyazi_duzeltmesi_uygulanir(tmp_path):
    import tools.kurgu as kurgu
    s = _seans(tmp_path)
    (s / Y.ARAC).mkdir(exist_ok=True)
    kel = [Kelime("eski", 10.0, 10.5, 1), Kelime("binlerle", 10.5, 11.0, 1), Kelime("akacağız", 11.0, 12.0, 1),
           Kelime("tamam", 20.0, 20.4, 1), Kelime("eski", 30.0, 30.5, 0)]
    json_yaz(s / Y.ARAC / "v.iz1.kelimeler.json", kel[:4])
    json_yaz(s / Y.ARAC / "v.iz0.kelimeler.json", [kel[4]])
    json_yaz(Y.arac(s) / "duzeltme.json", [{"iz": 1, "bas": 9.9, "son": 12.1, "metin": "Şimdi S2000'lerle akacağız"}])
    yeni = kurgu._kelimeler(s, "v", 1)
    assert [k.metin for k in yeni] == ["Şimdi", "S2000'lerle", "akacağız", "tamam"]
    assert yeni[0].bas == pytest.approx(10.0) and yeni[2].son == pytest.approx(12.0) and all(k.iz == 1 for k in yeni)
    assert all(a.son <= b.bas + 1e-6 for a, b in zip(yeni, yeni[1:]))
    assert [k.metin for k in kurgu._kelimeler(s, "v", 0)] == ["eski"]  # öteki iz etkilenmez


def test_ek_onceki_kelimeye_baglanir(tmp_path):
    import tools.kurgu as kurgu
    s = _seans(tmp_path)
    json_yaz(s / Y.ARAC / "v.iz1.kelimeler.json",
             [Kelime("'baştaki", 0.5, 0.8, 1), Kelime("GLi", 1.0, 1.3, 1), Kelime("'lerle", 1.3, 1.7, 1),
              Kelime("E46", 2.0, 2.2, 1), Kelime("’yı", 2.2, 2.5, 1)])
    yeni = kurgu._kelimeler(s, "v", 1)
    assert [k.metin for k in yeni] == ["'baştaki", "GLi'lerle", "E46’yı"]
    assert (yeni[1].bas, yeni[1].son) == (1.0, 1.7)


def test_dikey_kunye_sayac_kartinin_ustunde(tmp_path):
    from PIL import Image

    import tools.kurgu as kurgu
    s = _seans(tmp_path)
    plan = {"muzik": {"dosya": "m.wav", "kunye": "Müzik: Tangled"}, "tetikler": []}
    k = kurgu._katmanlar(plan, [_p("a.mp4", 0, 10)], s, (1080, 1920), tmp_path / "kat", True)
    _, y0, _, y1 = Image.open(k[0]["dosya"]).getchannel("A").getbbox()
    assert k[0]["iz"] == 4 and y1 < round(1920 * 0.12)  # sayaç kartı %12'den başlar


def test_sifir_sureli_kelimeler_atilir(tmp_path):
    """Whisper'ın uydurduğu tekrarlar sıfır süreli kelimeler olarak gelir ("Kardeşim benim… Kardeşim benim…")."""
    import tools.kurgu as kurgu
    s = _seans(tmp_path)
    json_yaz(s / Y.ARAC / "v.iz1.kelimeler.json",
             [Kelime("Sana", 1.0, 1.4, 1), Kelime("bir", 1.4, 1.4, 1), Kelime("çarpayım", 1.4, 1.4, 1),
              Kelime("Seni", 1.4, 1.6, 1), Kelime("M", 2.0, 2.0, 1)])
    assert [k.metin for k in kurgu._kelimeler(s, "v", 1)] == ["Sana", "Seni"]


def test_short_kendi_muzigini_kullanir(kanal_yolu, tmp_path, monkeypatch):
    """Short'taki "muzik" planınkini ezer (null → müziksiz); yoksa planınki kullanılır. Künye de aynı müzikten."""
    import tools.kurgu as kurgu
    monkeypatch.setattr(kurgu, "model_yukle", lambda: None)
    monkeypatch.setattr(kurgu, "fragman_sec", lambda *a: None)
    kunyeler, muzikler = [], []
    monkeypatch.setattr(kurgu, "_katmanlar", lambda plan, *a: kunyeler.append(plan.get("muzik")) or [])
    monkeypatch.setattr(kurgu, "_bolum_uret", lambda *a, muzik=None, **k: muzikler.append(muzik) or a[2])
    s = _seans(tmp_path)
    ana, ozel = {"dosya": "ana.mp3"}, {"dosya": "ozel.mp3", "kunye": "Müzik: Özel"}
    json_yaz(s / "kurgu.json", {"baslik": "M", "derleme": [], "muzik": ana, "shorts": [
        {"ad": "a", "parcalar": [_p("a.mp4")], "muzik": ozel},
        {"ad": "b", "parcalar": [_p("a.mp4")]},
        {"ad": "c", "parcalar": [_p("a.mp4")], "muzik": None}]})
    monkeypatch.setattr(kurgu, "plan_dogrula", lambda *a: None)
    uret(s, sadece="shorts")
    assert muzikler == [ozel, ana, None]
    assert kunyeler == [{"dosya": "ozel.mp3"}, ana, None]  # Short videosuna künye yazılmaz (açıklamada)


def test_uzun_baslik_satirlara_bolunur():
    """Dikey başlık sabit puntoda; sığmayan başlık kelime sınırından satırlara bölünür, kısa başlık tek satır."""
    from PIL import ImageFont

    from tools.kurgu import baslik_sar
    from tools.ortak import FONT
    uzun = "Bir insan bu kadar kem gözlü olamaz"
    m = baslik_sar(uzun, 92, 972)
    f = ImageFont.truetype(FONT, 92)
    assert "\n" in m and all(f.getlength(s) <= 972 for s in m.split("\n"))
    assert m.replace("\n", " ") == uzun
    assert baslik_sar("Dağda tandem", 92, 972) == "Dağda tandem"


def test_short_muzik_dosyasi_yok(kanal_yolu, tmp_path):
    kanal_yolu(muzik=tmp_path / "muzik")
    s = _seans(tmp_path)
    (s / Y.KAYIT / "a.mp4").write_bytes(b"x")
    plan = {"baslik": "x", "derleme": [], "shorts": [{"ad": "a", "parcalar": [_p("a.mp4")],
                                                      "muzik": {"dosya": "yok.mp3"}}]}
    with pytest.raises(FileNotFoundError, match="Müzik"):
        plan_dogrula(plan, s)


@pytest.mark.gpu
def test_shorts_muzikli(kanal_yolu, tmp_path, ornek_video, monkeypatch):
    import tools.kurgu as kurgu
    from tools.tespit import KESIM_ORAN
    muz = tmp_path / "muzik"
    muz.mkdir()
    subprocess.run([FF, "-v", "error", "-f", "lavfi", "-i", "sine=f=1000:sample_rate=48000:d=6",
                    "-c:a", "pcm_s16le", str(muz / "m.wav")], check=True)
    kanal_yolu(muzik=muz)
    monkeypatch.setattr(kurgu, "model_yukle", lambda: None)
    monkeypatch.setattr(kurgu, "takip_et", lambda *a: {"merkez": [0.5] * 600, "dolgu": [], "genislik": [KESIM_ORAN] * 600})
    s = _seans(tmp_path)
    ornek_video(sure=6, ad="a.mp4", klasor=s / Y.KAYIT)
    json_yaz(s / "kurgu.json", {"baslik": "M", "derleme": [], "muzik": {"dosya": "m.wav", "alti_db": 0, "bpm": 120,
                                                                      "kunye": "Müzik: Deneme"},
                                "shorts": [{"ad": "m", "baslik": "Başlık", "parcalar": [
                                    _p("a.mp4", 0, 2.2, altyazi=False), _p("a.mp4", 2, 2.7, altyazi=False)]}]})
    out = uret(s, sadece="shorts")[0]
    x = _ses(out)
    ton = abs(np.fft.rfft(x[int(1.0 * 16000):int(1.4 * 16000)])[400])  # 1000 Hz, 0.4 sn
    assert ton > 1e5                                     # müzik karışmış
    kesim = incele(out).sure
    assert abs(kesim / 0.5 - round(kesim / 0.5)) < 0.05  # süre vuruşa oturmuş (2.2+2.7 → 5.0)


def _wav_suresi(yol):
    import wave
    with wave.open(str(yol), "rb") as w:
        assert (w.getframerate(), w.getnchannels()) == (48000, 2)
        return w.getnframes() / 48000


def _sinus(yol, sure, f=1000):
    subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=f={f}:sample_rate=48000:d={sure}",
                    "-c:a", "pcm_s16le", str(yol)], check=True)
    return yol


def test_ses_parca_tutamacli(tmp_path, ornek_video):
    from tools.kurgu import ses_parca_uret
    s = _seans(tmp_path)
    ornek_video(sure=12, ad="a.mp4", klasor=s / Y.KAYIT)
    r = ses_parca_uret(_p("a.mp4", 5, 3), s, tmp_path / "p.wav", None)
    assert r["ses"] == tmp_path / "p.wav" and r["ses_bas"] == pytest.approx(2.0)
    assert _wav_suresi(r["ses"]) == pytest.approx(7.0, abs=0.01) == r["ses_sure"]


def test_ses_parca_kayit_basinda_ve_sonunda(tmp_path, ornek_video):
    from tools.kurgu import ses_parca_uret
    s = _seans(tmp_path)
    ornek_video(sure=8, ad="a.mp4", klasor=s / Y.KAYIT)
    r = ses_parca_uret(_p("a.mp4", 1, 3), s, tmp_path / "b.wav", None)
    assert r["ses_bas"] == pytest.approx(1.0) and _wav_suresi(r["ses"]) == pytest.approx(6.0, abs=0.01)
    r = ses_parca_uret(_p("a.mp4", 5, 2.5), s, tmp_path / "c.wav", None)  # kayıt 8 sn: sağ tutamaç kısalır
    assert r["ses_bas"] == pytest.approx(2.0) and _wav_suresi(r["ses"]) == pytest.approx(5.0, abs=0.05)


def test_ses_parca_bip_konumu(tmp_path, ornek_video):
    from tools.kurgu import ses_parca_uret
    from tools.sansur import sozluk_oku
    s = _seans(tmp_path)
    ornek_video(sure=12, iz=1, ad="a.mp4", klasor=s / Y.KAYIT)
    json_yaz(s / Y.ARAC / "a.iz0.kelimeler.json", [Kelime("siktir", 6.0, 6.5, 0)])
    r = ses_parca_uret(_p("a.mp4", 5, 3), s, tmp_path / "p.wav", sozluk_oku())
    x = _ses(r["ses"])
    parca = x[int(3.1 * 16000):int(3.4 * 16000)]  # WAV 3.0 sn'den başlar: kelime 6.0 − 3.0
    tepe = np.fft.rfftfreq(len(parca), 1 / 16000)[np.argmax(np.abs(np.fft.rfft(parca)))]
    assert abs(tepe - 1000) < 20


def _sessizlik_yok(yol, sure):
    x = _ses(yol)
    pencere = 1600  # 0.1 sn
    rms = [np.sqrt(np.mean(x[i:i + pencere] ** 2)) for i in range(0, int(sure * 16000) - pencere, pencere)]
    return min(rms) > 0.1 * max(rms)


def test_muzik_dongu_bpm(tmp_path):
    from tools.kurgu import muzik_dongu
    out = muzik_dongu(_sinus(tmp_path / "m.wav", 4), 20.0, 120.0, tmp_path / "d.wav")
    assert _wav_suresi(out) == pytest.approx(20.0, abs=0.01)
    assert _sessizlik_yok(out, 20.0)


def test_muzik_dongu_sessiz_girisi_atlar(tmp_path):
    from tools.kurgu import muzik_dongu
    m = tmp_path / "m.wav"
    subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i",
                    "aevalsrc='0.5*sin(2*PI*1000*t)*gte(t,2)':s=48000:d=8", "-c:a", "pcm_s16le", str(m)], check=True)
    out = muzik_dongu(m, 30.0, 120.0, tmp_path / "d.wav")
    x = _ses(out)
    pencere = 1600
    rms = [np.sqrt(np.mean(x[i:i + pencere] ** 2)) for i in range(int(3 * 16000), int(29.9 * 16000), pencere)]
    assert min(rms) > 0.1 * max(rms)  # ilk turdan sonra sessiz giriş tekrar gelmez


def test_muzik_dongu_bpmsiz(tmp_path):
    from tools.kurgu import muzik_dongu
    out = muzik_dongu(_sinus(tmp_path / "m.wav", 5), 17.0, None, tmp_path / "d.wav")
    assert _wav_suresi(out) == pytest.approx(17.0, abs=0.01)
    assert _sessizlik_yok(out, 17.0)


def test_muzik_uzunsa_dongu_yok(tmp_path):
    from tools.kurgu import muzik_dongu
    out = muzik_dongu(_sinus(tmp_path / "m.wav", 10), 6.0, 120.0, tmp_path / "d.wav")
    assert _wav_suresi(out) == pytest.approx(6.0, abs=0.01)


def test_muzik_wav_konusmada_kisilir(kanal_yolu, tmp_path, monkeypatch):
    import tools.kurgu as kurgu
    kanal_yolu(muzik=tmp_path)
    _sinus(tmp_path / "m.wav", 4)
    out = kurgu.muzik_wav_uret({"dosya": "m.wav", "bpm": 120, "alti_db": 0}, [(5.0, 6.0)], 10.0,
                               kurgu._ort_ses_db(tmp_path / "m.wav"), tmp_path / "muzik.wav")
    x = _ses(out)

    def genlik(t0, t1):
        return abs(np.fft.rfft(x[int(t0 * 16000):int(t1 * 16000)])[int(round(1000 * (t1 - t0)))])
    assert _wav_suresi(out) == pytest.approx(10.0, abs=0.01)
    assert genlik(5.3, 5.7) < 0.6 * genlik(3.0, 3.4)  # konuşmada kısık
    assert genlik(9.8, 10.0) < 0.5 * genlik(3.0, 3.2)  # sonda fade-out


def _gri_video(yol, sure):
    subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=gray:s=2560x1440:r=60:d={sure}",
                    "-f", "lavfi", "-i", f"sine=f=440:sample_rate=48000:d={sure}", "-map", "0:v", "-map", "1:a",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(yol)],
                   check=True)


def _katmanli_seans(tmp_path, monkeypatch, derleme, kelime_bas, sure=1.0, sure_video=5, **ek):
    from tools.kanal import Kanal
    mimler = tmp_path / "mimler"
    mimler.mkdir()
    from PIL import Image
    Image.new("RGBA", (400, 200), (0, 255, 0, 255)).save(mimler / "yesil.png")
    monkeypatch.setattr(Kanal, "mimler", property(lambda self: mimler))
    s = _seans(tmp_path)
    _gri_video(s / Y.KAYIT / "a.mp4", sure_video)
    json_yaz(s / Y.ARAC / "a.iz0.kelimeler.json", [Kelime("kartoncu", kelime_bas, kelime_bas + 0.3, 0)])
    json_yaz(s / "kurgu.json", {"baslik": "Katman", "shorts": [], "derleme": derleme, **ek,
                                "tetikler": [{"ad": "k", "tur": "gorsel", "kaliplar": ["kartoncu"], "izler": [0],
                                              "gorsel": "yesil.png", "sure": sure, "iz": 3}]})
    return s


def _yesil(rgb):
    return rgb[1] > 200 and rgb[0] < 80


@pytest.mark.gpu
def test_katman_penceresinde_gorunur(tmp_path, monkeypatch):
    s = _katmanli_seans(tmp_path, monkeypatch, [_p("a.mp4", 0, 3, altyazi=False)], 1.0)
    out = uret(s, sadece="derleme")[0]
    assert _yesil(_piksel(out, 1.5, 2000, 900))
    assert not _yesil(_piksel(out, 0.6, 2000, 900)) and not _yesil(_piksel(out, 2.4, 2000, 900))
    assert not _yesil(_piksel(out, 1.5, 400, 300))  # yalnız sağ alttaki kutu


@pytest.mark.gpu
def test_farkli_izdeki_katmanlar_karismaz(tmp_path, monkeypatch):
    from PIL import Image
    s = _katmanli_seans(tmp_path, monkeypatch, [_p("a.mp4", 0, 4, altyazi=False)], 0.8)
    Image.new("RGBA", (400, 200), (255, 0, 0, 255)).save(tmp_path / "mimler" / "kirmizi.png")
    json_yaz(s / Y.ARAC / "a.iz0.kelimeler.json", [Kelime("kartoncu", 0.8, 1.1, 0), Kelime("e46", 2.2, 2.5, 0)])
    plan = json.loads((s / "kurgu.json").read_text("utf-8"))
    plan["tetikler"].append({"ad": "e", "tur": "gorsel", "kaliplar": ["e46"], "izler": [0], "gorsel": "kirmizi.png",
                             "sure": 1.0, "iz": 2})  # zamanca sonra ama izce altta
    json_yaz(s / "kurgu.json", plan)
    out = uret(s, sadece="derleme")[0]
    assert _yesil(_piksel(out, 1.3, 2000, 900))
    kirmizi = _piksel(out, 2.7, 2000, 900)
    assert kirmizi[0] > 200 and kirmizi[1] < 80


@pytest.mark.gpu
def test_parca_sinirini_asan_katman_kesintisiz(tmp_path, monkeypatch):
    s = _katmanli_seans(tmp_path, monkeypatch, [_p("a.mp4", 0, 2, altyazi=False), _p("a.mp4", 2, 2, altyazi=False)],
                        1.8, sure=0.8)
    out = uret(s, sadece="derleme")[0]
    assert _yesil(_piksel(out, 1.9, 2000, 900)) and _yesil(_piksel(out, 2.3, 2000, 900))


@pytest.mark.gpu
def test_onizleme_720p(tmp_path, monkeypatch):
    s = _katmanli_seans(tmp_path, monkeypatch, [_p("a.mp4", 0, 3, altyazi=False)], 1.0)
    out = uret(s, onizleme=True)
    assert [p.name for p in out] == ["onizleme_720p.mp4"]
    b = incele(out[0])
    assert (b.genislik, b.yukseklik) == (1280, 720) and abs(b.sure - 3) < 0.1
    assert _yesil(_piksel(out[0], 1.5, 1000, 450))


@pytest.mark.gpu
def test_baslik_karti_kapali_ve_kunye_katman(kanal_yolu, tmp_path, monkeypatch):
    import tools.kurgu as kurgu
    muz = tmp_path / "muzik"
    muz.mkdir()
    _sinus(muz / "m.wav", 8)
    kanal_yolu(muzik=muz)
    s = _katmanli_seans(tmp_path, monkeypatch, [_p("a.mp4", 0, 3, altyazi=False)], 1.0, baslik_karti=False,
                        muzik={"dosya": "m.wav", "kunye": "Müzik: Deneme"})
    basliklar, kunyeler = [], []
    eski_parca, eski_yazi = kurgu.parca_uret, kurgu.yazi_png
    monkeypatch.setattr(kurgu, "parca_uret", lambda p, s_, h, d, so, baslik, *a, **k:
                        basliklar.append(baslik) or eski_parca(p, s_, h, d, so, baslik, *a, **k))
    monkeypatch.setattr(kurgu, "yazi_png", lambda metin, *a, **k: kunyeler.append((metin, a[1:3])) or eski_yazi(metin, *a, **k))
    out = uret(s, sadece="derleme")[0]
    assert basliklar == [None]
    assert kunyeler == [("Müzik: Deneme", ((2560, 1440), "sol_alt"))]
    assert out.name == "Katman.mp4"


@pytest.mark.gpu
def test_shorts_katmanlari_dikey(tmp_path, monkeypatch):
    import tools.kurgu as kurgu
    from tools.tespit import KESIM_ORAN
    monkeypatch.setattr(kurgu, "model_yukle", lambda: None)
    monkeypatch.setattr(kurgu, "takip_et", lambda *a: {"merkez": [0.5] * 600, "dolgu": [], "genislik": [KESIM_ORAN] * 600})
    s = _katmanli_seans(tmp_path, monkeypatch, [], 1.0)
    plan = json.loads((s / "kurgu.json").read_text("utf-8"))
    plan["shorts"] = [{"ad": "k", "parcalar": [_p("a.mp4", 0, 3, altyazi=False)]}]
    json_yaz(s / "kurgu.json", plan)
    gorulen, eski = [], kurgu.katmanlar_kur
    monkeypatch.setattr(kurgu, "katmanlar_kur", lambda *a, **k: gorulen.append((a[3], k.get("dikey"))) or eski(*a, **k))
    out = uret(s, sadece="shorts")[0]
    assert gorulen == [((1080, 1920), True)]
    assert _yesil(_piksel(out, 1.5, 540, 400))  # üst orta: takip edilen aracı örtmez


def test_hizala_false_suresi_korunur():
    from tools import kurgu
    yeni = kurgu.beat_hizala([{"video": "a", "bas": 0, "sure": 5.0}, {"video": "a", "bas": 9, "sure": 3.33, "hizala": False},
                              {"video": "a", "bas": 20, "sure": 2.2}], 120.0)
    assert yeni[1]["sure"] == pytest.approx(round(3.33 * 60) / 60)
    son = sum(p["sure"] for p in yeni)
    assert abs(son / 0.5 - round(son / 0.5)) < 1 / 60  # sonraki kesim yine vuruşta


def _video_md5(yol):
    return subprocess.run([FF, "-v", "error", "-i", str(yol), "-map", "0:v", "-c", "copy", "-f", "md5", "-"],
                          capture_output=True, text=True, check=True).stdout.strip()


def test_ses_normalle_hedef_lufs_ve_video_kopya(tmp_path):
    from tools.kurgu import ses_normalle, ses_lufs
    girdi = tmp_path / "sessiz.mp4"
    subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x240:r=30:d=4",
                    "-f", "lavfi", "-i", "sine=f=440:sample_rate=48000:d=4", "-filter:a", "volume=-30dB",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ac", "2",
                    str(girdi)], check=True)
    assert ses_lufs(girdi) < -25
    cikti = ses_normalle(girdi, tmp_path / "normal.mp4")
    assert abs(ses_lufs(cikti) - (-14)) <= 1
    assert _video_md5(cikti) == _video_md5(girdi)


def test_mikrofon_ugultusu_suzulur(tmp_path):
    from tools.kurgu import MIK_SEVIYE, ses_parca_uret
    s = _seans(tmp_path)
    subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=320x240:r=30:d=4",
                    "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-f", "lavfi",
                    "-i", "aevalsrc='0.3*sin(2*PI*40*t)':s=48000:d=4", "-map", "0:v", "-map", "1:a",
                    "-map", "2:a", "-t", "4", "-c:v", "libx264", "-preset", "ultrafast",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", str(s / Y.KAYIT / "u.mp4")], check=True)
    r = ses_parca_uret(_p("u.mp4", 1, 2), s, tmp_path / "u.wav", None, tutamac=0)
    rms = float(np.sqrt(np.mean(_ses(r["ses"]) ** 2))) / 32768
    assert rms < 0.3 / np.sqrt(2) * MIK_SEVIYE * 0.3  # 40 Hz uğultu ≥10 dB bastırılır


@pytest.mark.gpu
def test_short_basina_fragman_eklenir(tmp_path, ornek_video, monkeypatch):
    import tools.kurgu as kurgu
    from tools.tespit import KESIM_ORAN
    monkeypatch.setattr(kurgu, "model_yukle", lambda: None)
    monkeypatch.setattr(kurgu, "takip_et", lambda *a: {"merkez": [0.5] * 900, "dolgu": [], "genislik": [KESIM_ORAN] * 900})
    s = _seans(tmp_path)
    ornek_video(sure=8, ad="a.mp4", klasor=s / Y.KAYIT)
    loud = [-30.0] * 16
    loud[13] = -3.0  # 6.5–7 sn
    json_yaz(s / Y.ARAC / "a.ozellik.json", {"video": "a.mp4", "adim": 0.5, "loud": loud, "hi": [0] * 16,
                                               "motion": [5.0] * 16, "mik_loud": None})
    json_yaz(s / "kurgu.json", {"baslik": "F", "derleme": [], "shorts": [
        {"ad": "f", "fragman": True, "parcalar": [_p("a.mp4", 1, 5.5, altyazi=False)]},
        {"ad": "g", "fragman": False, "parcalar": [_p("a.mp4", 1, 5.5, altyazi=False)]}]})
    f, g = uret(s, sadece="shorts")
    assert incele(f).sure == pytest.approx(5.5 + 1.2, abs=0.05)
    assert incele(g).sure == pytest.approx(5.5, abs=0.05)



def test_short_dongu_ayari(tmp_path, ornek_video, monkeypatch):
    import tools.kurgu as kurgu
    monkeypatch.setattr(kurgu, "model_yukle", lambda: None)
    cagri = []

    def sahte(parcalar, seans):
        cagri.append(parcalar[0]["bas"])
        return [{**parcalar[0], "bas": parcalar[0]["bas"] + 1.5, "sure": parcalar[0]["sure"] - 1.5}, *parcalar[1:]]
    monkeypatch.setattr(kurgu, "dongu_uygula", sahte)
    s = _seans(tmp_path)
    ornek_video(sure=8, ad="a.mp4", klasor=s / Y.KAYIT)
    json_yaz(s / "kurgu.json", {"baslik": "D", "derleme": [], "shorts": [
        {"ad": "acik", "dongu": True, "parcalar": [_p("a.mp4", 1, 5.5, altyazi=False)]},
        {"ad": "kanal", "parcalar": [_p("a.mp4", 1, 5.5, altyazi=False)]}]})  # test kanalında dongu kapalı
    a, k = uret(s, sadece="shorts")
    assert cagri == [1]
    assert incele(a).sure == pytest.approx(4.0, abs=0.05)
    assert incele(k).sure == pytest.approx(5.5, abs=0.05)

@pytest.mark.gpu
def test_derleme_giris_ve_bitis_eklenir(tmp_path, ornek_video):
    s = _seans(tmp_path)
    ornek_video(sure=6, ad="a.mp4", klasor=s / Y.KAYIT)
    json_yaz(s / "kurgu.json", {"baslik": "GB", "baslik_karti": False, "giris": True, "bitis": True, "shorts": [],
                                "derleme": [_p("a.mp4", 0, 3, altyazi=False)]})
    out = uret(s, sadece="derleme")[0]
    assert incele(out).sure == pytest.approx(2 + 3 + 12, abs=0.1)
    x = _ses(out)
    assert np.abs(x[int(3.0 * 16000):int(4.0 * 16000)]).max() > 1000  # kayıt sesi girişten sonra


def test_ust_kirp_profilden(tmp_path, ornek_video, monkeypatch, kanal_degistir):
    import tools.kurgu as kurgu
    komutlar = []
    gercek = kurgu._ff
    monkeypatch.setattr(kurgu, "_ff", lambda args, **kw: komutlar.append(" ".join(map(str, args))) or gercek(args, **kw))
    s = _seans(tmp_path)
    ornek_video(sure=2, ad="a.mp4", klasor=s / Y.KAYIT)
    kanal_degistir(oyun={"ust_kirp": 0})
    kurgu.parca_uret(_p("a.mp4", 0, 1, altyazi=False), s, tmp_path / "o0.mov", False, None, None, None, tmp_path)
    kanal_degistir(oyun={"ust_kirp": 44})
    kurgu.parca_uret(_p("a.mp4", 0, 1, altyazi=False), s, tmp_path / "o44.mov", False, None, None, None, tmp_path)
    assert "crop=iw:ih-0:0:0" in komutlar[0] and "crop=iw:ih-88:0:44" in komutlar[1]


@pytest.mark.yavas
def test_cpu_ile_kisa_kurgu(tmp_path, ornek_video, monkeypatch):
    from tools import kurgu, ortak
    monkeypatch.setattr(ortak, "nvenc_var", lambda: False)
    s = _seans(tmp_path)
    ornek_video(sure=4, ad="a.mp4", klasor=s / Y.KAYIT)
    _kurgu(s, derleme=[_p("a.mp4", 0.5, 3.0, altyazi=False)])
    cikti = [y for y in kurgu.uret(s, sadece="derleme") if y.suffix == ".mp4"]
    assert cikti and all(abs(incele(y).sure - 3.0) < 0.15 for y in cikti)
    r = subprocess.run([FF, "-hide_banner", "-i", str(cikti[0])], capture_output=True, text=True, errors="replace")
    assert "h264" in r.stderr


def test_takipsiz_duzende_model_yuklenmez(kanal_yolu, tmp_path, monkeypatch):
    """Model (YOLO) yalnız "takip" düzenli Short varsa yüklenir; düzen _bolum_uret'e geçer (varsayılan kes)."""
    import tools.kurgu as kurgu
    yukleme, duzenler = [], []
    monkeypatch.setattr(kurgu, "model_yukle", lambda: yukleme.append(1))
    monkeypatch.setattr(kurgu, "fragman_sec", lambda *a: None)
    monkeypatch.setattr(kurgu, "_katmanlar", lambda *a: [])
    monkeypatch.setattr(kurgu, "_bolum_uret", lambda *a, duzen="?", **k: duzenler.append(duzen) or a[2])
    monkeypatch.setattr(kurgu, "plan_dogrula", lambda *a: None)
    s = _seans(tmp_path)
    shorts = [{"ad": "a", "parcalar": [_p("a.mp4")]}, {"ad": "b", "parcalar": [_p("a.mp4")], "duzen": "sigdir"}]
    json_yaz(s / "kurgu.json", {"baslik": "M", "derleme": [], "shorts": shorts})
    uret(s, sadece="shorts")
    assert yukleme == [] and duzenler == ["kes", "sigdir"]
    shorts.append({"ad": "c", "parcalar": [_p("a.mp4")], "duzen": "takip"})
    json_yaz(s / "kurgu.json", {"baslik": "M", "derleme": [], "shorts": shorts})
    uret(s, sadece="shorts")
    assert yukleme == [1]


def test_planda_gecersiz_duzen(kanal_yolu, tmp_path):
    s = _seans(tmp_path)
    (s / Y.KAYIT / "a.mp4").write_bytes(b"x")
    plan = {"baslik": "x", "derleme": [], "shorts": [{"ad": "a", "parcalar": [_p("a.mp4")], "duzen": "yan"}]}
    with pytest.raises(ValueError, match="duzen"):
        plan_dogrula(plan, s)


def test_short_videosu_tek_kez_kayipli_kodlanir(tmp_path, monkeypatch):
    """Ara parçalar kayıpsız (x264 qp 0); video yalnız son geçişte kayıplı kodlanır (müzikli ve müziksiz)."""
    import tools.kurgu as kurgu
    s = _seans(tmp_path)
    v = s / Y.KAYIT / "a.mp4"
    subprocess.run([FF, "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=60:d=1",
                    "-f", "lavfi", "-i", "sine=f=440:sample_rate=48000:d=1", "-map", "0:v", "-map", "1:a",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(v)], check=True)
    cagrilar, asil = [], kurgu._ff
    monkeypatch.setattr(kurgu, "_ff", lambda args, cwd=None: cagrilar.append([str(a) for a in args]) or asil(args, cwd))
    _kurgu(s, shorts=[{"ad": "a", "parcalar": [_p(v.name, 0, 0.5, altyazi=False), _p(v.name, 0.5, 0.5, altyazi=False)]}])
    uret(s, sadece="shorts")

    def kayipli(a):
        if "-c:v" not in a:
            return False
        kod = a[a.index("-c:v") + 1]
        return kod == "h264_nvenc" or (kod == "libx264" and "-qp" not in a)
    assert sum(map(kayipli, cagrilar)) == 1


def _uc_short(s):
    _kurgu(s, shorts=[{"ad": ad, "parcalar": [_p("a.mp4")]} for ad in ("a", "b", "c")])


def test_bilinmeyen_short_adi_hata(kanal_yolu, tmp_path, monkeypatch):
    import tools.kurgu as kurgu
    cagri = []
    monkeypatch.setattr(kurgu, "_bolum_uret", lambda *a, **k: cagri.append(a))
    monkeypatch.setattr(kurgu, "plan_dogrula", lambda *a: None)
    s = _seans(tmp_path)
    _uc_short(s)
    with pytest.raises(ValueError, match="yok"):
        uret(s, shorts=["b", "yok"])
    assert cagri == []


def test_yalniz_secilen_short(kanal_yolu, tmp_path, monkeypatch):
    import tools.kurgu as kurgu
    ciktilar = []
    monkeypatch.setattr(kurgu, "_bolum_uret", lambda *a, **k: ciktilar.append(a[2].name) or a[2])
    monkeypatch.setattr(kurgu, "_katmanlar", lambda *a: [])
    monkeypatch.setattr(kurgu, "plan_dogrula", lambda *a: None)
    s = _seans(tmp_path)
    _uc_short(s)
    uret(s, shorts=["b"])  # --short tek başına yeter: derleme üretilmez
    assert ciktilar == ["b.mp4"]


def test_taslak_yolu_ve_boyutu(tmp_path):
    s = _seans(tmp_path)
    v = s / Y.KAYIT / "a.mp4"
    subprocess.run([FF, "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=60:d=1",
                    "-f", "lavfi", "-i", "sine=f=440:sample_rate=48000:d=1", "-map", "0:v", "-map", "1:a",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(v)], check=True)
    _kurgu(s, shorts=[{"ad": "a", "baslik": "Uzun bir başlık deneme", "parcalar": [_p(v.name, 0, 1, altyazi=False)]}])
    out = uret(s, shorts=["a"], taslak=True)[0]
    b = incele(out)
    assert out == Y.taslak(s) / "short_a.mp4"
    assert (b.genislik, b.yukseklik) == (540, 960) and round(b.fps) == 30
    assert not (Y.yukle(s) / Y.SHORTS).exists()


def test_short_fragman_varsayilan_kapali(kanal_yolu, tmp_path, monkeypatch):
    import tools.kurgu as kurgu
    secilen = []
    monkeypatch.setattr(kurgu, "fragman_sec", lambda parcalar, s: secilen.append(len(parcalar)))
    monkeypatch.setattr(kurgu, "_katmanlar", lambda *a: [])
    monkeypatch.setattr(kurgu, "_bolum_uret", lambda *a, **k: a[2])
    monkeypatch.setattr(kurgu, "plan_dogrula", lambda *a: None)
    s = _seans(tmp_path)
    _kurgu(s, shorts=[{"ad": "a", "parcalar": [_p("a.mp4")]},
                      {"ad": "b", "parcalar": [_p("a.mp4")], "fragman": True}])
    uret(s, sadece="shorts")
    assert secilen == [1]  # yalnız açıkça isteyen Short


def test_ust_yazi_basta_ve_sonda(tmp_path, monkeypatch):
    """ust_yazi videonun başında ve sonunda görünür, ortada görünmez (özel karakterler sorun çıkarmaz); varken
    başlık kartı çizilmez."""
    import tools.kurgu as kurgu
    s = _seans(tmp_path)
    v = s / Y.KAYIT / "a.mp4"
    subprocess.run([FF, "-v", "error", "-f", "lavfi", "-i", "color=gray:s=1280x720:r=60:d=6",
                    "-f", "lavfi", "-i", "sine=f=440:sample_rate=48000:d=6", "-map", "0:v", "-map", "1:a",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(v)], check=True)
    cagrilar, asil = [], kurgu._ff
    monkeypatch.setattr(kurgu, "_ff", lambda args, cwd=None: cagrilar.append(" ".join(map(str, args))) or asil(args, cwd))
    _kurgu(s, shorts=[{"ad": "a", "baslik": "Başlık", "ust_yazi": "100%: Ali'nin \\ yolu",
                       "parcalar": [_p(v.name, i * 2, 2, altyazi=False) for i in range(3)]}])
    out = uret(s, sadece="shorts")[0]
    assert not any("lt(t," in c or "drawtext" in c for c in cagrilar)
    beyaz = {t: int((_kare_rengi_bolge(out, t, 0, 600).min(axis=2) > 235).sum()) for t in (0.1, 3.0, 5.9)}
    assert beyaz[0.1] > 2000 and beyaz[5.9] > 2000 and beyaz[3.0] < 50, beyaz


def _kare_rengi_bolge(video, t, y0, y1):
    r = subprocess.run([FF, "-v", "error", "-ss", str(t), "-i", str(video), "-frames:v", "1", "-f", "rawvideo",
                        "-pix_fmt", "rgb24", "-"], capture_output=True, check=True)
    b = incele(video)
    k = _TESLIM_OLCEK.get((b.genislik, b.yukseklik), 1)
    return np.frombuffer(r.stdout, np.uint8).reshape(b.yukseklik, b.genislik, 3)[round(y0 * k):round(y1 * k)]


def test_ust_yazi_cok_uzun_hata(kanal_yolu, tmp_path):
    s = _seans(tmp_path)
    (s / Y.KAYIT / "a.mp4").write_bytes(b"x")
    uzun = "Bu yazı o kadar uzun ki üç satıra kesinlikle sığmaz çünkü içinde bir sürü gereksiz kelime var işte"
    plan = {"baslik": "x", "derleme": [], "shorts": [{"ad": "a", "parcalar": [_p("a.mp4")], "ust_yazi": uzun}]}
    with pytest.raises(ValueError, match="ust_yazi"):
        plan_dogrula(plan, s)


def test_short_adlari_benzersiz(kanal_yolu, tmp_path):
    s = _seans(tmp_path)
    (s / Y.KAYIT / "a.mp4").write_bytes(b"x")
    plan = {"baslik": "x", "derleme": [], "shorts": [{"ad": "a", "parcalar": [_p("a.mp4")]},
                                                     {"ad": "a", "parcalar": [_p("a.mp4")]}]}
    with pytest.raises(ValueError, match="ad"):
        plan_dogrula(plan, s)


def test_sure_uyarilari(tmp_path):
    from tools.kurgu import plan_uyarilari

    def uyari(*sureler, yavas=False):
        return plan_uyarilari({"shorts": [{"ad": "a", "parcalar": [_p("a.mp4", 0, x, yavas=yavas) for x in sureler]}]},
                              tmp_path)
    assert any("ölü bölge" in u for u in uyari(20, 15))
    assert uyari(45.5) == [] and uyari(55) == [] and uyari(15) == []
    assert any("60 sn" in u for u in uyari(65))
    assert any("5 sn" in u for u in uyari(4))
    assert any("ölü bölge" in u for u in uyari(18, yavas=True))  # ağır çekim süreyi ikiye katlar


def test_mikrofon_tizleri_kismaz():
    """Mikrofon izi gürültü temizlemeden (afftdn) geçmez: sabit eşikli temizleme 1 kHz üstünü ~12 dB kısıp sesi boğuyordu."""
    from tools.kurgu import _ses_filtresi
    f, _ = _ses_filtresi(0, {0: [], 1: []}, 0.0, 5.0, True, None)
    mik = next(p for p in f if p.startswith("[0:a:1]"))
    assert "afftdn" not in mik and "highpass=f=80" in mik


def test_mikrofon_sabit_seviyede():
    """Mikrofon kelime kelime açılıp kısılmaz (uzun parçada ffmpeg ifade sınırını aşıyordu); sabit seviyede karışır."""
    from tools.kurgu import MIK_SEVIYE, _ses_filtresi
    kel = [Kelime("a", i * 0.4, i * 0.4 + 0.3, 1) for i in range(300)]
    f, _ = _ses_filtresi(0, {0: [], 1: kel}, 0.0, 120.0, True, None)
    mik = next(p for p in f if p.startswith("[0:a:1]"))
    assert "between" not in mik and f"volume={MIK_SEVIYE}" in mik


def test_uzun_muzik_kismasi_ffmpeg_kurulur():
    from tools.kurgu import _kisma_ifadesi
    ifade = _kisma_ifadesi([(i * 2.0, i * 2.0 + 1.0) for i in range(300)])
    r = subprocess.run([FF, "-v", "error", "-f", "lavfi", "-i", "anullsrc=d=1",
                        "-af", f"volume='{ifade}':eval=frame", "-f", "null", "-"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-300:]


def test_kisma_tam_susturur():
    from tools.kurgu import _kisma_ifadesi
    assert _kisma_ifadesi([(1.0, 2.0)], 1.0).startswith("1-1.0*")
    assert _kisma_ifadesi([(1.0, 2.0)]).startswith("1-0.6*")  # eski planlar aynı


def test_susma_araliklari_bolum_parcalari():
    from tools.kurgu import _susma_araliklari
    p = [{"video": "a", "bas": 0, "sure": 60, "bolum": 1}, {"video": "a", "bas": 70, "sure": 3},
         {"video": "a", "bas": 80, "sure": 30, "bolum": 2}]
    assert _susma_araliklari(p) == [(0.0, 60.0), (63.0, 93.0)]


def test_muzik_araliklari_secimi(monkeypatch):
    import tools.kurgu as kurgu
    monkeypatch.setattr(kurgu, "_konusma_zamani", lambda s, p: [(5.0, 6.0)])
    bolumlu = [{"video": "a", "bas": 0, "sure": 10, "bolum": 1}]
    duz = [{"video": "a", "bas": 0, "sure": 10}]
    assert kurgu.muzik_araliklari({"konusmada": "sus"}, Path("."), bolumlu) == ([(0.0, 10.0)], 1.0)
    assert kurgu.muzik_araliklari({"konusmada": "sus"}, Path("."), duz) == ([(5.0, 6.0)], kurgu.MUZIK_KISMA)
    assert kurgu.muzik_araliklari({}, Path("."), bolumlu) == ([(5.0, 6.0)], kurgu.MUZIK_KISMA)


def test_uzun_muzik_kismasi_komut_satirina_sigar(kanal_klasoru, tmp_path):
    """Uzun sohbet derlemesinde yüzlerce konuşma aralığı: filtre Windows komut satırı sınırını (32K) aşmamalı."""
    from tools.kurgu import muzik_wav_uret
    subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=220:sample_rate=48000:d=3",
                    str(kanal_klasoru / "muzik" / "m.wav")], check=True)
    konusma = [(i * 0.004, i * 0.004 + 0.002) for i in range(700)]
    yol = muzik_wav_uret({"dosya": "m.wav"}, konusma, 3.0, -20.0, tmp_path / "muzik.wav")
    assert yol.exists()


def test_susma_araliklari_bitisikleri_birlestirir():
    from tools.kurgu import _susma_araliklari
    p = [{"video": "a", "bas": 0, "sure": 10, "bolum": 1}, {"video": "a", "bas": 12, "sure": 5, "bolum": 1},
         {"video": "a", "bas": 20, "sure": 3}, {"video": "a", "bas": 30, "sure": 4, "bolum": 2}]
    assert _susma_araliklari(p) == [(0.0, 15.0), (18.0, 22.0)]


def test_susma_araliklari_mimde_de_susar(monkeypatch):
    """Mim kendi sesiyle duyulur: fon müziği mim boyunca da susar (bölümün ardındaki mim bölüme eklenir)."""
    import tools.kurgu as kurgu
    monkeypatch.setattr(kurgu, "parca_mim_suresi", lambda p: 2.0 if p.get("mim") else 0.0)
    p = [{"video": "a", "bas": 0, "sure": 10, "bolum": 1, "mim": "x.mp4"},
         {"video": "a", "bas": 20, "sure": 3, "mim": "y.mp4"},
         {"video": "a", "bas": 30, "sure": 4, "bolum": 2}]
    assert kurgu._susma_araliklari(p) == [(0.0, 12.0), (15.0, 21.0)]


def test_bulanik_gecis_araliklari():
    from tools.kurgu import BULANIK_SN, bulanik_araliklari
    p = [_p("a.mp4", gecis="bulanik"), _p("a.mp4"), _p("a.mp4", gecis="bulanik"), _p("a.mp4")]
    assert bulanik_araliklari(p) == [(0, BULANIK_SN), (BULANIK_SN, 0), (0, BULANIK_SN), (BULANIK_SN, 0)]
    assert bulanik_araliklari([_p("a.mp4", gecis="bulanik")]) == [(0, 0)]  # son parçadan sonra kesim yok


def test_bulanik_gecis_gecersiz(tmp_path):
    s = _seans(tmp_path)
    (s / Y.KAYIT / "a.mp4").write_bytes(b"x")
    with pytest.raises(ValueError, match="gecis"):
        plan_dogrula({"baslik": "x", "derleme": [_p("a.mp4", gecis="xfade")], "shorts": []}, s)


def test_bulanik_gecis_filtresi(tmp_path, ornek_video, monkeypatch):
    import tools.kurgu as kurgu
    komutlar = []
    gercek = kurgu._ff
    monkeypatch.setattr(kurgu, "_ff", lambda args, **kw: komutlar.append(" ".join(map(str, args))) or gercek(args, **kw))
    s = _seans(tmp_path)
    ornek_video(sure=3, ad="a.mp4", klasor=s / Y.KAYIT)
    kurgu.parca_uret(_p("a.mp4", 0, 2, altyazi=False), s, tmp_path / "o.mov", False, None, None, None, tmp_path,
                     bulanik=(0.2, 0.3))
    assert "gblur" in komutlar[-1] and "clip(1-T/0.2000" in komutlar[-1] and "clip((T-1.7000)/0.3000" in komutlar[-1]
    assert incele(tmp_path / "o.mov").sure == pytest.approx(2.0, abs=0.05)


def test_donma_klibi(tmp_path, ornek_video, kanal_degistir):
    import tools.kurgu as kurgu
    s = _seans(tmp_path)
    ornek_video(sure=2, ad="a.mp4", klasor=s / Y.KAYIT)
    parca = kurgu.parca_uret(_p("a.mp4", 0, 1, altyazi=False), s, tmp_path / "p.mov", False, None, None, None,
                             tmp_path, boyut=(640, 360))
    d = kurgu.donma_uret(parca, "kitap gibi", 0.7, tmp_path / "d.mov", False, (640, 360), tmp_path)
    b = incele(d)
    assert b.sure == pytest.approx(0.7, abs=0.03) and (b.genislik, b.yukseklik) == (640, 360)
    assert kurgu._ek_suresi({"donma": {"kelime": "x", "sure": 0.7}}) == pytest.approx(0.7)

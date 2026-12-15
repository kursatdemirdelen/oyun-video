import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from PIL import Image

from tools.resolve import dosya_url, fcpxml_yaz, zaman
from tools import yollar as Y


def _png(yol: Path, boyut=(2560, 1440)) -> Path:
    yol.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", boyut, (0, 0, 0, 0)).save(yol)
    return yol


def _parca(video, bas, sure, **ek):
    return {"video": video, "bas": bas, "sure": sure, **ek}


def _yaz(tmp_path, parcalar, gorseller=(), muzik=None, videolar=None):
    video = parcalar[0]["video"]
    hedef = tmp_path / "out" / "zaman_cizelgesi.fcpxml"
    fcpxml_yaz(hedef, parcalar, videolar or {video: 1500.0}, list(gorseller), muzik, ad="Test & Deneme")
    return ET.parse(hedef).getroot()


def _spine(kok):
    return list(kok.find("library/event/project/sequence/spine"))


def _asset(kok, ref):
    return kok.find(f"resources/asset[@id='{ref}']")


def test_zaman_kare_siniri():
    assert zaman(0) == "0s"
    assert zaman(1.0) == "60/60s"
    assert zaman(1.0083) == "60/60s"
    assert zaman(1.0091) == "61/60s"
    assert zaman(300.5) == "18030/60s"


def test_dosya_url_bosluk_ve_turkce():
    assert dosya_url(Path("C:/Ü klasör/a b.mp4")) == "file:///C:/%C3%9C%20klas%C3%B6r/a%20b.mp4"


def test_spine_parcalari_sirali_ve_video_sessiz(tmp_path):
    v = tmp_path / "kayit 1.mp4"
    kok = _yaz(tmp_path, [_parca(v, 60.0, 6.0), _parca(v, 300.0, 4.5)])
    assert kok.tag == "fcpxml" and kok.get("version") == "1.9"
    klipler = _spine(kok)
    assert [k.get("offset") for k in klipler] == ["0s", "360/60s"]
    assert [k.get("start") for k in klipler] == ["3600/60s", "18000/60s"]
    assert [k.get("duration") for k in klipler] == ["360/60s", "270/60s"]
    seq = kok.find("library/event/project/sequence")
    assert seq.get("duration") == "630/60s"
    assert kok.find("library/event/project").get("name") == "Test & Deneme"
    va = _asset(kok, klipler[0].get("ref"))
    assert va.get("hasAudio") == "0" and va.get("hasVideo") == "1"
    assert va.get("duration") == "90000/60s"
    assert va.find("media-rep").get("src").endswith("/kayit%201.mp4")
    assert klipler[0].get("ref") == klipler[1].get("ref")  # aynı kayıt tek asset


def test_kesirli_sureler_kaymadan_birikir(tmp_path):
    v = tmp_path / "k.mp4"
    kok = _yaz(tmp_path, [_parca(v, 10.0, 1 / 3) for _ in range(3)])
    assert [k.get("offset") for k in _spine(kok)] == ["0s", "20/60s", "40/60s"]
    assert kok.find("library/event/project/sequence").get("duration") == "60/60s"


def test_parca_sesi_a1_izinde_tutamacli(tmp_path):
    v = tmp_path / "k.mp4"
    wav = tmp_path / "ses" / "p00.wav"
    kok = _yaz(tmp_path, [_parca(v, 60.0, 6.0, ses=wav, ses_bas=2.0, ses_sure=10.0),
                          _parca(v, 300.0, 6.0)])
    ilk, ikinci = _spine(kok)
    ses = ilk.find("asset-clip")
    assert ses.get("lane") == "-1"
    assert ses.get("offset") == "3600/60s"  # bağlı klip offset'i parent'ın kaynak zamanında
    assert ses.get("start") == "120/60s"
    assert ses.get("duration") == "360/60s"
    sa = _asset(kok, ses.get("ref"))
    assert sa.get("hasAudio") == "1" and sa.get("duration") == "600/60s"
    assert ikinci.find("asset-clip") is None


def test_gorsel_dogru_parcaya_ve_ize_baglanir(tmp_path):
    v = tmp_path / "k.mp4"
    cor = _png(tmp_path / "gorsel" / "corolla.png")
    e46 = _png(tmp_path / "gorsel" / "e46_1.png")
    kok = _yaz(tmp_path, [_parca(v, 60.0, 6.0), _parca(v, 300.0, 6.0)],
               gorseller=[{"dosya": cor, "zaman": 7.0, "sure": 3.0, "iz": 3},
                          {"dosya": e46, "zaman": 1.5, "sure": 2.0, "iz": 2}])
    ilk, ikinci = _spine(kok)
    g1 = ilk.find("video")
    assert g1.get("lane") == "1" and g1.get("offset") == "3690/60s" and g1.get("duration") == "120/60s"
    g2 = ikinci.find("video")
    assert g2.get("lane") == "2" and g2.get("offset") == "18060/60s" and g2.get("duration") == "180/60s"
    ga = _asset(kok, g2.get("ref"))
    assert ga.get("duration") == "0s"
    fmt = kok.find(f"resources/format[@id='{ga.get('format')}']")
    assert (fmt.get("width"), fmt.get("height")) == ("2560", "1440")


def test_ayni_gorsel_tek_asset(tmp_path):
    v = tmp_path / "k.mp4"
    cor = _png(tmp_path / "gorsel" / "corolla.png")
    kok = _yaz(tmp_path, [_parca(v, 60.0, 6.0)],
               gorseller=[{"dosya": cor, "zaman": 0.5, "sure": 1.0, "iz": 3},
                          {"dosya": cor, "zaman": 3.0, "sure": 1.0, "iz": 3}])
    refler = {g.get("ref") for g in _spine(kok)[0].findall("video")}
    assert len(refler) == 1


def test_gorsel_zaman_cizelgesi_disinda_hata(tmp_path):
    v = tmp_path / "k.mp4"
    cor = _png(tmp_path / "gorsel" / "corolla.png")
    with pytest.raises(ValueError, match="zaman"):
        _yaz(tmp_path, [_parca(v, 60.0, 6.0)], gorseller=[{"dosya": cor, "zaman": 6.0, "sure": 1.0, "iz": 3}])


def test_muzik_a2_izinde_bastan(tmp_path):
    v = tmp_path / "k.mp4"
    m = tmp_path / "muzik.wav"
    kok = _yaz(tmp_path, [_parca(v, 60.0, 6.0), _parca(v, 300.0, 6.0)], muzik={"dosya": m, "sure": 20.0})
    ilk = _spine(kok)[0]
    mk = [k for k in ilk.findall("asset-clip") if k.get("lane") == "-2"]
    assert len(mk) == 1
    assert mk[0].get("offset") == "3600/60s" and mk[0].get("start") == "0s"
    assert mk[0].get("duration") == "720/60s"  # müzik zaman çizelgesinden uzunsa kırpılır


def test_bos_parca_listesi_hata(tmp_path):
    with pytest.raises(ValueError):
        fcpxml_yaz(tmp_path / "x.fcpxml", [], {}, [], None, ad="x")


def test_kirp_transform(tmp_path):
    v = tmp_path / "k.mp4"
    hedef = tmp_path / "k.fcpxml"
    cor = _png(tmp_path / "gorsel" / "corolla.png")
    fcpxml_yaz(hedef, [_parca(v, 60.0, 6.0), _parca(v, 300.0, 6.0)], {v: 1500.0},
               [{"dosya": cor, "zaman": 1.0, "sure": 1.0, "iz": 3}], None, ad="x", kirp=44)
    for k in _spine(ET.parse(hedef).getroot()):
        ilk = list(k)[0]  # intrinsic parametreler bağlı kliplerden önce gelir
        assert ilk.tag == "adjust-transform"
        sx, sy = map(float, ilk.get("scale").split())
        assert sx == 1 and sy == pytest.approx(1440 / (1440 - 88), abs=1e-5)  # önizlemedeki crop+scale ile aynı
    assert ET.parse(hedef).getroot().find(".//video/adjust-transform") is None  # görseller ölçeklenmez


# --- Resolve paketi -------------------------------------------------------------------------------------------

def _seans(tmp_path):
    s = tmp_path / "seans"
    for alt in (Y.KAYIT, Y.ARAC, Y.SECIM):
        (s / alt).mkdir(parents=True)
    return s


def _p(video, bas, sure, **ek):
    return {"video": video, "bas": bas, "sure": sure, "yavas": False, "altyazi": True, "mim": None, **ek}


def _srt(yol: Path) -> list[tuple[str, str]]:
    bloklar = [b.splitlines() for b in yol.read_text("utf-8").strip().split("\n\n")]
    return [(b[1], " ".join(b[2:])) for b in bloklar]


def test_altyazi_srt_cizelge_zamani_ve_maske(tmp_path):
    from tools.ortak import Kelime, json_yaz
    from tools.resolve import altyazi_srt
    s = _seans(tmp_path)
    json_yaz(s / Y.ARAC / "a.iz0.kelimeler.json",
             [Kelime("merhaba", 1.0, 1.4, 0), Kelime("disarida", 5.0, 5.3, 0), Kelime("siktir", 11.0, 11.3, 0),
              Kelime("gizli", 20.2, 20.5, 0)])
    json_yaz(s / Y.ARAC / "a.iz1.kelimeler.json", [Kelime("selam", 11.4, 11.7, 1)])
    parcalar = [_p("a.mp4", 0.5, 2.0), _p("a.mp4", 10.5, 2.0), _p("a.mp4", 20.0, 1.0, altyazi=False)]
    out = altyazi_srt(parcalar, s, ["siktir"], tmp_path / "a.srt")
    assert _srt(out) == [("00:00:00,500 --> 00:00:00,900", "merhaba"),
                         ("00:00:02,500 --> 00:00:03,200", "s*** selam")]


def test_altyazi_srt_tek_iz(tmp_path):
    from tools.ortak import Kelime, json_yaz
    from tools.resolve import altyazi_srt
    s = _seans(tmp_path)
    json_yaz(s / Y.ARAC / "a.iz0.kelimeler.json", [Kelime("oyun", 1.0, 1.2, 0)])
    json_yaz(s / Y.ARAC / "a.iz1.kelimeler.json", [Kelime("mikrofon", 1.3, 1.6, 1)])
    out = altyazi_srt([_p("a.mp4", 0.0, 2.0, altyazi=1)], s, None, tmp_path / "a.srt")
    assert [m for _, m in _srt(out)] == ["mikrofon"]


@pytest.fixture
def paket_seans(tmp_path, ornek_video, monkeypatch, kanal_yolu):
    import subprocess

    import tools.katman as katman
    import tools.kurgu as kurgu
    from tools.ortak import FF, Kelime, json_yaz
    s = _seans(tmp_path)
    ornek_video(sure=12, ad="a b.mp4", klasor=s / Y.KAYIT)
    mimler, muzik = tmp_path / "mimler", tmp_path / "muzik"
    mimler.mkdir()
    muzik.mkdir()
    Image.new("RGBA", (400, 200), (0, 255, 0, 255)).save(mimler / "yesil.png")
    subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=500:sample_rate=48000:d=3",
                    "-c:a", "pcm_s16le", str(muzik / "m.wav")], check=True)
    kanal_yolu(mimler=mimler, muzik=muzik)
    json_yaz(s / Y.ARAC / "a b.iz0.kelimeler.json", [Kelime("kartoncu", 2.0, 2.4, 0)])
    json_yaz(s / "kurgu.json", {
        "baslik": "Paket", "shorts": [], "baslik_karti": False,
        "derleme": [_p("a b.mp4", 1.0, 3.0), _p("a b.mp4", 6.0, 1.8)],
        "muzik": {"dosya": "m.wav", "kunye": "Müzik: Deneme"}})
    return s


def _wav_sure(yol: Path) -> float:
    import wave
    with wave.open(str(yol)) as w:
        return w.getnframes() / w.getframerate()


def test_paket_dosyalari_ve_referanslar(paket_seans):
    from urllib.parse import unquote

    from tools.resolve import paket_uret
    out = paket_uret(paket_seans)
    assert out == Y.resolve(paket_seans)
    for ad in ("zaman_cizelgesi.fcpxml", "muzik.wav", "altyazi.srt", "OKU.md", "ses/p000.wav", "ses/p001.wav"):
        assert (out / ad).is_file(), ad
    kok = ET.parse(out / "zaman_cizelgesi.fcpxml").getroot()
    for rep in kok.iter("media-rep"):
        assert Path(unquote(rep.get("src")[len("file:///"):])).is_file(), rep.get("src")
    assert sorted(p.name for p in (out / "gorsel").glob("*.png")) == ["kunye.png"]
    seq = kok.find("library/event/project/sequence")
    assert seq.get("duration") == "288/60s"  # 3.0 + 1.8 sn
    assert _wav_sure(out / "muzik.wav") == pytest.approx(4.8, abs=0.01)
    lanes = sorted(v.get("lane") for v in kok.iter("video"))
    assert lanes == ["3"]  # künye V4
    assert all(list(k)[0].tag == "adjust-transform" for k in _spine(kok))
    assert "kartoncu" in (out / "altyazi.srt").read_text("utf-8")


def test_paket_var_olani_ezmez(paket_seans):
    from tools.resolve import paket_uret
    eski = Y.resolve(paket_seans)
    eski.mkdir()
    (eski / "elle.txt").write_text("kullanıcının dosyası", encoding="utf-8")
    paket_uret(paket_seans)
    kenar = list((Y.arac(paket_seans) / "yedek").glob("resolve_eski_*"))
    assert len(kenar) == 1 and (kenar[0] / "elle.txt").read_text("utf-8") == "kullanıcının dosyası"
    assert (Y.resolve(paket_seans) / "zaman_cizelgesi.fcpxml").is_file()


@pytest.mark.gpu
def test_paket_giris_bitis_cizelgede(paket_seans):
    from tools.ortak import json_oku, json_yaz
    from tools.resolve import paket_uret
    plan = json_oku(paket_seans / "kurgu.json")
    json_yaz(paket_seans / "kurgu.json", {**plan, "giris": True, "bitis": True})
    out = paket_uret(paket_seans)
    kok = ET.parse(out / "zaman_cizelgesi.fcpxml").getroot()
    assert kok.find("library/event/project/sequence").get("duration") == "1128/60s"  # 2 + 4.8 + 12 sn
    klipler = list(_spine(kok))
    assert "giris" in klipler[0].get("name") and "bitis" in klipler[-1].get("name")
    assert klipler[1].get("offset") == "120/60s"
    assert not any(c.tag == "adjust-transform" for k in (klipler[0], klipler[-1]) for c in k)
    assert _wav_sure(out / "muzik.wav") == pytest.approx(18.8, abs=0.01)
    assert "00:00:03,000 -->" in (out / "altyazi.srt").read_text("utf-8")  # kelime 1 sn + giriş 2 sn


def test_paket_mim_donma_ve_agir_cekim_hazir_klip(paket_seans):
    """Araya giren klipler çizelgeye girer; sonraki parça ve efektler videodaki yerinde kalır."""
    from tools.kanal import kanal
    from tools.ortak import json_oku, json_yaz
    from tools.resolve import paket_uret
    plan = json_oku(paket_seans / "kurgu.json")
    plan["derleme"][0]["mim"] = "yesil.png"  # 1,5 sn
    plan["derleme"].append(_p("a b.mp4", 9.0, 1.0, yavas=True))  # çizelgede 2 sn
    plan["efektler"] = [{"video": "a b.mp4", "zaman": 2.0, "tur": "donma", "kelime": "dur", "sure": 0.7},
                        {"video": "a b.mp4", "zaman": 6.5, "tur": "gorsel", "dosya": "yesil.png", "sure": 1.0}]
    json_yaz(paket_seans / "kurgu.json", plan)
    assert (kanal().mimler / "yesil.png").exists()
    out = paket_uret(paket_seans)
    kok = ET.parse(out / "zaman_cizelgesi.fcpxml").getroot()
    klipler = list(_spine(kok))
    sureler = [60, 42, 120, 90, 108, 120]  # 1,0 · donma 0,7 · 2,0 · mim 1,5 · 1,8 · ağır çekim 2,0 sn
    assert [k.get("duration") for k in klipler] == [f"{n}/60s" for n in sureler]
    assert [k.get("name").split("_")[-1] for k in klipler if "_" in k.get("name")] == ["donma", "mim", "yavas"]
    gorsel = next(v for v in klipler[4].iter("video") if v.get("lane") == "2")  # 6,5 sn kayıtta: parçanın 0,5. sn'si
    assert gorsel.get("offset") == f"{round(6.5 * 60)}/60s"
    assert _wav_sure(out / "muzik.wav") == pytest.approx(sum(sureler) / 60, abs=0.01)

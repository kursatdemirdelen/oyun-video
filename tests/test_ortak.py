import pytest
from pathlib import Path

from tools.ortak import Kelime, VideoBilgi, ff_yol, incele, json_oku, json_yaz


def test_incele_iki_iz(ornek_video):
    v = ornek_video(sure=6, iz=2)
    b = incele(v)
    assert isinstance(b, VideoBilgi)
    assert abs(b.sure - 6) < 0.1
    assert (b.genislik, b.yukseklik) == (2560, 1440)
    assert abs(b.fps - 60) < 0.01
    assert b.ses_iz == 2
    assert b.yol == v


def test_incele_tek_iz(ornek_video):
    b = incele(ornek_video(sure=2, iz=1, ad="tek.mp4"))
    assert b.ses_iz == 1


def test_ff_yol_bosluk_turkce():
    assert ff_yol(Path("C:/a b/ş.txt")) == "C\\:/a b/ş.txt"


def test_ff_yol_tirnak_kacisi():
    assert ff_yol(Path("C:/x/o'kim.txt")) == "C\\:/x/o\\'kim.txt"


def test_json_gidis_donus_kelime(tmp_path):
    k = [Kelime("selam", 1.2, 1.6, 0), Kelime("şöyle", 2.0, 2.4, 1)]
    yol = tmp_path / "ç" / "k.json"
    json_yaz(yol, k)
    geri = [Kelime(**d) for d in json_oku(yol)]
    assert geri == k


def test_json_path_destegi(tmp_path):
    yol = tmp_path / "v.json"
    json_yaz(yol, VideoBilgi(Path("C:/a/b.mp4"), 1.0, 10, 10, 60.0, 1))
    assert json_oku(yol)["yol"] == "C:/a/b.mp4"


def test_videolar_mkv_ve_mp4(tmp_path):
    from tools.ortak import videolar
    for ad in ("a.MKV", "b.mp4", "c.txt"):
        (tmp_path / ad).write_bytes(b"x")
    assert [p.name for p in videolar(tmp_path)] == ["a.MKV", "b.mp4"]


def test_mikrofon_var_ayar_ve_kayit(kanal_degistir, capsys, monkeypatch):
    from pathlib import Path

    import tools.ortak as ortak
    from tools.ortak import VideoBilgi, mikrofon_var
    monkeypatch.setattr(ortak, "_TEK_IZ_UYARILDI", set())
    iki = VideoBilgi(Path("iki.mp4"), 1.0, 60.0, 2560, 1440, 2)
    tek = VideoBilgi(Path("tek.mp4"), 1.0, 60.0, 2560, 1440, 1)
    assert mikrofon_var(iki) is True
    assert mikrofon_var(tek) is False and mikrofon_var(tek) is False
    assert capsys.readouterr().out.count("uyarı: tek.mp4 tek ses izli") == 1
    kanal_degistir(kayit={"mikrofon_izi": None})
    assert mikrofon_var(iki) is False
    assert "uyarı" not in capsys.readouterr().out


def test_kodlayici_nvenc_yokken_libx264(monkeypatch):
    from tools import ortak
    monkeypatch.setattr(ortak, "nvenc_var", lambda: False)
    for tur, crf in (("genis", "20"), ("hafif", "23")):
        k = ortak.kodlayici(tur)
        assert "h264_nvenc" not in k and k[:8] == ["-c:v", "libx264", "-preset", "medium", "-crf", crf, "-r", "60"]
        assert k[k.index("-c:a"):k.index("-c:a") + 2] == ["-c:a", "aac"]
    k = ortak.kodlayici("dikey")  # Shorts: kalite öncelikli x264 yedeği
    assert k[:6] == ["-c:v", "libx264", "-preset", "slow", "-crf", "16"]
    assert k[k.index("-maxrate") + 1] == "45M" and k[k.index("-b:a") + 1] == "384k"


def test_dikey_kodlayici_30_mbps(monkeypatch):
    from tools import ortak
    monkeypatch.setattr(ortak, "nvenc_var", lambda: True)
    k = ortak.kodlayici("dikey")  # 1440x2560 teslim: öneri 24 Mbps, kalite önceliğiyle üstü
    assert k[k.index("-b:v") + 1] == "30M" and k[k.index("-maxrate") + 1] == "45M"
    assert k[k.index("-b:a") + 1] == "384k" and k[k.index("-r") + 1] == "60"


def test_taslak_kodlayici_hizli(monkeypatch):
    from tools import ortak
    for nv in (True, False):  # taslak her makinede aynı: x264 ultrafast, 30 fps
        monkeypatch.setattr(ortak, "nvenc_var", lambda nv=nv: nv)
        k = ortak.kodlayici("taslak")
        assert "libx264" in k and k[k.index("-preset") + 1] == "ultrafast" and k[k.index("-r") + 1] == "30"


def test_kodlayici_nvenc_varken_bugunku(monkeypatch):
    from tools import ortak
    monkeypatch.setattr(ortak, "nvenc_var", lambda: True)
    assert ortak.kodlayici("genis") == [
        "-c:v", "h264_nvenc", "-preset", "p6", "-tune", "hq", "-rc", "vbr", "-cq", "18",
        "-b:v", "40M", "-maxrate", "60M", "-bufsize", "80M",
        "-r", "60", "-profile:v", "high", "-pix_fmt", "yuv420p", "-g", "30", "-bf", "2",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-c:a", "aac", "-b:a", "384k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart"]
    with pytest.raises(ValueError, match="tur"):
        ortak.kodlayici("yok")


def test_youtube_kodlama_ayarlari():
    from tools.ortak import kodlayici
    for tur in ("genis", "4k", "dikey"):
        k = kodlayici(tur)
        assert k[k.index("-g") + 1] == "30" and k[k.index("-bf") + 1] == "2"  # GOP yarım kare hızı, 2 B-kare
        assert k[k.index("-colorspace") + 1] == "bt709" and k[k.index("-b:a") + 1] == "384k"

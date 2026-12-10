from tools.ortak import Kelime
from tools.sansur import bip_filtresi, normalize, sansurlenecek, sozluk_oku, yildizla

SOZLUK = ["siktir", "amk", "sik"]


def _k(m):
    return Kelime(m, 0.0, 0.5, 0)


def _yakalanan(*metinler):
    return [k.metin for k in sansurlenecek([_k(m) for m in metinler], SOZLUK)]


def test_normalize_turkce():
    assert normalize("SİKTİR!") == "siktir"
    assert normalize("IŞIK") == "ışık"


def test_buyuk_harf_i():
    assert _yakalanan("SİKTİR") == ["SİKTİR"]


def test_ekli_hali():
    assert _yakalanan("siktirin") == ["siktirin"]


def test_kisaltma_noktali():
    assert _yakalanan("Amk.") == ["Amk."]


def test_masum_kelime():
    assert _yakalanan("sikke", "amkara", "selam") == []
    assert _yakalanan("sik", "siki") == ["sik"]


def test_yildizla():
    assert yildizla("Siktir") == "S***"
    assert yildizla("amk.") == "a***"


def test_sozluk_oku(tmp_path):
    p = tmp_path / "s.txt"
    p.write_text("# yorum\n\nSiktir\n amk \n", encoding="utf-8")
    assert sozluk_oku(p) == ["siktir", "amk"]


def test_bip_filtresi_aralik():
    f = bip_filtresi([(1.2, 1.6), (4.0, 4.5)], giris="[a0]", cikis="[a0s]")
    assert "between(t,1.2,1.6)" in f and "between(t,4,4.5)" in f
    assert f.startswith("[a0]") and f.endswith("[a0s]")
    assert "1000" in f


def test_bip_filtresi_bos():
    assert bip_filtresi([], giris="[x]", cikis="[y]") == "[x]anull[y]"


def test_bip_ffmpeg_ile_calisir(tmp_path, ornek_video):
    import subprocess

    import numpy as np

    from tools.ortak import FF
    v = ornek_video(sure=3, iz=1, ad="b.mp4")
    f = bip_filtresi([(1.0, 2.0)], giris="[0:a:0]", cikis="[s]")
    raw = subprocess.run([FF, "-v", "error", "-i", str(v), "-filter_complex", f, "-map", "[s]",
                          "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.int16).astype(np.float32)
    parca = x[int(1.2 * 16000):int(1.8 * 16000)]
    tepe = np.fft.rfftfreq(len(parca), 1 / 16000)[np.argmax(np.abs(np.fft.rfft(parca)))]
    assert abs(tepe - 1000) < 20
    once = x[int(0.2 * 16000):int(0.8 * 16000)]
    tepe0 = np.fft.rfftfreq(len(once), 1 / 16000)[np.argmax(np.abs(np.fft.rfft(once)))]
    assert abs(tepe0 - 440) < 20


def test_sozluk_varsayilan_kanaldan(kanal_klasoru):
    assert sozluk_oku() == ["amk", "aq", "siktir", "orospu", "piç"]


def test_uzun_bip_filtresi_ffmpeg_kurulur():
    import subprocess
    import imageio_ffmpeg
    f = bip_filtresi([(i * 2.0, i * 2.0 + 0.5) for i in range(300)], giris="[0:a]", cikis="[s]")
    r = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "anullsrc=d=1:cl=stereo",
                        "-filter_complex", f, "-map", "[s]", "-f", "null", "-"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-300:]


def test_bip_filtresi_bipsiz_susturur():
    from tools.sansur import bip_filtresi
    f = bip_filtresi([(1, 2), (3, 4)], "[a]", "[b]", bipsiz=[(3, 4)])
    assert "between(t,3,4)" in f.split("aevalsrc")[0] and "between(t,3,4)" not in f.split("aevalsrc")[1]
    assert bip_filtresi([(1, 2)], "[a]", "[b]", bipsiz=[(1, 2)]) == "[a]volume=enable='between(t,1,2)':volume=0[b]"

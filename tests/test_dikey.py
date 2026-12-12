import numpy as np
import pytest

from tools.dikey import kare_kadrajla
from tools.tespit import KESIM_ORAN


def _kare(w=2560, h=1352):
    """Sol yarı kırmızı, sağ yarı mavi, ortada dar beyaz şerit (BGR)."""
    k = np.zeros((h, w, 3), np.uint8)
    k[:, : w // 2] = (0, 0, 255)
    k[:, w // 2:] = (255, 0, 0)
    k[:, w // 2 - 20: w // 2 + 20] = 255
    return k


def test_cikti_boyutu_her_genislikte():
    for cw in (KESIM_ORAN, 0.45, 1.0):
        assert kare_kadrajla(_kare(), 0.5, cw).shape == (1920, 1080, 3)


def test_dar_kesim_merkezi_izler():
    sol = kare_kadrajla(_kare(), 0.0, KESIM_ORAN)
    sag = kare_kadrajla(_kare(), 1.0, KESIM_ORAN)
    assert tuple(sol[960, 540]) == (0, 0, 255) and tuple(sag[960, 540]) == (255, 0, 0)


def test_genis_kesimde_keskin_on_plan_ve_bulanik_arka_plan():
    cikti = kare_kadrajla(_kare(), 0.5, 1.0)
    assert tuple(cikti[960, 540]) == (255, 255, 255)  # ön plandaki şerit keskin
    assert cikti[100, 540].max() < 200                # üstte karartılmış bulanık dolgu
    assert cikti[100, 100].argmax() == 2              # kırmızı kanal: dolgu aynı kareden


def test_kesim_kenari_asmaz():
    kare = _kare()
    assert kare_kadrajla(kare, -3.0, 0.4).shape == (1920, 1080, 3)
    assert kare_kadrajla(kare, 7.0, 0.4).shape == (1920, 1080, 3)


# --- Takipsiz düzenler (kes, sigdir) ----------------------------------------------------------------------------

def _isaretli(yol, w, h):
    """Gri zemin; ortada kırmızı kare, sol kenarda yeşil, sağ kenarda mavi işaret (dikey ortada)."""
    import subprocess

    from tools.ortak import FF
    kutular = ("drawbox=x=(iw-200)/2:y=(ih-200)/2:w=200:h=200:color=red:t=fill,"
               "drawbox=x=0:y=ih/2-50:w=40:h=100:color=lime:t=fill,"
               "drawbox=x=iw-40:y=ih/2-50:w=40:h=100:color=blue:t=fill")
    subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", f"color=gray:s={w}x{h}:r=60:d=0.5",
                    "-vf", kutular, "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p", str(yol)], check=True)
    return yol


def _filtre_karesi(kaynak, filtre, boyut=(1080, 1920)):
    import subprocess

    from tools.ortak import FF
    r = subprocess.run([FF, "-v", "error", "-i", str(kaynak), "-filter_complex", filtre, "-map", "[s]",
                        "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(boyut[1], boyut[0], 3).astype(int)


def test_kes_ortadan_dikey_keser(tmp_path):
    from tools.dikey import dikey_filtre
    k = _filtre_karesi(_isaretli(tmp_path / "a.mp4", 2560, 1440), dikey_filtre("kes", 44, (1080, 1920)))
    orta = k[900:1020, 500:580]
    assert (orta[..., 0] > 180).all() and (orta[..., 1] < 80).all()  # kırmızı kare ortada
    assert k[:100].mean() > 60 and k[-100:].mean() > 60  # siyah bant yok
    assert k[:, :60].mean() > 60  # kenar işaretleri kesimin dışında: sol kenar gri


def test_sigdir_tum_genisligi_gosterir(tmp_path):
    from tools.dikey import dikey_filtre
    k = _filtre_karesi(_isaretli(tmp_path / "a.mp4", 2560, 1440), dikey_filtre("sigdir", 44, (1080, 1920)))
    satir = k[864]  # görüntü merkezi yüksekliğin %45'inde
    assert satir[:10, 1].mean() > 180 and satir[:10, 0].mean() < 100  # sol kenarda yeşil
    assert satir[-10:, 2].mean() > 180 and satir[-10:, 0].mean() < 100  # sağ kenarda mavi
    assert k[:384].mean() < 10 and k[1440:].mean() < 10  # üst %20 ve alt %25 siyah


def test_sigdir_1080p_kaynak_ve_altyazi_boslugu(tmp_path):
    from tools.dikey import dikey_filtre, sigdir_alt_bosluk
    k = _filtre_karesi(_isaretli(tmp_path / "a.mp4", 1920, 1080), dikey_filtre("sigdir", 0, (1080, 1920)))
    dolu = np.where(k.mean(axis=(1, 2)) > 30)[0]
    assert abs((dolu[-1] - dolu[0] + 1) - 608) <= 2  # oran korunur
    alt = sigdir_alt_bosluk((1920, 1080), 0, (1080, 1920))
    assert abs((1920 - (alt - 40)) - (dolu[-1] + 1)) <= 2  # altyazı görüntünün alt kenarından 40 px yukarıda


def test_sigdir_alt_bosluk_hud_kirpili():
    from tools.dikey import sigdir_alt_bosluk
    assert sigdir_alt_bosluk((2560, 1440), 44, (1080, 1920)) == 812


def test_altyazi_alt_boslugu_ayarlanir(tmp_path):
    from tools.altyazi import ass_yaz
    from tools.ortak import Kelime
    y = ass_yaz([Kelime("selam", 0.1, 0.5, 0)], 0, 2, tmp_path / "a.ass", True, None, alt_bosluk=700)
    stil = next(s for s in y.read_text(encoding="utf-8").splitlines() if s.startswith("Style:"))
    assert stil.endswith(",700,1")
    v = ass_yaz([Kelime("selam", 0.1, 0.5, 0)], 0, 2, tmp_path / "b.ass", True, None)
    assert next(s for s in v.read_text(encoding="utf-8").splitlines() if s.startswith("Style:")).endswith(",560,1")


def test_gecersiz_duzen():
    from tools.dikey import dikey_filtre
    with pytest.raises(ValueError, match="duzen"):
        dikey_filtre("yan", 0, (1080, 1920))


def test_orantili_bant_sigdirdan_yuksek():
    from tools.dikey import bant_yuksekligi, dikey_filtre, sigdir_alt_bosluk
    assert bant_yuksekligi("sigdir", (2560, 1440), 0, 1080) == 608
    assert bant_yuksekligi("orantili", (2560, 1440), 0, 1080) == 810
    assert "crop='min(iw" in dikey_filtre("orantili", 0, (1080, 1920))
    assert sigdir_alt_bosluk((2560, 1440), 0, (1080, 1920), "orantili") < sigdir_alt_bosluk((2560, 1440), 0, (1080, 1920))


def test_kare_bant_ekranin_yarisindan_fazla():
    from tools.dikey import bant_yuksekligi, dikey_filtre
    assert bant_yuksekligi("kare", (2560, 1440), 0, 1080) == 1080
    assert "crop='min(iw" in dikey_filtre("kare", 0, (1080, 1920))

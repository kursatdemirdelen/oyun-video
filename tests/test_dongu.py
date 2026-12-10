import subprocess
from pathlib import Path

import numpy as np
import pytest

from tests.conftest import FF
from tools.dongu import dongu_bas, dongu_uygula


def _kareli_video(hedef: Path, kareler: list[np.ndarray], fps: int = 10) -> Path:
    """Verilen gri karelerden kayıpsız video (karşılaştırma kodlama bozulmasından etkilenmesin)."""
    h, w = kareler[0].shape
    subprocess.run([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}",
                    "-r", str(fps), "-i", "-", "-c:v", "libx264", "-qp", "0", "-pix_fmt", "yuv420p", str(hedef)],
                   input=b"".join(k.tobytes() for k in kareler), check=True)
    return hedef


@pytest.fixture
def dongulu_video(tmp_path):
    """3 sn, 10 fps; her kare farklı rastgele desen, son kare 12. kareye (1.2 sn) eşit."""
    rng = np.random.default_rng(7)
    kareler = [rng.integers(0, 256, (72, 128), dtype=np.uint8) for _ in range(30)]
    kareler[-1] = kareler[12].copy()
    return _kareli_video(tmp_path / "dongu ş.mp4", kareler)


def test_son_kareye_en_benzer_baslangic(dongulu_video):
    assert dongu_bas(dongulu_video, 0.0, 3.0, arama=2.0) == pytest.approx(1.2, abs=0.06)


def test_arama_penceresi_disina_cikmaz(dongulu_video):
    assert dongu_bas(dongulu_video, 0.0, 3.0, arama=0.8) <= 0.8 + 1e-6


def test_dongu_uygula_ilk_parcayi_kirpar(dongulu_video, tmp_path, monkeypatch):
    import tools.dongu as D
    monkeypatch.setattr(D.Y, "kayitlar", lambda seans: dongulu_video.parent)
    parcalar = [{"video": dongulu_video.name, "bas": 0.0, "sure": 3.0}]
    yeni = dongu_uygula(parcalar, tmp_path, arama=2.0, en_az=0.5)
    assert yeni[0]["bas"] == pytest.approx(1.2, abs=0.06)
    assert yeni[0]["bas"] + yeni[0]["sure"] == pytest.approx(3.0, abs=1e-6)  # bitiş yerinde kalır
    assert parcalar[0]["bas"] == 0.0  # girdi değişmez


def test_dongu_kisa_parcayi_asiri_kirpmaz(dongulu_video, tmp_path, monkeypatch):
    import tools.dongu as D
    monkeypatch.setattr(D.Y, "kayitlar", lambda seans: dongulu_video.parent)
    parcalar = [{"video": dongulu_video.name, "bas": 0.0, "sure": 3.0}]
    yeni = dongu_uygula(parcalar, tmp_path, arama=2.0, en_az=2.5)  # 1.2 sn kırpmak 1.8 sn bırakır: arama daralır
    assert yeni[0]["sure"] >= 2.5 - 1e-6

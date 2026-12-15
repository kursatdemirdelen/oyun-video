"""Ortak test fixture'ları: lavfi ile üretilen sentetik CarX benzeri videolar."""
import subprocess
from pathlib import Path

import imageio_ffmpeg
import pytest

FF = imageio_ffmpeg.get_ffmpeg_exe()


def video_uret(hedef: Path, sure: float = 6, fps: float = 60, iz: int = 2,
               sabit: bool = False, boyut: str = "2560x1440") -> Path:
    """Sentetik video: iz 0 = 440 Hz ton, 3. saniyeden sonra +20 dB; iz 1 = düşük 880 Hz ton."""
    hedef.parent.mkdir(parents=True, exist_ok=True)
    kaynak = (f"color=c=gray:s={boyut}:r={fps}:d={sure}" if sabit
              else f"testsrc2=s={boyut}:r={fps}:d={sure}")
    cmd = [FF, "-v", "error", "-y", "-f", "lavfi", "-i", kaynak,
           "-f", "lavfi", "-i",
           f"aevalsrc='0.03*sin(2*PI*440*t)*if(lt(t,3),1,10)':s=48000:d={sure}:c=stereo"]
    harita = ["-map", "0:v", "-map", "1:a"]
    if iz >= 2:
        cmd += ["-f", "lavfi", "-i", f"sine=f=880:sample_rate=48000:d={sure}"]
        harita += ["-map", "2:a"]
    cmd += harita + ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                     "-c:a", "aac", "-b:a", "128k"]
    if iz >= 2:
        cmd += ["-filter:a:1", "volume=0.05"]
    cmd.append(str(hedef))
    subprocess.run(cmd, check=True)
    return hedef


@pytest.fixture
def ornek_video(tmp_path):
    """Fabrika: ornek_video(sure=6, fps=60, iz=2, ad='CarX test ş.mp4', klasor=None) -> Path"""
    def _uret(sure=6, fps=60, iz=2, ad="CarX test ş.mp4", klasor=None, boyut="2560x1440"):
        return video_uret(Path(klasor or tmp_path) / ad, sure=sure, fps=fps, iz=iz, boyut=boyut)
    return _uret


@pytest.fixture
def sabit_video(tmp_path):
    """Fabrika: tek renk, hareketsiz video."""
    def _uret(sure=6, fps=60, iz=1, ad="sabit.mp4", klasor=None):
        return video_uret(Path(klasor or tmp_path) / ad, sure=sure, fps=fps, iz=iz, sabit=True)
    return _uret


TEST_KANALI = {
    "surum": 1, "ad": "TEST DD", "slogan": "DRIFT & DRIVE", "logo": "DD",
    "renkler": {"serit": ["#009de0", "#1e3480", "#e2001a"], "vurgu": "#ffc400"},
    "dil": "tr", "kayit": {"program": "nvidia", "mikrofon_izi": 1},
    "varsayilan_oyun": "carx",
    "oyunlar": {"carx": {"ad": "CarX Drift Racing Online", "takip": "arac", "ust_kirp": 44,
                         "aday_adlari": {"drift": "drift"},
                         "etiketler": ["carx drift racing online", "drift"], "hashtag": ["#CarXDriftRacing", "#drift"]}},
}


def kanal_kur(klasor: Path, veri: dict | None = None) -> Path:
    """Test kanalı klasörü: kanal.json + gorseller/mim/, muzik/, seanslar/, sozluk/sansur.txt."""
    import json
    for alt in ("gorseller/mim", "muzik", "seanslar", "sozluk"):
        (klasor / alt).mkdir(parents=True, exist_ok=True)
    (klasor / "kanal.json").write_text(json.dumps(veri or TEST_KANALI, ensure_ascii=False), encoding="utf-8")
    (klasor / "sozluk" / "sansur.txt").write_text("amk\naq\nsiktir\norospu\npiç\n", encoding="utf-8")
    return klasor


@pytest.fixture(autouse=True)
def kanal_klasoru(tmp_path_factory, monkeypatch):
    """Her teste bugünkü davranışı veren ayrı bir test kanalı (yol Türkçe karakterli ve boşluklu)."""
    from tools.kanal import kanal
    klasor = kanal_kur(tmp_path_factory.mktemp("kanal") / "Kanal Ş")
    monkeypatch.setenv("OYUN_VIDEO_KANAL", str(klasor))
    kanal.cache_clear()
    yield klasor
    kanal.cache_clear()


@pytest.fixture
def kanal_yolu(monkeypatch):
    """Kanalın mimler/ ya da muzik/ klasörünü başka bir yere yönlendirir: kanal_yolu(mimler=p, muzik=q)."""
    from tools.kanal import Kanal

    def _ayarla(**yollar):
        for ad, yol in yollar.items():
            monkeypatch.setattr(Kanal, ad, property(lambda self, y=Path(yol): y))
    return _ayarla


@pytest.fixture(autouse=True)
def _marka_kapali(monkeypatch):
    """Giriş/bitiş klipleri varsayılan açık; eski testlerin süre beklentileri için kapalı. Yeni testler planda
    "giris"/"bitis": true verir."""
    import tools.kurgu as kurgu
    monkeypatch.setattr(kurgu, "MARKA_VARSAYILAN", False, raising=False)


@pytest.fixture
def kanal_degistir(kanal_klasoru):
    """Test kanalının kanal.json'unu günceller: kanal_degistir(dil="en", kayit={"mikrofon_izi": None}).
    Sözlük değerleri bir seviye birleştirilir; `oyunlar` için `oyun={...}` varsayılan oyunu günceller."""
    import json
    from tools.kanal import kanal

    def _degistir(oyun=None, **alanlar):
        veri = json.loads((kanal_klasoru / "kanal.json").read_text(encoding="utf-8"))
        for k, v in alanlar.items():
            veri[k] = {**veri.get(k, {}), **v} if isinstance(v, dict) and isinstance(veri.get(k), dict) else v
        if oyun:
            veri["oyunlar"][veri["varsayilan_oyun"]].update(oyun)
        (kanal_klasoru / "kanal.json").write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")
        kanal.cache_clear()
    return _degistir


_YAVAS = {s.strip() for s in (Path(__file__).parent / "yavas_testler.txt").read_text(encoding="utf-8").splitlines()
          if s.strip() and not s.startswith("#")}


def pytest_collection_modifyitems(config, items):
    """yavas_testler.txt'teki testlere `yavas` işareti: çalışırken `pytest -m "not yavas"`, sonda tam takım."""
    for item in items:
        if item.nodeid.replace("\\", "/") in _YAVAS:
            item.add_marker(pytest.mark.yavas)
    gpulu = [i for i in items if i.get_closest_marker("gpu")]
    if gpulu:  # NVIDIA kartı olmayan makinede (arkadaş kurulumu) GPU testleri hata değil, atlanır
        from tools.ortak import cuda_var, nvenc_var
        if not (cuda_var() or nvenc_var()):
            for i in gpulu:
                i.add_marker(pytest.mark.skip(reason="NVIDIA GPU yok (CUDA ve NVENC bulunamadı)"))


@pytest.fixture
def yama(monkeypatch):
    """Bir fonksiyonu, onu `from ... import` ile alan bütün tools modüllerinde değiştirir."""
    import sys

    def degistir(modul, ad: str, yeni) -> None:
        eski = getattr(modul, ad)
        for m in [m for n, m in list(sys.modules.items()) if n.startswith("tools.")]:
            if getattr(m, ad, None) is eski:
                monkeypatch.setattr(m, ad, yeni)
    return degistir

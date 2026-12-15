"""Ortak yardımcılar: ffmpeg yolu, video bilgisi, veri tipleri, JSON, kodlama ayarları."""
from __future__ import annotations

import dataclasses
import functools
import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePath

import imageio_ffmpeg

FF: str = imageio_ffmpeg.get_ffmpeg_exe()
# Ses paketleri arasındaki zaman damgası boşluklarını sessizlikle doldurur; çözülen ses videoyla hizalı kalır.
SES_HIZALA = "aresample=async=1:first_pts=0"
FONT = "C:/Windows/Fonts/arialbd.ttf"


@dataclass
class VideoBilgi:
    yol: Path
    sure: float
    genislik: int
    yukseklik: int
    fps: float
    ses_iz: int


@dataclass
class Kelime:
    metin: str
    bas: float
    son: float
    iz: int


@dataclass
class Aday:
    id: str
    video: str
    bas: float
    sure: float
    tur: str  # "aksiyon" | "temas" | "konusma" | "sinematik"
    puan: float
    metin: str = ""


def cuda_dll_ekle() -> None:
    """ctranslate2'nin cuBLAS/cuDNN DLL'lerini torch/lib'den bulabilmesi için arama yoluna ekler."""
    import importlib.util
    import os
    spec = importlib.util.find_spec("torch")
    if spec is None or not spec.origin:
        return
    lib = Path(spec.origin).parent / "lib"
    if lib.is_dir() and str(lib) not in os.environ.get("PATH", ""):
        os.add_dll_directory(str(lib))
        os.environ["PATH"] = str(lib) + os.pathsep + os.environ.get("PATH", "")


VIDEO_UZANTILARI = (".mp4", ".mkv")


def videolar(klasor: Path) -> list[Path]:
    """Klasördeki kayıtlar (.mp4, .mkv; büyük/küçük harf fark etmez), ada göre sıralı."""
    klasor = Path(klasor)
    if not klasor.is_dir():
        return []
    return sorted(p for p in klasor.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_UZANTILARI)


_TEK_IZ_UYARILDI: set[str] = set()


def mikrofon_var(bilgi: VideoBilgi) -> bool:
    """Kayıtta ayrı mikrofon izi var mı: kanal ayarı `mikrofon_izi: 1` ve kayıtta en az iki ses izi.
    Ayar 1 olduğu hâlde kayıt tek izliyse dosya başına bir kez uyarır."""
    from tools.kanal import kanal
    if kanal().mikrofon_izi != 1:
        return False
    if bilgi.ses_iz >= 2:
        return True
    ad = Path(bilgi.yol).name
    if ad not in _TEK_IZ_UYARILDI:
        _TEK_IZ_UYARILDI.add(ad)
        print(f"uyarı: {ad} tek ses izli; mikrofon ayrı iz değil", flush=True)
    return False


def incele(yol: Path) -> VideoBilgi:
    """`ffmpeg -i` çıktısından süre, çözünürlük, fps ve ses izi sayısını okur."""
    yol = Path(yol)
    cikti = subprocess.run([FF, "-hide_banner", "-i", str(yol)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    m = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", cikti)
    if not m:
        raise ValueError(f"Video okunamadı: {yol}")
    sure = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])
    video = next((s for s in cikti.splitlines() if "Stream #" in s and "Video:" in s), "")
    boyut = re.search(r"(\d{2,5})x(\d{2,5})", video)
    fps = re.search(r"(\d+(?:\.\d+)?) fps", video)
    ses = sum(1 for s in cikti.splitlines() if "Stream #" in s and "Audio:" in s)
    return VideoBilgi(yol, sure, int(boyut[1]), int(boyut[2]), float(fps[1]), ses)


def _serilestir(o):
    if dataclasses.is_dataclass(o) and not isinstance(o, type):
        return {k: _serilestir(v) for k, v in dataclasses.asdict(o).items()}
    if isinstance(o, PurePath):
        return o.as_posix()
    if isinstance(o, dict):
        return {k: _serilestir(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_serilestir(v) for v in o]
    return o


def json_yaz(yol: Path, veri) -> None:
    yol = Path(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(_serilestir(veri), ensure_ascii=False, indent=1), encoding="utf-8")


def json_oku(yol: Path):
    return json.loads(Path(yol).read_text(encoding="utf-8"))


def ff_yol(p: Path) -> str:
    """ffmpeg filtre argümanı (textfile=, subtitles=) için kaçışlı mutlak yol."""
    s = Path(p).resolve().as_posix() if not Path(p).is_absolute() else PurePath(p).as_posix()
    return s.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


# YouTube önerilen yükleme ayarları (support.google.com/youtube/answer/1722171): H.264 High, 2 B-kare, GOP kare
# hızının yarısı, 4:2:0, BT.709; ses AAC-LC 48 kHz stereo 384 kbps; MP4 faststart.
_ORTAK_VIDEO = ["-r", "60", "-profile:v", "high", "-pix_fmt", "yuv420p", "-g", "30", "-bf", "2",
                "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
_ORTAK_SES = ["-c:a", "aac", "-b:a", "384k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart"]
# Ara parçalar (2560x1440): son geçişte bir kez daha kodlandığı için yüksek kalite
KODLA_GENIS = (["-c:v", "h264_nvenc", "-preset", "p6", "-tune", "hq", "-rc", "vbr", "-cq", "18",
                "-b:v", "40M", "-maxrate", "60M", "-bufsize", "80M"] + _ORTAK_VIDEO + _ORTAK_SES)
# Derleme teslimi 3840x2160 (1440p kayıt büyütülür): YouTube 4K'ya VP9/AV1 ve yüksek bit hızı veriyor. Öneri 4K60
# 53–68 Mbps ama "sınır gerekmez"; kullanıcı kararı: kalite öncelikli, cq 18 belirleyici (~80 Mbps'e kadar)
KODLA_4K = (["-c:v", "h264_nvenc", "-preset", "p6", "-tune", "hq", "-rc", "vbr", "-cq", "18",
             "-b:v", "60M", "-maxrate", "85M", "-bufsize", "120M"] + _ORTAK_VIDEO + _ORTAK_SES)
# Shorts teslimi 1440x2560 (1080x1920 kurgu büyütülür); öneri 1440p60 24 Mbps, kalite önceliğiyle üstü
KODLA_DIKEY = (["-c:v", "h264_nvenc", "-preset", "p7", "-tune", "hq", "-multipass", "fullres", "-rc", "vbr",
                "-cq", "18", "-b:v", "30M", "-maxrate", "45M", "-bufsize", "60M"] + _ORTAK_VIDEO + _ORTAK_SES)
# Taslak (hızlı kontrol): NVENC olsa da x264 ultrafast; 540x960'ta yeterince hızlı, her makinede aynı sonuç
KODLA_TASLAK = (["-c:v", "libx264", "-preset", "ultrafast", "-crf", "28", "-r", "30", "-pix_fmt", "yuv420p",
                 "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart"])
KODLA_HAFIF = (["-c:v", "h264_nvenc", "-preset", "p7", "-tune", "hq", "-multipass", "fullres",
                "-rc", "vbr", "-b:v", "8.6M", "-maxrate", "12M", "-bufsize", "17M"]
               + _ORTAK_VIDEO[:2] + ["-profile:v", "high", "-pix_fmt", "yuv420p",
                                     "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
                                     "-movflags", "+faststart"])
_NVENC = {"genis": KODLA_GENIS, "4k": KODLA_4K, "dikey": KODLA_DIKEY, "hafif": KODLA_HAFIF}
_X264 = {"genis": ["-preset", "medium", "-crf", "20"],
         "4k": ["-preset", "medium", "-crf", "18", "-maxrate", "85M", "-bufsize", "120M"],
         "dikey": ["-preset", "slow", "-crf", "16", "-maxrate", "45M", "-bufsize", "60M"],
         "hafif": ["-preset", "medium", "-crf", "23"]}


@functools.cache
def nvenc_var() -> bool:
    """ffmpeg NVIDIA donanım kodlayıcısını (h264_nvenc) bu makinede çalıştırabiliyor mu."""
    r = subprocess.run([FF, "-v", "error", "-f", "lavfi", "-i", "nullsrc=s=256x256", "-t", "0.1",
                        "-c:v", "h264_nvenc", "-f", "null", "-"], capture_output=True)
    return r.returncode == 0


@functools.cache
def cuda_var() -> bool:
    """PyTorch CUDA görüyor mu; torch kurulu değilse yanlış."""
    try:
        import torch
    except ImportError:
        return False
    return bool(torch.cuda.is_available())


def kodlayici(tur: str) -> list[str]:
    """Video + ses kodlama parametreleri (`tur`: genis, dikey, hafif, taslak). NVENC varsa NVIDIA ayarları, yoksa
    aynı çıktı biçimiyle libx264 (CPU). taslak her zaman x264 ultrafast."""
    if tur == "taslak":
        return list(KODLA_TASLAK)
    if tur not in _NVENC:
        raise ValueError(f"Bilinmeyen kodlayıcı turu: {tur!r} (geçerli: {', '.join(_NVENC)})")
    k = _NVENC[tur]
    if nvenc_var():
        return list(k)
    return ["-c:v", "libx264", *_X264[tur]] + k[k.index("-r"):]

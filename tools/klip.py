"""Klip üretiminin ortak parçaları: ffmpeg çağrısı, ara ve teslim ölçüleri, kodlama ayarları, tam uzunluk."""
from __future__ import annotations

import subprocess
from pathlib import Path

from tools.onbellek import Onbellek, komut_anahtari
from tools.ortak import FF, kodlayici

GENIS, DIKEY, ONIZLEME = (2560, 1440), (1080, 1920), (1280, 720)  # kurgu (iç) çözünürlükleri
# Teslim: son kodlamada büyütülür + hafif keskinleştirilir (YouTube yüksek çözünürlüğe daha iyi kodlayıcı veriyor)
GENIS_TESLIM, DIKEY_TESLIM = (3840, 2160), (1440, 2560)
TESLIM_KESKIN = "unsharp=5:5:0.4:5:5:0,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709"  # BT.709 etiketi
# Uzun video parçaları aynı H.264 etiketiyle yazılır: birleştirmede yeniden kodlanmadan art arda kopyalanır
ETIKET = ["-bsf:v", "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1"]
TASLAK_BOYUT = (540, 960)  # Short taslağı: hızlı kontrol, cikti/taslak/
# Ara parçalar: .mov + PCM ses (örnek düzeyinde tam süre). AAC birleştirmede tek sefer kodlanır;
# parça başına AAC çerçeve yuvarlaması concat'te videoda boşluk açıyordu.
ARA_SES = ["-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2"]
# Dikey ara parçalar kayıpsız: Shorts'ta video yalnız son geçişte bir kez kayıplı kodlanır
ARA_VIDEO = ["-c:v", "libx264", "-preset", "ultrafast", "-qp", "0", "-pix_fmt", "yuv420p", "-r", "60"]


def video_kodla(dikey: bool) -> list[str]:
    k = kodlayici("dikey" if dikey else "genis")
    return k[:k.index("-c:a")]


def ara_video(dikey: bool) -> list[str]:
    return ARA_VIDEO if dikey else video_kodla(False)


def tam_kare(sure: float) -> str:
    """Görüntüyü tam `sure` kadar kareye tamamlar (kaynak sesinden kısa bitebilir): kopya birleştirmede boşluk kalmaz."""
    return f"tpad=stop_mode=clone:stop=-1,trim=end_frame={round(sure * 60)}"


def tam_ses(sure: float) -> str:
    """Sesi `tam_kare` ile aynı uzunlukta keser: parça başına milisaniyelik fark uzun videoda ses kayması olur."""
    return f"aresample=48000:async=1:first_pts=0,apad,atrim=end_sample={round(sure * 60) * 800}"


def teslim_filtresi(boyut: tuple[int, int]) -> str:
    return f"scale={boyut[0]}:{boyut[1]}:flags=lanczos,{TESLIM_KESKIN}"


def ses_kodla(dikey: bool = False) -> list[str]:
    k = kodlayici("dikey" if dikey else "genis")
    return k[k.index("-c:a"):]


def ff_calistir(args: list, cwd: Path | None = None) -> None:
    r = subprocess.run([FF, "-v", "error", "-y", *map(str, args)], cwd=cwd, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise RuntimeError(f"ffmpeg hata verdi:\n{r.stderr[-3000:]}")


def klip_yaz(args: list, hedef: Path, onbellek: Onbellek | None, gecici: Path | None = None) -> Path:
    """Parça biçiminde klip üretir; `onbellek` verilirse aynı komutun klibi yeniden kullanılır."""
    hedef = Path(hedef)
    if onbellek is None:
        ff_calistir([*args, hedef.resolve()], cwd=gecici)
        return hedef
    return onbellek.al(komut_anahtari(args, gecici, hedef.stem), lambda y: ff_calistir([*args, y.resolve()], cwd=gecici))

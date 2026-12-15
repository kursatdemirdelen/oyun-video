"""Konuşma ve oyun sesi karışımı (bip, mikrofon), ses seviyesi ölçümü ve son videonun ses yüksekliği."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from tools.kelimeler import goreli
from tools.klip import ff_calistir, ses_kodla
from tools.ortak import FF, Kelime
from tools.sansur import bip_filtresi, sansurlenecek

MIK_SEVIYE = 1.585  # +4 dB, sabit (kelime kelime aç/kıs uzun parçada ffmpeg ifade sınırını aşıyordu)
MIK_TEMIZLE = "highpass=f=80"  # yalnız uğultu; afftdn (nf=-25) 1 kHz üstünü ~12 dB kısıp sesi boğuyordu


def konusma_filtresi(ai: int, kel: dict[int, list[Kelime]], bas: float, sure: float, mik: bool,
                  sozluk: list[str] | None, kapat: list[tuple[float, float]] = ()) -> tuple[list[str], str]:
    """Sistem+Discord (iz0) ve mikrofon (iz1) karışımı: mikrofon konuşurken öne çıkar, küfürler bip'lenir.
    Zamanlar girdinin başına (kaynakta `bas`) göredir. Döner: (filtre parçaları, çıkış etiketi)."""
    stereo = "aresample=48000,aformat=channel_layouts=stereo"
    bip = {iz: ([] if sozluk is None else goreli(sansurlenecek(kel[iz], sozluk), bas, sure)) for iz in (0, 1)}
    kap = [(a - bas, b - bas) for a, b in kapat]  # ses efektinin kapattığı küfür: susar, bip çalmaz

    def bipsiz(liste):
        return [x for x in liste if any(x[0] < kb and x[1] > ka for ka, kb in kap)]
    f = [f"[{ai}:a:0]{stereo}[a0r]", bip_filtresi(bip[0], "[a0r]", "[a0]", bipsiz(bip[0]))]
    if not mik:
        return f, "[a0]"
    f += [f"[{ai}:a:1]{stereo},{MIK_TEMIZLE},volume={MIK_SEVIYE}[a1r]", bip_filtresi(bip[1], "[a1r]", "[a1]", bipsiz(bip[1])),
          "[a0][a1]amix=inputs=2:duration=first:normalize=0[am]"]
    return f, "[am]"


def ses_suresi(yol: Path) -> float:
    r = subprocess.run([FF, "-hide_banner", "-i", str(yol)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", r.stderr)
    if not m:
        raise RuntimeError(f"Süre okunamadı: {yol}")
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])


def ort_ses_db(yol: Path, bas: float = 0.0, sure: float | None = None) -> float:
    """Dosyadaki ilk ses akışının (`bas`tan `sure` boyunca) ortalama seviyesi (dB, volumedetect)."""
    aralik = ["-ss", f"{bas:.3f}", *(["-t", f"{sure:.3f}"] if sure else [])]
    r = subprocess.run([FF, "-hide_banner", *aralik, "-i", str(yol), "-map", "0:a:0", "-af", "volumedetect", "-vn",
                        "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"mean_volume:\s*(-?[\d.]+) dB", r.stderr)
    if not m:
        raise RuntimeError(f"Ses seviyesi okunamadı: {yol}")
    return float(m[1])


LOUDNORM = "loudnorm=I=-14:TP=-1.5:LRA=11"  # YouTube hedefi


def _loudnorm_olc(yol: Path) -> dict:
    r = subprocess.run([FF, "-hide_banner", "-i", str(yol), "-map", "0:a:0", "-af",
                        f"{LOUDNORM}:print_format=json", "-vn", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr)
    if not m:
        raise RuntimeError(f"Ses yüksekliği ölçülemedi: {yol}\n{r.stderr[-1500:]}")
    return json.loads(m[0])


def ses_lufs(yol: Path) -> float:
    """Dosyanın bütünleşik ses yüksekliği (LUFS)."""
    return float(_loudnorm_olc(yol)["input_i"])


def ses_normalle(girdi: Path, cikti: Path, dikey: bool = False, hizli: bool = False,
                 video: Path | None = None) -> Path:
    """İki geçişli loudnorm ile sesi −14 LUFS'e getirir; video akışı kopyalanır. `hizli`: ölçümsüz tek geçiş
    (taslak). `video`: görüntü `girdi` yerine bu birleştirme listesindeki (concat) kliplerden kopyalanır."""
    if hizli:
        ff_calistir(["-i", girdi, "-map", "0:v", "-map", "0:a:0", "-c:v", "copy", "-af", f"{LOUDNORM},aresample=48000",
             *ses_kodla(dikey), cikti])
        return Path(cikti)
    o = _loudnorm_olc(girdi)
    af = (f"{LOUDNORM}:measured_I={o['input_i']}:measured_TP={o['input_tp']}:measured_LRA={o['input_lra']}"
          f":measured_thresh={o['input_thresh']}:offset={o['target_offset']}:linear=true,aresample=48000")
    kaynak = ["-f", "concat", "-safe", "0", "-i", video, "-map", "1:v"] if video else ["-map", "0:v"]
    ff_calistir(["-i", girdi, *kaynak, "-map", "0:a:0", "-c:v", "copy", "-af", af, *ses_kodla(dikey), cikti])
    return Path(cikti)

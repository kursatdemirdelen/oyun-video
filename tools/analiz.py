"""Ses ve hareket özellikleri.

Kullanım: python -m tools.analiz <seans>
Çıktı: analiz/<stem>.ozellik.json = {video, adim, loud, hi, motion, mik_loud}
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np

from tools import yollar as Y
from tools.ilerleme import sirala
from tools.ortak import FF, SES_HIZALA, incele, json_yaz, mikrofon_var, videolar

SR = 16000
W, H, FPS = 96, 54, 4


def _pcm(video: Path, iz: int) -> np.ndarray:
    raw = subprocess.run([FF, "-v", "error", "-i", str(video), "-map", f"0:a:{iz}", "-af", SES_HIZALA, "-ac", "1",
                          "-ar", str(SR), "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0


def ses_ozellikleri(video: Path, iz: int = 0, adim: float = 0.5) -> dict:
    """loud: pencere başına dBFS; hi: 1–5 kHz (lastik bandı) enerji oranı."""
    x = _pcm(video, iz)
    n = int(SR * adim)
    k = len(x) // n
    x = x[:k * n].reshape(k, n)
    loud = 20 * np.log10(np.sqrt((x ** 2).mean(axis=1) + 1e-12))
    spec = np.abs(np.fft.rfft(x * np.hanning(n), axis=1)) ** 2
    f = np.fft.rfftfreq(n, 1 / SR)
    bant = (f >= 1000) & (f <= 5000)
    hi = spec[:, bant].sum(axis=1) / (spec.sum(axis=1) + 1e-12)
    return {"adim": adim, "loud": loud.round(2).tolist(), "hi": hi.round(4).tolist()}


def hareket(video: Path, adim: float = 0.5) -> list[float]:
    """Ardışık küçük gri kareler arası ortalama mutlak fark; adim başına ortalama."""
    vf = ["-an", "-vf", f"fps={FPS},scale={W}:{H},format=gray", "-f", "rawvideo", "-"]
    raw = b""
    for hw in (["-hwaccel", "cuda"], []):  # CUDA çözümü yoksa yazılıma düş
        r = subprocess.run([FF, "-v", "error", *hw, "-i", str(video), *vf], capture_output=True)
        if r.returncode == 0 and r.stdout:
            raw = r.stdout
            break
    v = np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)
    d = np.concatenate([[0.0], np.abs(np.diff(v, axis=0)).mean(axis=(1, 2))])
    per = max(1, int(FPS * adim))
    k = len(d) // per
    return d[:k * per].reshape(k, per).mean(axis=1).round(2).tolist()


def analiz_et(seans: Path) -> None:
    seans = Path(seans)
    for v in sirala(videolar(Y.kayitlar(seans)), lambda v: incele(v).sure, "kayıt"):
        oz = ses_ozellikleri(v, 0)
        mik = ses_ozellikleri(v, 1)["loud"] if mikrofon_var(incele(v)) else None
        json_yaz(Y.arac(seans) / f"{v.stem}.ozellik.json",
                 {"video": v.name, "adim": oz["adim"], "loud": oz["loud"], "hi": oz["hi"],
                  "motion": hareket(v), "mik_loud": mik})
        print("analiz:", v.name, flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Kullanım: python -m tools.analiz <seans>")
    analiz_et(Path(sys.argv[1]))

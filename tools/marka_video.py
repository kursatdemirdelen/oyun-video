"""Kanal girişi (2 sn) ve bitişi (12 sn) klipleri — seçilen stil: kanalın üç renkli şeridi.

Giriş: üç eğik renk şeridi ekranı soldan sağa süpürür, arkasından logo + ad belirir; karartmayla biter.
Bitiş: üstte küçük marka bloğu ve ince renk şeridi; altta YouTube bitiş ekranı öğeleri (iki video, abone) için
boş alan. Klipler parça biçiminde (60 fps, `kodla` video ayarı, sessiz PCM) üretilir: derlemeye kopya
birleştirmeyle eklenir, Resolve paketinde de aynı dosyalar kullanılır.
"""
from __future__ import annotations

import subprocess
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

from tools.marka import golgeli, marka_blok, duman, grafik_zemin, lastik_izi, serit_renkleri
from tools.ortak import FF

GIRIS_SN = 2.0
BITIS_SN = 12.0
FPS = 60
SESSIZ = ["-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2"]


def _yumusak(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


@lru_cache(maxsize=4)
def _zemin(boyut: tuple[int, int]) -> Image.Image:
    return lastik_izi(ImageChops.lighter(grafik_zemin(boyut), duman(boyut))).convert("RGB")


def _blok(boyut: tuple[int, int], olcek: float = 1.0, cy_oran: float = 0.5) -> Image.Image:
    """Ortalı logo + kanal adı + slogan katmanı (RGBA, gölgeli); kanal kimliği değişince önbellek de değişir."""
    from tools.kanal import kanal
    k = kanal()
    return _blok_ciz(boyut, olcek, cy_oran, k.ad, k.slogan, k.logo, tuple(k.serit))


@lru_cache(maxsize=8)
def _blok_ciz(boyut: tuple[int, int], olcek: float, cy_oran: float, ad: str, slogan: str, *_kimlik) -> Image.Image:
    w, h = boyut
    k = Image.new("RGBA", boyut, (0, 0, 0, 0))
    o = w / 2560 * olcek
    marka_blok(k, None, h * cy_oran, round(240 * o), 150 * o, 90 * o, ad, slogan)
    return golgeli(k, 18 * w / 2560, 0.8, (0, round(10 * w / 2560)))


def _alfa(im: Image.Image, a: float) -> Image.Image:
    if a >= 1:
        return im
    im = im.copy()
    im.putalpha(im.getchannel("A").point(lambda v: round(v * max(a, 0.0))))
    return im


def _serit(boyut: tuple[int, int], ilerleme: float) -> Image.Image:
    """Kanalın şerit renklerinde üç eğik şerit soldan sağa geçer (ilerleme 0→1); sonda ekrandan tamamen çıkar."""
    w, h = boyut
    k = Image.new("RGBA", boyut, (0, 0, 0, 0))
    d = ImageDraw.Draw(k)
    kal = h * 0.09
    for i, renk in enumerate(serit_renkleri()):
        p = _yumusak(ilerleme * 1.25 - i * 0.12)
        x1 = -w * 0.3 + p * w * 2.0
        x0 = x1 - w * 0.55
        y = h / 2 + (i - 1) * kal * 1.08
        d.polygon([(x0, y - kal / 2), (x1, y - kal / 2), (x1 - kal * 0.5, y + kal / 2), (x0 - kal * 0.5, y + kal / 2)],
                  fill=(*renk, 255))
    return k


def giris_kare(t: float, boyut: tuple[int, int] = (1920, 1080)) -> Image.Image:
    """Girişin `t` sn'deki karesi: siyahtan açılır, şerit süpürür, logo belirir, karartmayla biter."""
    im = _zemin(boyut).convert("RGBA")
    im.alpha_composite(_alfa(_blok(boyut), _yumusak((t - 0.45) / 0.5)))
    im.alpha_composite(_serit(boyut, t / 0.95))
    k = max(0.0, min(1.0, t / 0.3, (GIRIS_SN - t) / 0.35))
    return Image.blend(Image.new("RGB", boyut, (0, 0, 0)), im.convert("RGB"), k)


def bitis_yerlesim(boyut: tuple[int, int]) -> dict[str, tuple[int, int, int, int]]:
    """YouTube bitiş ekranı öğeleri için boş bırakılan alanlar (kılavuz; videoya çizilmez)."""
    w, h = boyut
    vw, vh = round(w * 0.27), round(w * 0.27 * 9 / 16)
    y, ara, abone = round(h * 0.40), round(w * 0.02), round(h * 0.18)
    ya = y + vh + round(h * 0.05)
    return {"video1": (w // 2 - ara - vw, y, w // 2 - ara, y + vh),
            "video2": (w // 2 + ara, y, w // 2 + ara + vw, y + vh),
            "abone": (w // 2 - abone // 2, ya, w // 2 + abone // 2, ya + abone)}


def bitis_kare(boyut: tuple[int, int] = (1920, 1080), kilavuz: bool = False) -> Image.Image:
    """Bitiş ekranının sabit karesi: üstte marka bloğu ve ince renk şeridi, altta bitiş öğeleri için boş alan."""
    im = _zemin(boyut).convert("RGBA")
    w, h = boyut
    im.alpha_composite(_blok(boyut, 0.62, 0.24))
    d = ImageDraw.Draw(im)
    kal = h * 0.012
    for i, renk in enumerate(serit_renkleri()):
        y = h * 0.33 + i * kal * 1.3
        d.rectangle((w * 0.3, y, w * 0.7, y + kal), fill=(*renk, 255))
    if kilavuz:
        for ad, kutu in bitis_yerlesim(boyut).items():
            (d.ellipse if ad == "abone" else d.rectangle)(kutu, outline=(255, 196, 0, 220), width=3)
    return im.convert("RGB")


def _sessiz(sure: float) -> list[str]:
    """Görüntüyle örneği örneğine aynı uzunlukta sessiz iz."""
    return ["-af", f"atrim=end_sample={round(sure * 48000)}", *SESSIZ]


def _kodla(girdi: list, hedef: Path, kodla: list[str], sure: float, vf: str | None = None) -> Path:
    hedef = Path(hedef)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([FF, "-v", "error", "-y", *map(str, girdi), "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                        "-map", "0:v", "-map", "1:a", *(["-vf", vf] if vf else []), *kodla, *_sessiz(sure),
                        str(hedef)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise RuntimeError(f"ffmpeg hata verdi:\n{r.stderr[-3000:]}")
    return hedef


def giris_uret(hedef: Path, boyut: tuple[int, int], kodla: list[str]) -> Path:
    """GIRIS_SN'lik giriş klibi (kareler PIL'de çizilip ffmpeg'e akıtılır)."""
    w, h = boyut
    hedef = Path(hedef)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    p = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                          "-r", str(FPS), "-i", "-", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                          "-map", "0:v", "-map", "1:a", *kodla, *_sessiz(GIRIS_SN), str(hedef)],
                         stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    for i in range(round(GIRIS_SN * FPS)):
        p.stdin.write(giris_kare(i / FPS, boyut).tobytes())
    p.stdin.close()
    hata = p.stderr.read().decode("utf-8", "replace")
    if p.wait():
        raise RuntimeError(f"ffmpeg hata verdi:\n{hata[-3000:]}")
    return hedef


def bitis_uret(hedef: Path, boyut: tuple[int, int], kodla: list[str]) -> Path:
    """BITIS_SN'lik bitiş klibi: sabit kare, 0.5 sn siyahtan açılış, son 1 sn karartma."""
    png = Path(hedef).with_suffix(".png")
    png.parent.mkdir(parents=True, exist_ok=True)
    bitis_kare(boyut).save(png)
    vf = f"fade=t=in:st=0:d=0.5,fade=t=out:st={BITIS_SN - 1:g}:d=1"
    return _kodla(["-loop", "1", "-framerate", FPS, "-t", BITIS_SN, "-i", png], hedef, kodla, BITIS_SN, vf)
